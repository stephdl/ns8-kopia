*** Settings ***
Library    SSHLibrary
Resource    kopia.resource

*** Variables ***
# Same recorder as 45_server.robot: one admin, mails printed, the disk faked at DISK_PERCENT. It prints the volume read on stderr
${RECORDER}    import os, runpy, shutil, sys, kopia_module as km; km.send_mail = lambda rdb, to, subject, body, sender=None: (print("MAIL " + subject), [])[1]; km.disk_usage = lambda name="kopia-repository": (print("DISK " + name, file=sys.stderr), (lambda p: dict(total=100, used=p, free=100 - p, percent=p, mount=None))(float(os.environ.get("DISK_PERCENT", "50"))))[1]; runpy.run_path(shutil.which("kopia-check"), run_name="__main__")
${ADMINS}    ["ci-admin@example.org"]

*** Test Cases ***
Check if a local S3 server is ready
    ${rc} =    Execute Command    ${RUSTFS}
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${rc} =    Execute Command    for i in $(seq 30); do ${AWS} s3 mb s3://kopia-ci && exit 0; sleep 2; done; exit 1
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Check if kopia can be installed with the S3 storage
    ${output}  ${rc} =    Execute Command    add-module ${IMAGE_URL} 1
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    &{output} =    Evaluate    ${output}
    Set Global Variable    ${s3_module_id}    ${output.module_id}
    # The module containers reach the RustFS port published on the node through the pasta gateway.
    # 51516 sits in the ephemeral range, where an outgoing connection of the node can hold it
    ${rc} =    Execute Command    api-cli run module/${s3_module_id}/configure-module --data '{"host": "${S3_HOST}", "client_port": 61516, "admin_password": "Admin-pass-2026", "repository_backend": "s3", "s3_endpoint": "http://host.containers.internal:19000", "s3_bucket": "kopia-ci", "s3_prefix": "ci/", "s3_access_key": "ciaccess", "s3_secret_key": "cisecret123", "cache_size_gb": 2}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${rc} =    Execute Command    ${AWS} s3 ls s3://kopia-ci/ci/kopia.repository
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${output}  ${rc} =    Execute Command    api-cli run module/${s3_module_id}/get-health | python3 -c 'import json,sys; s=json.load(sys.stdin)["storage"]; print(s["backend"], s["reachable"])'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Be Equal As Strings    ${output}    s3 True

Check if a machine backs up to the bucket
    Put File    ${CURDIR}/../scripts/enroll.sh    /root/kopia-enroll.sh
    ${rc} =    Execute Command    api-cli run module/${s3_module_id}/add-client --data '{"username": "ci", "hostname": "s3runner"}' | python3 -c 'import json,re,sys; open("/root/kopia-s3.sh","w").write(re.sub(r"curl -fsSL [^ ]+", "cat /enroll.sh", json.load(sys.stdin)["shell"]))'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${rc} =    Execute Command    mkdir -p /root/kopia-s3-home && echo s3-data > /root/kopia-s3-home/file.txt && head -c 20M /dev/urandom > /root/kopia-s3-home/big.bin
    ...    return_rc=True  return_stdout=False
    ${output}  ${rc} =    Execute Command    ${CLIENT_S3} -v /root/kopia-enroll.sh:/enroll.sh:ro,Z -v /root/kopia-s3.sh:/command.sh:ro,Z --entrypoint sh ${KOPIA_IMAGE} -c 'sh /command.sh && cd /home/u && sha256sum big.bin > /tmp/sums && kopia snapshot create /home/u && kopia snapshot restore /home/u /tmp/restored && cat /tmp/restored/file.txt && cd /tmp/restored && sha256sum -c /tmp/sums'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Contain    ${output}    s3-data
    Should Contain    ${output}    big.bin: OK
    # The packs are in the bucket, the repository volume of the node holds no repository
    ${output}  ${rc} =    Execute Command    ${AWS} s3 ls s3://kopia-ci/ci/ | grep -c ' p'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Not Be Equal As Strings    ${output}    0
    ${rc} =    Execute Command    runagent -m ${s3_module_id} sh -c 'test ! -e "$(podman volume inspect kopia-repository --format "{{.Mountpoint}}")/data/kopia.repository.f"'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Check if the storage cannot change once chosen
    ${output}  ${rc} =    Execute Command    api-cli run module/${s3_module_id}/configure-module --data '{"repository_backend": "filesystem"}'
    ...    return_rc=True
    Should Not Be Equal As Integers    ${rc}  0
    Should Contain    ${output}    backend_locked

Check if the cluster backup leaves the bucket alone
    ${rc} =    Execute Command    runagent -m ${s3_module_id} sh -c 'module-dump-state && grep -qx volumes/kopia-repository/data "$AGENT_INSTALL_DIR/etc/state-exclude.conf" && test ! -e maintenance-paused'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Check if new S3 keys reconnect the server
    ${rc} =    Execute Command    api-cli run module/${s3_module_id}/configure-module --data '{"s3_access_key": "ciaccess", "s3_secret_key": "wrong-secret"}'
    ...    return_rc=True  return_stdout=False
    Should Not Be Equal As Integers    ${rc}  0
    # The failed connect keeps the server running with the previous one
    ${rc} =    Execute Command    curl -sk -o /dev/null -w '\%{http_code}' https://127.0.0.1:$(runagent -m ${s3_module_id} printenv CLIENT_PORT)/ | grep -q 401
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${rc} =    Execute Command    api-cli run module/${s3_module_id}/configure-module --data '{"s3_access_key": "ciaccess", "s3_secret_key": "cisecret123"}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Check if an unreachable bucket shows on the Status page
    ${rc} =    Execute Command    podman stop ci-rustfs
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${output}  ${rc} =    Execute Command    api-cli run module/${s3_module_id}/get-health | python3 -c 'import json,sys; print(json.load(sys.stdin)["storage"]["reachable"])'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Be Equal As Strings    ${output}    False
    ${rc} =    Execute Command    podman start ci-rustfs
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Check if the S3 mode checks the cache disk
    # The timer must not run a check between two steps of this case
    ${rc} =    Execute Command    runagent -m ${s3_module_id} systemctl --user stop kopia-check.timer
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    # A first run puts alerts.json in its current format
    ${output}  ${errors}  ${rc} =    Run the S3 check on a disk    50
    Should Be Equal As Integers    ${rc}  0
    ${output}  ${errors}  ${rc} =    Run the S3 check on a disk    85
    Should Be Equal As Integers    ${rc}  0
    Should Be Equal As Strings    ${output.strip()}    MAIL Cache disk almost full on ${S3_HOST}
    ${reads} =    Evaluate    [l[5:] for l in $errors.splitlines() if l.startswith("DISK ")]
    Should Be Equal As Strings    ${reads}    ['kopia-cache']

*** Keywords ***
Run the S3 check on a disk
    [Arguments]    ${percent}
    ${output}  ${errors}  ${rc} =    Execute Command    runagent -m ${s3_module_id} sh -c 'cd "$AGENT_STATE_DIR" && ADMIN_RECIPIENTS="$1" DISK_PERCENT="$2" python3 -c "$0"' '${RECORDER}' '${ADMINS}' '${percent}'
    ...    return_stderr=True  return_rc=True
    RETURN    ${output}    ${errors}    ${rc}
