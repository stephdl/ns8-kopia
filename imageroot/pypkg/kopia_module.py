#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""Shared helpers of the Kopia module. Every path is relative to the module state directory."""

import base64
import hashlib
import json
import os
import re
import secrets as pysecrets
import socket
import ssl
import string
import subprocess
import sys
import urllib.error
import urllib.request

KOPIA_ENV = "secrets/kopia.env"
# Only scrypt hashes: the password of a machine is shown once, when it is created or reset
CLIENT_HASHES = "secrets/client-hashes.json"
# Clear passwords kept by the first versions, converted on first read
OLD_CLIENT_SECRETS = "secrets/clients.json"
CLIENTS = "clients.json"
CERT = "certs/client.pem"
CONTAINER = "kopia-server"
CONTROL_USER = "server-control"
DEFAULT_PORT = 51515
# Ports handed out by the node port allocator, see node.ports_manager
ALLOCATOR_RANGE = (20000, 45000)

# Printable ASCII: the password reaches Kopia only through the podman env file, never a shell
PASSWORD_ALLOWED = re.compile(r"^[\x20-\x7e]+$")
NAME_PATTERN = re.compile(r"^[a-z0-9]([a-z0-9._-]{0,62}[a-z0-9])?$")

# Same scrypt settings as Kopia internal/crypto and internal/user, so the module can compute and check hashes
SCRYPT_N, SCRYPT_R, SCRYPT_P = 65536, 8, 1
HASH_LEN = SALT_LEN = 32
SCRYPT_HASH_VERSION = 1


def log(*args):
    print(*args, file=sys.stderr)



def _write_private(path, text):
    os.makedirs(os.path.dirname(path) or ".", mode=0o700, exist_ok=True)
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.replace(tmp, path)


def read_env(path=KOPIA_ENV):
    values = {}
    try:
        with open(path) as f:
            for line in f:
                if "=" in line:
                    key, value = line.rstrip("\n").split("=", 1)
                    values[key] = value
    except FileNotFoundError:
        pass
    return values


def write_env(values, path=KOPIA_ENV):
    _write_private(path, "".join(f"{k}={v}\n" for k, v in values.items() if v))


def generate_password(length=24):
    # Letters and digits only: the value goes into shell and PowerShell scripts without quoting trouble
    alphabet = string.ascii_letters + string.digits
    return "".join(pysecrets.choice(alphabet) for _ in range(length))


def password_error(value):
    """Return the name of the broken rule, or None. The UI checks the same rules."""
    if not 12 <= len(value) <= 64:
        return "password_length"
    if not PASSWORD_ALLOWED.match(value):
        return "password_characters"
    for pattern in ("[A-Z]", "[a-z]", "[0-9]", "[^A-Za-z0-9 ]"):
        if not re.search(pattern, value):
            return "password_classes"
    return None



class clients_lock:
    """Serialize the actions that change clients.json and client-hashes.json."""

    def __enter__(self):
        import fcntl
        self.fd = open(".clients.lock", "w")
        fcntl.flock(self.fd, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        self.fd.close()


def load_clients():
    try:
        with open(CLIENTS) as f:
            return json.load(f)
    except FileNotFoundError:
        return []


def save_clients(clients):
    tmp = CLIENTS + ".tmp"
    with open(tmp, "w") as f:
        json.dump(sorted(clients, key=lambda c: c["name"]), f, indent=2)
    os.replace(tmp, CLIENTS)


def load_client_hashes():
    try:
        with open(CLIENT_HASHES) as f:
            hashes = json.load(f)
    except FileNotFoundError:
        hashes = {}
    if os.path.exists(OLD_CLIENT_SECRETS):
        with open(OLD_CLIENT_SECRETS) as f:
            for name, password in json.load(f).items():
                hashes.setdefault(name, hash_password(password))
        save_client_hashes(hashes)
        os.remove(OLD_CLIENT_SECRETS)
    return hashes


def save_client_hashes(values):
    _write_private(CLIENT_HASHES, json.dumps(values, indent=2))


def set_user_hash(name, encoded, exists):
    """Create or update a Kopia account. The hash goes through stdin, never on the command line."""
    verb = "set" if exists else "add"
    # name matches NAME_PATTERN on both sides of the @, so it needs no shell quoting
    kopia([], stdin=encoded + "\n", script=f'read -r h; {KOPIA} server user {verb} {name} --user-password-hash="$h"')


def set_client_password(name, users=None):
    """Give the account a new random password, store only its hash and return the password.

    The caller holds clients_lock.
    """
    password = generate_password()
    encoded = hash_password(password)
    if users is None:
        users = {u["username"] for u in kopia_json(["server", "user", "list"]) or []}
    # Account first: a failure leaves the stored hash matching the account
    set_user_hash(name, encoded, exists=name in users)
    hashes = load_client_hashes()
    hashes[name] = encoded
    save_client_hashes(hashes)
    return password


def client_name(username, hostname):
    return f"{username}@{hostname}"



def _scrypt(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P,
                          maxmem=128 * 1024 * 1024, dklen=HASH_LEN)


def hash_password(password):
    """Encode a hash the way `kopia server user add --user-password-hash` expects it."""
    salt = os.urandom(SALT_LEN)
    payload = salt + _scrypt(password, salt)
    doc = {"passwordHashVersion": SCRYPT_HASH_VERSION, "passwordHash": base64.b64encode(payload).decode()}
    return base64.b64encode(json.dumps(doc, separators=(",", ":")).encode()).decode()


def hash_matches(encoded, profile):
    """True when an encoded hash of hash_password() is the one of a `server user list --json` profile."""
    try:
        doc = json.loads(base64.b64decode(encoded))
    except ValueError:
        return False
    return (doc.get("passwordHashVersion") == profile.get("passwordHashVersion", SCRYPT_HASH_VERSION)
            and doc.get("passwordHash") == profile.get("passwordHash"))





def cert_fingerprint(path=CERT):
    out = subprocess.run(["openssl", "x509", "-in", path, "-noout", "-fingerprint", "-sha256"],
                         check=True, capture_output=True, text=True).stdout
    return out.strip().split("=", 1)[1].replace(":", "").lower()



# The journal gets the console output: the debug log files only filled the container
KOPIA = "kopia --disable-file-logging --disable-content-log"


def kopia(args, stdin=None, script=None, check=True, timeout=600):
    """Run kopia inside the server container with the current secrets.

    Secrets reach the process through --env-file and stdin, never through the command line.
    With script, args is ignored and the shell snippet runs instead, reading stdin.
    """
    cmd = ["podman", "exec", "-i", "--env-file", KOPIA_ENV, CONTAINER]
    cmd += ["sh", "-c", script] if script else KOPIA.split() + args
    proc = subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=timeout)
    if check and proc.returncode != 0:
        log(proc.stderr.strip())
        # Only the subcommand: later arguments can hold a password hash
        raise RuntimeError(f"kopia {' '.join(args[:3]) if not script else 'script'} failed ({proc.returncode})")
    return proc


