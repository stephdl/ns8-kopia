#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""Enrollment commands of a machine. They hold its password only right after it is created or reset."""

import base64
import json
import os
import re
import shlex
import sys
import agent
import kopia_module as km
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SCRIPTS = "https://raw.githubusercontent.com/stephdl/ns8-kopia"


def script_ref():
    """Tag or commit the image is built from, so the machine gets the script of this module version."""
    try:
        with open(os.path.join(os.path.dirname(__file__), "git-ref")) as fp:
            ref = fp.read().strip()
    except OSError:
        ref = ""
    # A detached checkout gives HEAD, which is no ref on GitHub
    return ref if re.fullmatch(r"[0-9A-Za-z._/-]+", ref) and ref != "HEAD" else "main"


def ps_quote(value):
    return "'" + str(value).replace("'", "''") + "'"


def enrollment(client, password):
    url = f"https://{os.environ['TRAEFIK_HOST']}:{os.environ['CLIENT_PORT']}"
    fingerprint = km.cert_fingerprint()
    # Without a password the script cannot connect: the UI offers a reset instead
    secret = password or "PASSWORD-SHOWN-ONLY-ONCE"
    base = f"{SCRIPTS}/{script_ref()}/scripts"
    # The password goes through the environment, so it does not show in the process list
    args = (f"--url {shlex.quote(url)} --fingerprint {shlex.quote(fingerprint)} \\\n"
            f"    --username {shlex.quote(client['username'])} --hostname {shlex.quote(client['hostname'])}")
    shell = f"curl -fsSL {base}/enroll.sh \\\n    | KOPIA_PASSWORD={shlex.quote(secret)} sh -s -- {args}"
    server = f"{shell} \\\n    --server --interval {km.read_settings()['snapshot_interval']}"
    # The password is set inside the block, so a failed download does not leave it in the session
    powershell = (f"& {{ $env:KOPIA_PASSWORD={ps_quote(secret)}; try {{ "
                  f"& ([scriptblock]::Create((irm {base}/enroll.ps1))) "
                  f"-Url {ps_quote(url)} -Fingerprint {ps_quote(fingerprint)} "
                  f"-Username {ps_quote(client['username'])} -Hostname {ps_quote(client['hostname'])} "
                  f"}} finally {{ Remove-Item Env:KOPIA_PASSWORD -ErrorAction SilentlyContinue }} }}")
    return {"name": client["name"], "url": url, "fingerprint": fingerprint,
            "username": client["username"], "hostname": client["hostname"], "password": password or "",
            "powershell": powershell, "shell": shell, "server": server}


def _invalid_public_key():
    agent.set_status("validation-failed")
    json.dump([{"field": "public_key", "parameter": "public_key", "value": "", "error": "invalid_public_key"}], fp=sys.stdout)
    sys.exit(2)


def load_public_key(public_key):
    """Return the RSA key of the browser, None without one, or end the action with invalid_public_key.

    Call it before changing any state, so a bad key leaves nothing half done.
    """
    if public_key is None:
        return None
    try:
        key = serialization.load_der_public_key(base64.b64decode(public_key))
    except (ValueError, TypeError, UnsupportedAlgorithm):
        _invalid_public_key()
    if not isinstance(key, rsa.RSAPublicKey) or key.key_size < 2048:
        _invalid_public_key()
    return key


def seal(payload, key):
    """Encrypt payload for the browser that owns key (RSA-OAEP SHA-256 wrapping an AES-GCM key).

    The core keeps task output in Redis for hours: only ciphertext must land there.
    Without a key, the payload is returned as is, for api-cli users on the node.
    """
    if key is None:
        return payload
    aes_key = AESGCM.generate_key(bit_length=256)
    iv = os.urandom(12)
    data = AESGCM(aes_key).encrypt(iv, json.dumps(payload).encode(), None)
    wrapped = key.encrypt(aes_key, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    return {"sealed": {
        "key": base64.b64encode(wrapped).decode(),
        "iv": base64.b64encode(iv).decode(),
        "data": base64.b64encode(data).decode(),
    }}