# Present while the cluster backup copies the repository, holds the time the pause started
MAINTENANCE_PAUSED = "maintenance-paused"


def set_maintenance(enabled):
    """Turn the quick and full maintenance of the repository on or off.

    The setting lives in the repository, so a repository restored from a backup comes back paused.
    """
    flag = "true" if enabled else "false"
    kopia(["maintenance", "set", f"--enable-quick={flag}", f"--enable-full={flag}"])


def kopia_json(args):
    return json.loads(kopia(args + ["--json"]).stdout or "null")


# Policies of the machines and their folders, copied out of the repository by each cluster backup
POLICIES_DUMP = "policies.json"
# Left by restore-module, removed by the first apply that imported the dump
POLICIES_PENDING = "policies-pending"
# Restic pattern added to state-exclude.conf when the repository stays out of the cluster backup
REPOSITORY_EXCLUDE = "volumes/kopia-repository/data"


def dump_policies():
    """Save every policy but the global one, which configure-module rebuilds from the settings."""
    policies = json.loads(kopia(["policy", "export"]).stdout or "{}")
    policies.pop("(global)", None)
    tmp = POLICIES_DUMP + ".tmp"
    with open(tmp, "w") as f:
        json.dump(policies, f, indent=2)
    os.replace(tmp, POLICIES_DUMP)
    return len(policies)


def restore_policies():
    """Import the saved policies the repository lacks: all of them after a backup without the repository."""
    try:
        with open(POLICIES_DUMP) as f:
            saved = json.load(f)
    except FileNotFoundError:
        return 0
    present = set(json.loads(kopia(["policy", "export"]).stdout or "{}"))
    missing = {target: policy for target, policy in saved.items() if target not in present}
    if missing:
        kopia(["policy", "import"], stdin=json.dumps(missing))
    return len(missing)


def write_state_exclude(backup_repository, path=None):
    """Add or drop the repository pattern in the exclude list the core reads after module-dump-state.

    update-module brings back the shipped file, and the next backup writes the line again."""
    path = path or os.path.join(os.environ["AGENT_INSTALL_DIR"], "etc", "state-exclude.conf")
    with open(path) as f:
        lines = [line for line in f.read().splitlines() if line.strip() != REPOSITORY_EXCLUDE]
    if not backup_repository:
        lines.append(REPOSITORY_EXCLUDE)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, path)


def server_refresh():
    """Make the server read new users, ACLs and policies now instead of at the next index refresh."""
    port = os.environ.get("CLIENT_PORT", str(DEFAULT_PORT))
    script = (f'KOPIA_SERVER_USERNAME={CONTROL_USER} KOPIA_SERVER_PASSWORD="$KOPIA_SERVER_CONTROL_PASSWORD" '
              f'{KOPIA} server refresh --address=https://127.0.0.1:{port} '
              f'--server-cert-fingerprint={cert_fingerprint()}')
    kopia([], script=script)


def server_status(port=None, timeout=5):
    """Return the HTTP status of the server root, or None when it does not answer."""
    port = port or os.environ.get("CLIENT_PORT", str(DEFAULT_PORT))
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    opener = urllib.request.build_opener(NoRedirect, urllib.request.HTTPSHandler(context=ctx))
    try:
        return opener.open(f"https://127.0.0.1:{port}/", timeout=timeout).status
    except urllib.error.HTTPError as e:
        return e.code
    except (urllib.error.URLError, socket.timeout, ConnectionError, ssl.SSLError):
        return None


def wait_server(attempts=60):
    import time
    for _ in range(attempts):
        # Without credentials a running server answers 401
        if server_status() == 401:
            return True
        time.sleep(2)
    return False



def port_listening(port):
    out = subprocess.run(["ss", "-Htln", f"sport = :{port}"], capture_output=True, text=True).stdout
    return bool(out.strip())


def ports_taken(rdb, module_id, node_id):
    """Return {port: module} for the client ports of the other modules on this node."""
    taken = {}
    for key in rdb.scan_iter("module/*/environment"):
        other = key.split("/")[1]
        if other == module_id:
            continue
        env_node, env_port = rdb.hmget(key, "NODE_ID", "CLIENT_PORT")
        if env_node == str(node_id) and env_port and env_port.isdigit():
            taken[int(env_port)] = other
    return taken


def port_used_by_other_module(rdb, port, module_id, node_id):
    return ports_taken(rdb, module_id, node_id).get(int(port))



def own_route():
    """Return the route of this instance, {} when it has none, None when Traefik does not answer.

    agent.get_route() returns {} in both cases, so a slow Traefik would look like a missing route.
    """
    import agent
    response = agent.tasks.run(agent_id=agent.resolve_agent_id("traefik@node"), action="get-route",
                               data={"instance": os.environ["MODULE_ID"]},
                               extra={"isNotificationHidden": True})
    if response["exit_code"] != 0:
        return None
    return response["output"] or {}


def volume_info(name="kopia-repository"):
    """Return (path, bound) of a volume: bound is True when it is bound to a folder elsewhere."""
    out = subprocess.run(["podman", "volume", "inspect", name, "--format", "{{json .}}"],
                         capture_output=True, text=True)
    if out.returncode != 0:
        return None, False
    try:
        info = json.loads(out.stdout)
        info = info[0] if isinstance(info, list) else info
    except (ValueError, IndexError):
        print(f"cannot read podman volume inspect {name}", file=sys.stderr)
        return None, False
    options = info.get("Options") or {}
    # A volume on an additional disk is a bind mount: its mountpoint stays on the root disk
    bound = options.get("type") == "bind" or "bind" in (options.get("o") or "").split(",")
    if bound and options.get("device"):
        return options["device"], True
    return info.get("Mountpoint"), False


def volume_path(name="kopia-repository"):
    return volume_info(name)[0]


# The mail and the Status page compare the rounded percent, so both agree at the edge
DISK_WARNING_PERCENT = 85
# Lower than the alert, so a disk that moves around 85 % does not send a mail each hour
DISK_NORMAL_PERCENT = 80


def disk_usage(name="kopia-repository"):
    path, bound = volume_info(name)
    if not path:
        return None
    try:
        st = os.statvfs(path)
        # Only a bound volume names its disk: a default one may sit on a /home partition
        mount = mount_point(path) if bound else None
    except OSError as ex:
        # A missing additional disk must not hide the other cards of the Status page
        print(f"cannot read the disk of {path}: {ex}", file=sys.stderr)
        return None
    total = st.f_blocks * st.f_frsize
    if not total:
        # 0 % would look like a disk back to normal
        return None
    free = st.f_bavail * st.f_frsize
    used = total - st.f_bfree * st.f_frsize
    return {"total": total, "used": used, "free": free,
            "percent": round(used * 100 / total, 1),
            "warning_percent": DISK_WARNING_PERCENT, "mount": mount}


def mount_point(path):
    path = os.path.realpath(path)
    while not os.path.ismount(path):
        path = os.path.dirname(path)
    return path



# Every update pushes these to every instance, even after the admin saved the Policies page
DEFAULT_EXCLUDES = [
    ".cache", "Cache", "Caches", "cache2", "Temp", "tmp", "*.tmp", "~$*",
    "$RECYCLE.BIN", ".Trash-*", "node_modules", "Thumbs.db", ".DS_Store",
    "hiberfil.sys", "pagefile.sys", "swapfile.sys",
    # Windows and running apps lock these during a session, so Kopia cannot read them
    # without VSS, which needs admin rights. Kopia matches case, hence the brackets.
    "[nN][tT][uU][sS][eE][rR].[dD][aA][tT]*", "[uU][sS][rR][cC][lL][aA][sS][sS].[dD][aA][tT]*",
    "**/AppData/Local/Microsoft/Windows/WebCache/",
    "**/AppData/Local/Microsoft/Windows/WebCacheLock.dat",
    "**/AppData/Local/Packages/*/Settings/", "**/AppData/Local/Packages/*/SystemAppData/",
    "**/AppData/Local/Packages/**/EBWebView/", "**/AppData/Local/Comms/UnistoreDB/",
    "**/AppData/Roaming/kopia-ui/",
    # Image layers of rootless containers belong to other user IDs, so the user cannot read
    # them. Volumes stay in the backup: they hold user data.
    "**/.local/share/containers/storage/overlay*/", "**/.local/share/containers/storage/vfs*/",
    "**/.local/share/docker/overlay2/", "**/.local/share/docker/vfs/",
    # Flatpak apps put their cache there, out of reach of the .cache rule
    "**/.var/app/*/cache/",
    # The client keeps its own password there
    "repository.config.kopia-password",
]

# configure-module field: (environment variable, default, kind)
SETTINGS = {
    "snapshot_interval": ("SNAPSHOT_INTERVAL", 4, int),
    "keep_latest": ("KEEP_LATEST", 10, int),
    "keep_hourly": ("KEEP_HOURLY", 48, int),
    "keep_daily": ("KEEP_DAILY", 14, int),
    "keep_weekly": ("KEEP_WEEKLY", 8, int),
    "keep_monthly": ("KEEP_MONTHLY", 12, int),
    "keep_annual": ("KEEP_ANNUAL", 2, int),
    "compression": ("COMPRESSION", "zstd", str),
    # Only the patterns the admin adds: DEFAULT_EXCLUDES always apply on top
    "excludes": ("EXCLUDES", [], list),
    "owner_alert_hours": ("OWNER_ALERT_HOURS", 48, int),
    "admin_alert_hours": ("ADMIN_ALERT_HOURS", 96, int),
    "admin_recipients": ("ADMIN_RECIPIENTS", [], list),
    "alert_sender": ("ALERT_SENDER", "", str),
    "alert_language": ("ALERT_LANGUAGE", "en", str),
    "verify_percent": ("VERIFY_PERCENT", 10, int),
    "backup_repository": ("BACKUP_REPOSITORY", True, bool),
    # filesystem keeps the repository in the kopia-repository volume, s3 in a bucket. Fixed at the first configuration
    "repository_backend": ("REPOSITORY_BACKEND", "filesystem", str),
    "s3_endpoint": ("S3_ENDPOINT", "", str),
    "s3_region": ("S3_REGION", "", str),
    "s3_bucket": ("S3_BUCKET", "", str),
    "s3_prefix": ("S3_PREFIX", "", str),
    "s3_tls_verify": ("S3_TLS_VERIFY", True, bool),
    "cache_size_gb": ("CACHE_SIZE_GB", 10, int),
}


def _encode(value, kind):
    return json.dumps(value) if kind is list else str(value)


def _decode(raw, default, kind):
    if raw is None or raw == "":
        return default if kind is not list or raw is None else []
    if kind is bool:
        # bool("False") is true
        return raw == "True"
    try:
        return json.loads(raw) if kind is list else kind(raw)
    except ValueError:
        return default


SETTINGS_DEFAULTS = {env: _encode(default, kind) for env, default, kind in SETTINGS.values()}


def configure_request():
    """Read the configure-module request. A page that saves only its own fields keeps the saved host."""
    data = json.load(sys.stdin)
    data.setdefault("host", os.environ.get("TRAEFIK_HOST", ""))
    return data


def extra_excludes(patterns):
    """Drop the built-in patterns: a list saved before they were forced holds them too."""
    return [pattern for pattern in patterns if pattern not in DEFAULT_EXCLUDES]


def read_settings(env=None):
    env = os.environ if env is None else env
    settings = {field: _decode(env.get(var), default, kind) for field, (var, default, kind) in SETTINGS.items()}
    settings["excludes"] = extra_excludes(settings["excludes"])
    return settings


def settings_to_env(data):
    if "excludes" in data:
        data = dict(data, excludes=extra_excludes(data["excludes"]))
    return {var: _encode(data[field], kind) for field, (var, _, kind) in SETTINGS.items() if field in data}


# Under certs/ so the cluster backup keeps it, read by the containers in /certs
S3_CA = "certs/s3-ca.pem"
S3_SECRETS = ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY")


def is_s3(settings=None):
    settings = settings or read_settings()
    return settings.get("repository_backend") == "s3"


# Written by 40repository after a successful S3 connection
S3_CONNECTED = ".s3-connected"
# Written by restore-module and clone-module: the instance brings a repository without a connection
RESTORED = ".restored"


def locked_backend():
    """The backend of the repository already in use, or an empty string while none exists.

    A module from before the S3 mode has no REPOSITORY_BACKEND but a local repository."""
    backend = os.environ.get("REPOSITORY_BACKEND") or "filesystem"
    if os.path.exists(RESTORED):
        return backend
    if backend == "s3":
        return backend if os.path.exists(S3_CONNECTED) else ""
    path = volume_path()
    return backend if path and os.path.exists(os.path.join(path, "data", "kopia.repository.f")) else ""


def repository_in_backup(settings=None):
    """The cluster backup copies the repository volume only when it holds the repository."""
    settings = settings or read_settings()
    return not is_s3(settings) and settings["backup_repository"]


def s3_args(settings=None, has_ca=None):
    """Storage flags of kopia repository create and connect s3. The keys come from kopia.env."""
    settings = settings or read_settings()
    endpoint = settings["s3_endpoint"]
    scheme, _, rest = endpoint.partition("://")
    args = [f"--bucket={settings['s3_bucket']}", f"--endpoint={(rest if rest else endpoint).rstrip('/')}"]
    if rest and scheme == "http":
        args.append("--disable-tls")
    elif not settings["s3_tls_verify"]:
        args.append("--disable-tls-verification")
    elif os.path.exists(S3_CA) if has_ca is None else has_ca:
        args.append("--root-ca-pem-path=/" + S3_CA)
    if settings["s3_region"]:
        args.append(f"--region={settings['s3_region']}")
    if settings["s3_prefix"]:
        # Kopia glues the prefix to the blob names: without the slash it is not a folder
        args.append(f"--prefix={settings['s3_prefix'].rstrip('/')}/")
    return args


def connected_backend():
    """Storage type the running server uses (filesystem or s3), None when it does not answer."""
    try:
        return kopia_json(["repository", "status"])["storage"]["type"]
    except (RuntimeError, OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        return None


def s3_fingerprint(args, keys, ca_text):
    """What an S3 connection depends on: a change means connecting again."""
    return hashlib.sha256("\n".join(list(args) + list(keys) + [ca_text]).encode()).hexdigest()


def s3_connect_check(args, keys, ca_text, image):
    """Try to connect with a throwaway config: (ok, missing). missing is True when the place holds no repository."""
    check_env = "secrets/s3-check.env"
    check_ca = "secrets/s3-check-ca.pem"
    _write_private(check_env, "".join(f"{name}={value}\n" for name, value in zip(S3_SECRETS, keys)))
    _write_private(check_ca, ca_text)
    try:
        # The authority to try sits where s3_args expects the saved one
        proc = subprocess.run(["podman", "run", "--rm", "--env-file", KOPIA_ENV, "--env-file", check_env,
                               "--volume", f"./{check_ca}:/{S3_CA}:ro,z", "--entrypoint", "kopia", image,
                               "--disable-file-logging", "--disable-content-log",
                               "repository", "connect", "s3", "--config-file=/tmp/check.config",
                               "--cache-directory=/tmp/cache"] + list(args),
                              capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        log("S3 connection check timed out")
        return False, False
    finally:
        os.remove(check_env)
        os.remove(check_ca)
    if proc.returncode == 0:
        return True, False
    missing = "repository not initialized" in proc.stderr
    # An empty place is the normal answer before the first repository: not worth an error line
    if not missing:
        log(proc.stderr.strip())
    return False, missing


def storage_reachable(timeout=60):
    """Read one small blob through the server: False when the bucket does not answer."""
    # timeout(1) inside the container: killing podman exec alone leaves kopia running there
    script = f"timeout {timeout} {KOPIA} blob list --prefix=kopia.repository"
    try:
        proc = kopia([], script=script, check=False, timeout=timeout + 10)
    except subprocess.TimeoutExpired:
        return False
    return proc.returncode == 0


def effective_excludes(settings):
    return DEFAULT_EXCLUDES + settings["excludes"]


def alert_sender(settings=None):
    settings = settings or read_settings()
    return settings["alert_sender"] or f"noreply@{os.environ.get('TRAEFIK_HOST') or socket.getfqdn()}"


def global_policy_args(settings=None, current_ignore=()):
    """current_ignore is the ignore list stored now: Kopia drops --add-ignore when --clear-ignore is given."""
    s = settings or read_settings()
    args = ["policy", "set", "--global",
            f"--snapshot-interval={s['snapshot_interval']}h" if s["snapshot_interval"] else "--manual",
            f"--keep-latest={s['keep_latest']}", f"--keep-hourly={s['keep_hourly']}",
            f"--keep-daily={s['keep_daily']}", f"--keep-weekly={s['keep_weekly']}",
            f"--keep-monthly={s['keep_monthly']}", f"--keep-annual={s['keep_annual']}",
            f"--compression={s['compression']}"]
    excludes = effective_excludes(s)
    args += [f"--remove-ignore={pattern}" for pattern in current_ignore if pattern not in excludes]
    args += [f"--add-ignore={pattern}" for pattern in excludes if pattern not in current_ignore]
    return args



def parse_time(value):
    from datetime import datetime
    # Kopia writes nanoseconds, Python reads microseconds
    value = re.sub(r"(\.\d{6})\d+", r"\1", value).replace("Z", "+00:00")
    return datetime.fromisoformat(value)


def folder_key(path):
    """Compare folder paths the way a machine reports them: no trailing separator, Windows drive
    letter and path case ignored, since Windows paths are case-insensitive."""
    if re.match(r"^[A-Za-z]:\\", path) or path.startswith("\\\\"):
        return path.rstrip("\\").lower() if len(path) > 3 else path.lower()
    return path.rstrip("/") or "/"


def machine_snapshots(name):
    """Return the snapshot manifests of every source of a machine identity, incomplete ones too."""
    return [snap for snap in kopia_json(["snapshot", "list", "--all", "--incomplete"]) or []
            if client_name(snap["source"]["userName"], snap["source"]["host"]) == name]


def machine_policies(name):
    """Return the policies defined for a machine identity, its own user@host one included."""
    return [pol for pol in kopia_json(["policy", "list"]) or []
            if client_name(pol["target"]["userName"], pol["target"]["host"]) == name]


def machine_folders(name, policies=None, snapshots=None):
    """Return the folder paths of a machine: the ones with a policy and the ones with a snapshot."""
    policies = machine_policies(name) if policies is None else policies
    snapshots = machine_snapshots(name) if snapshots is None else snapshots
    return {pol["target"]["path"] for pol in policies if pol["target"]["path"]} | {s["source"]["path"] for s in snapshots}


class ExcludeError(ValueError):
    """The error key tells the UI why an exclusion is refused."""


GLOB_CHARS = "[]*?\\"


def escape_part(part):
    """Escape one path part so Kopia matches it as typed, gitignore style."""
    part = "".join("\\" + c if c in GLOB_CHARS else c for c in part)
    if part[0] in "#!":
        part = "\\" + part
    # A trailing space is dropped by gitignore unless escaped
    if part.endswith(" "):
        part = part[:-1] + "\\ "
    return part


def exclude_rule(kind, value):
    """Return the Kopia ignore rule of an exclusion of one folder. A path gets a leading / because
    Kopia reads it from the root of the backed up folder, so it skips that one path only."""
    if kind == "pattern":
        value = value.strip()
        if not value:
            raise ExcludeError("path_empty")
        if "/" in value or "\\" in value:
            raise ExcludeError("pattern_has_separator")
        if value[0] in "#!":
            raise ExcludeError("pattern_starts_special")
        return value
    # Kopia matches ignore rules with forward slashes, on Windows too
    parts = [p for p in value.replace("\\", "/").split("/") if p]
    if not parts:
        raise ExcludeError("path_empty")
    if any(p == ".." for p in parts):
        raise ExcludeError("path_goes_up")
    if any(p == "." for p in parts):
        raise ExcludeError("path_dot")
    return "/" + "/".join(escape_part(p) for p in parts)


def exclude_kind(rule):
    """Kind of a rule found in a policy: one the UI would write the same way, or raw, kept as is."""
    if "/" not in rule and rule[:1] not in "#!":
        return "pattern"
    if rule.startswith("/") and not rule.endswith("/") and not any(c in rule for c in "[]*?\\"):
        return "path"
    return "raw"


def client_ignore_targets(client, settings=None):
    """Return {policy target: ignore list} the module wants for a machine. Kopia does not merge ignore
    lists: the closest policy that has one replaces the others. So a folder with rules of its own gets
    the whole list, and the others get none and inherit the global one."""
    base = effective_excludes(settings or read_settings())
    name = client["name"]
    targets = {name: []}
    for folder, rules in (client.get("folder_excludes") or {}).items():
        if rules:
            targets[f"{name}:{folder}"] = base + [r["rule"] for r in rules]
    return targets


def adopt_client_excludes(clients, settings=None):
    """Bring the exclusions of every machine to one list per folder. It takes the rules set by hand on
    the policies of a machine never seen by this code, and it spreads the machine-wide patterns of an
    earlier format over each folder of the machine. Return the machines changed."""
    base = set(effective_excludes(settings or read_settings()))
    todo = [c for c in clients if "folder_excludes" not in c or "excludes" in c
            or any("label" in r for rules in (c.get("folder_excludes") or {}).values() for r in rules)]
    if not todo:
        return []
    policies = by_machine(kopia_json(["policy", "list"]), "target")
    snapshots = by_machine(kopia_json(["snapshot", "list", "--all"]), "source")
    for client in todo:
        name = client["name"]
        pols = policies.get(name, [])
        # The paths saved with a name rule must survive the rebuild below
        stored = {}
        if "folder_excludes" not in client:
            machine = []
            per_folder = {}
            for pol in pols:
                own = [p for p in (pol.get("files") or {}).get("ignore") or [] if p not in base]
                if pol["target"]["path"]:
                    per_folder[pol["target"]["path"]] = own
                else:
                    machine = own
        else:
            machine = list(client.get("excludes") or [])
            per_folder = {f: [r["rule"] for r in rules] for f, rules in client["folder_excludes"].items()}
            stored = {f: {r["rule"]: r for r in rules} for f, rules in client["folder_excludes"].items()}
        if machine:
            for folder in machine_folders(name, pols, snapshots.get(name, [])):
                per_folder.setdefault(folder, [])
        folders = {}
        for folder, rules in per_folder.items():
            merged = list(dict.fromkeys(rules + machine))
            if merged:
                kept = stored.get(folder, {})
                folders[folder] = []
                for r in merged:
                    entry = {"type": exclude_kind(r), "rule": r}
                    # Only the paths and their count go on: an old key such as label is what this migration drops
                    old = kept.get(r) or {}
                    if old.get("paths"):
                        entry["paths"] = old["paths"]
                        entry["error_count"] = old.get("error_count", len(old["paths"]))
                    folders[folder].append(entry)
        client["folder_excludes"] = folders
        client.pop("excludes", None)
    return [c["name"] for c in todo]


def drop_gone_folders(client, policies, snapshots):
    """Forget the rules of folders that have neither a policy nor a snapshot any more, so a sync never
    creates the policy of a folder removed elsewhere. Return the folders dropped."""
    excludes = client.get("folder_excludes") or {}
    known = {folder_key(f) for f in machine_folders(client["name"], policies, snapshots)}
    gone = [f for f in excludes if folder_key(f) not in known]
    for folder in gone:
        del excludes[folder]
    return gone


def sync_client_policies(clients=None, settings=None):
    """Write the ignore lists of every machine into its policies, and clear the ones left over.
    It may drop the rules of gone folders from clients: the caller holds clients_lock and saves them."""
    clients = load_clients() if clients is None else clients
    settings = settings or read_settings()
    all_policies = kopia_json(["policy", "list"]) or []
    current = {}
    for pol in all_policies:
        t = pol["target"]
        if t["userName"] or t["host"]:
            name = client_name(t["userName"], t["host"])
            target = f"{name}:{t['path']}" if t["path"] else name
            current[target] = (pol.get("files") or {}).get("ignore") or []
    policies = by_machine(all_policies, "target")
    snapshots = by_machine(kopia_json(["snapshot", "list", "--all"]), "source")
    changed = 0
    for client in clients:
        for folder in drop_gone_folders(client, policies.get(client["name"], []), snapshots.get(client["name"], [])):
            print(f"Forgot the exclusions of {client['name']}:{folder}, the folder is gone", file=sys.stderr)
        wanted = client_ignore_targets(client, settings)
        prefix = client["name"]
        for target, have in current.items():
            if (target == prefix or target.startswith(prefix + ":")) and target not in wanted and have:
                wanted[target] = []
        for target, want in wanted.items():
            have = current.get(target, [])
            if not want:
                if have:
                    kopia(["policy", "set", target, "--clear-ignore"])
                    changed += 1
                continue
            args = [f"--remove-ignore={p}" for p in have if p not in want]
            args += [f"--add-ignore={p}" for p in dict.fromkeys(want) if p not in have]
            if args:
                kopia(["policy", "set", target] + args)
                changed += 1
    return changed


# About 200 bytes each: 1000 errors keep the task output near 200 KB
MAX_LISTED_ERRORS = 1000


def snapshot_errors(snap):
    """Return (count, ignored, [{path, error}]) of the files and folders a snapshot could not read.
    Kopia lists the errors a policy ignores among the others, with nothing to tell them apart,
    so the count comes from the stats and the list may hold the ignored ones too."""
    summ = (snap.get("rootEntry") or {}).get("summ") or {}
    stats = snap.get("stats") or {}
    errors = [{"path": e.get("path", ""), "error": e.get("error", "")} for e in summ.get("errors") or []]
    count = stats.get("errorCount", summ.get("numFailed", 0))
    ignored = stats.get("ignoredErrorCount", summ.get("numIgnoredErrors", 0))
    return count, ignored, errors[:MAX_LISTED_ERRORS]


def plain_name(rule):
    """Tell if a pattern rule is one exact name, with no gitignore character to interpret."""
    return bool(rule) and "/" not in rule and rule[0] not in "#!" and rule.strip() == rule \
        and not any(c in rule for c in GLOB_CHARS)


def path_excluded(path, rules, names=()):
    """Tell if a path rule skips this path or one of its parent folders, or a name rule one of its parts.
    Other pattern and raw rules are not matched: a wrong guess would hide a real error."""
    try:
        rule = exclude_rule("path", path)
    except ExcludeError:
        return False
    parts = rule.split("/")
    if any(p in names for p in path.replace("\\", "/").split("/")):
        return True
    return any("/".join(parts[:i]) in rules for i in range(2, len(parts) + 1))


def errors_excluded(count, ignored, errors, excludes):
    """Tell if the admin excluded every path the last backup could not read, so its errors
    go away with the next one. A cut list, or an error of the folder itself, cannot be told.
    Kopia lists the ignored errors too, so they must be excluded as well."""
    if not count or len(errors) < count + ignored:
        return False
    rules = {r["rule"] for r in excludes if r.get("type") == "path"}
    names = {r["rule"] for r in excludes if r.get("type") == "pattern" and plain_name(r["rule"])}
    return all(path_excluded(e["path"], rules, names) for e in errors)


def snapshot_size(snap):
    """Return the bytes of the files a snapshot holds, before deduplication and compression."""
    summ = (snap.get("rootEntry") or {}).get("summ") or {}
    return (snap.get("stats") or {}).get("totalSize", summ.get("size"))


# A machine clock may run a little ahead: past this margin, a snapshot date is wrong, not a backup
FUTURE_MARGIN_HOURS = 1


def usable_snapshot(snap, now):
    from datetime import timedelta
    return not snap.get("incomplete") and parse_time(snap["endTime"]) <= now + timedelta(hours=FUTURE_MARGIN_HOURS)


def newest_snapshots(snapshots, now):
    """Return {path: newest usable snapshot}: complete, and not dated in the future."""
    newest = {}
    for snap in snapshots:
        if not usable_snapshot(snap, now):
            continue
        path = snap["source"]["path"]
        if path not in newest or parse_time(snap["endTime"]) > parse_time(newest[path]["endTime"]):
            newest[path] = snap
    return newest


def folder_disabled(policy):
    """True when disable-client-folder switched the folder to manual scheduling: the machine keeps
    the snapshots but takes no new one."""
    return bool((policy.get("scheduling") or {}).get("manual"))


def by_machine(manifests, key):
    """Group snapshot or policy manifests by user@host, from one kopia call for every machine."""
    grouped = {}
    for item in manifests or []:
        grouped.setdefault(client_name(item[key]["userName"], item[key]["host"]), []).append(item)
    return grouped


def lateness(age_hours, settings):
    if age_hours >= settings["admin_alert_hours"]:
        return "late_admin"
    if age_hours >= settings["owner_alert_hours"]:
        return "late"
    return "ok"


def _since_value(raw, now):
    from datetime import datetime
    try:
        value = datetime.fromisoformat(raw)
    except (TypeError, ValueError):
        return now
    # A naive or future date cannot be trusted: count as a folder seen for the first time
    if value.tzinfo is None or value > now:
        return now
    return value


def first_run_start(alerts, client, snapshots, now):
    """On the first run, for a machine the old version warned: the date it counted from, which a
    folder without any backup keeps. None otherwise."""
    from datetime import datetime
    if not alerts.first_run or not alerts.machines.get(client["name"]):
        return None
    ends = [parse_time(snap["endTime"]) for snap in snapshots if usable_snapshot(snap, now)]
    if ends:
        return max(ends)
    return datetime.fromisoformat(client["created"]) if client.get("created") else None


def folder_states(snapshots, policies, since, settings, now, unseen=None):
    """Return {path: state} for every folder of one machine: each path with a policy or a snapshot.
    since is {path: iso} from alerts.json, or None before kopia-check recorded any. On that first
    run, unseen is where a folder without any backup counts from, now when None. Paths match
    exactly, as Kopia does."""
    newest = newest_snapshots(snapshots, now)
    ahead = {snap["source"]["path"] for snap in snapshots
             if not snap.get("incomplete") and not usable_snapshot(snap, now)}
    policy = {pol["target"]["path"]: pol for pol in policies if pol["target"]["path"]}
    result = {}
    for path in machine_folders(None, policies, snapshots):
        disabled = path in policy and folder_disabled(policy[path])
        snap = newest.get(path)
        last = parse_time(snap["endTime"]) if snap else None
        entry = {"policy": path in policy, "disabled": disabled, "snapshot": snap,
                 "last_backup": last.isoformat() if last else None, "since": None, "age_hours": None,
                 "state": "disabled" if disabled else "ok", "clock_ahead": path in ahead}
        if not disabled:
            if since is None:
                # First run: nobody knows when the folder was added, its last backup is the best guess
                start = last or unseen or now
            else:
                start = _since_value(since.get(path), now) if path in since else now
            base = max(start, last) if last else start
            age = max(0.0, (now - base).total_seconds() / 3600)
            entry.update(since=start.isoformat(), age_hours=round(age, 1), state=lateness(age, settings))
        result[path] = entry
    return result


def client_reports(settings, alerts, now):
    """Return, for each machine, its public status, its folder states, and the entries that count
    for the late mails, or None when nothing can be evaluated. alerts gives the since values."""
    from datetime import datetime
    snapshots = by_machine(kopia_json(["snapshot", "list", "--all", "--incomplete"]), "source")
    policies = by_machine(kopia_json(["policy", "list"]), "target")
    reports = []
    for client in load_clients():
        name = client["name"]
        mine = snapshots.get(name, [])
        folders = folder_states(mine, policies.get(name, []), alerts.since(name), settings, now,
                                first_run_start(alerts, client, mine, now))
        used = [f for f in folders.values() if f["snapshot"]]
        enabled = [f for f in folders.values() if not f["disabled"]]
        end = max((parse_time(f["snapshot"]["endTime"]) for f in used), default=None)
        age = state = None
        entries = None
        if folders and not enabled:
            # Nothing left to back up: never late
            state, entries = "disabled", []
        elif end is None:
            state = "never_seen"
            # A machine that never backed up counts from the day its account was created
            if client.get("created"):
                created_age = max(0.0, (now - datetime.fromisoformat(client["created"])).total_seconds() / 3600)
                entries = [{"path": "", "age_hours": created_age, "last_backup": None,
                            "state": lateness(created_age, settings),
                            "clock_ahead": any(f["clock_ahead"] for f in folders.values())}]
        else:
            age = max(f["age_hours"] for f in enabled)
            state = lateness(age, settings)
            entries = [dict(path=path, **{k: f[k] for k in ("age_hours", "last_backup", "state", "clock_ahead")})
                       for path, f in folders.items() if not f["disabled"]]
        newest = [f["snapshot"] for f in used if not f["disabled"]]
        sizes = [size for size in map(snapshot_size, newest) if size is not None]
        excludes = client.get("folder_excludes") or {}
        failing = [(snap, snapshot_errors(snap)) for snap in newest]
        failing = [(snap, errs) for snap, errs in failing if errs[0]]
        error_ends = [parse_time(snap["endTime"]) for snap, _ in failing]
        status = dict(client, folder_count=len(folders), last_backup=end.isoformat() if end else None,
                      age_hours=age, state=state, total_size=sum(sizes) if sizes else None,
                      error_count=sum(errs[0] for _, errs in failing),
                      errors_excluded=bool(failing) and all(
                          errors_excluded(*errs, excludes.get(snap["source"]["path"], []))
                          for snap, errs in failing),
                      last_error_backup=max(error_ends).isoformat() if error_ends else None)
        reports.append({"status": status, "folders": folders, "entries": entries})
    return reports


def clients_status(settings=None):
    """Merge the machine list with the state of its worst enabled folder.
    A machine with folders, all disabled, is `disabled`. One without any folder stays `never_seen`.
    error_count sums the read errors and total_size the bytes of the newest usable snapshot
    of each folder still enabled.
    last_error_backup is the end time of the newest of those snapshots.
    errors_excluded is true when every folder with errors has all its error paths excluded."""
    from datetime import datetime, timezone
    import kopia_alerts
    now = datetime.now(timezone.utc)
    # Read only: kopia-check is the one writer of alerts.json
    alerts = kopia_alerts.State.load(kopia_alerts.PATH, now)
    return [r["status"] for r in client_reports(settings or read_settings(), alerts, now)]



def send_mail(rdb, recipients, subject, body, sender=None):
    import smtplib
    from email.message import EmailMessage
    import agent
    conf = agent.get_smarthost_settings(rdb)
    if not conf["enabled"]:
        raise RuntimeError("smarthost_disabled")
    msg = EmailMessage()
    msg["From"] = sender or alert_sender()
    msg["To"] = ", ".join(recipients)
    msg["Subject"] = subject
    msg.set_content(body)
    ctx = ssl.create_default_context()
    if not conf["tls_verify"]:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    host = conf["host"]
    if conf["encrypt_smtp"] == "tls":
        smtp = smtplib.SMTP_SSL(host, conf["port"], context=ctx, timeout=30)
    else:
        smtp = smtplib.SMTP(host, conf["port"], timeout=30)
        if conf["encrypt_smtp"] == "starttls":
            smtp.starttls(context=ctx)
    with smtp:
        if conf["username"]:
            smtp.login(conf["username"], conf["password"])
        refused = smtp.send_message(msg)
    if refused:
        # The mail counts as sent for the others, so only this log names the refused ones
        log(agent.SD_WARNING + "mail refused for " + "; ".join(
            f"{address} ({code} {text.decode(errors='replace') if isinstance(text, bytes) else text})"
            for address, (code, text) in refused.items()))
    return list(refused)


def free_port(rdb, start=DEFAULT_PORT):
    taken = ports_taken(rdb, os.environ["MODULE_ID"], os.environ["NODE_ID"])
    port = start
    while port in taken or port_listening(port):
        port += 1
    return port
