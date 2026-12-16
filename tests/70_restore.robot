*** Settings ***
Library    SSHLibrary
Resource    kopia.resource
Suite Teardown    Execute Command    rm -rf /root/kopia-restore-home /root/kopia-restore.sh /root/kopia-enroll.sh; test -n "${backup_id}" && api-cli run cluster/remove-backup --data '{"id": ${backup_id}}'

*** Variables ***
${backup_id}    ${EMPTY}
# 50_passwords resets the password of ci@runner: this suite enrolls its own machine
${CLIENT_LOCAL}    podman run --rm --network=host --add-host kopia.test.example.org:127.0.0.1 -e HOME=/home/u -e KOPIA_CONFIG_PATH=/home/u/.config/kopia/repository.config -e KOPIA_PERSIST_CREDENTIALS_ON_CONNECT=true -v /root/kopia-restore-home:/home/u:Z

*** Test Cases ***
Check if the cluster backup holds both instances
    # 60_s3 ends with a restart of RustFS: the restored S3 instance needs it again
    ${rc} =    Execute Command    for i in $(seq 30); do ${AWS} s3 ls s3://kopia-ci >/dev/null 2>&1 && exit 0; sleep 2; done; exit 1
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    # The local repository of the node, created like the core does when it is missing
    ${output}  ${rc} =    Execute Command    api-cli run cluster/list-backup-repositories | python3 -c 'import json,sys; print(next((r["id"] for r in json.load(sys.stdin)["repositories"] if r["provider"] == "cluster"), ""))'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    IF    '${output}' == ''
        ${output}  ${rc} =    Execute Command    api-cli run cluster/add-backup-repository --data "{\\"name\\": \\"Node local\\", \\"provider\\": \\"cluster\\", \\"url\\": \\"webdav:http://$(redis-cli hget node/1/vpn ip_address):4694\\", \\"password\\": \\"$(openssl rand -hex 32)\\", \\"parameters\\": {}}" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])'
        ...    return_rc=True
        Should Be Equal As Integers    ${rc}  0
    END
    Set Suite Variable    ${repository}    ${output}
    Put File    ${CURDIR}/../scripts/enroll.sh    /root/kopia-enroll.sh
    ${rc} =    Execute Command    api-cli run module/${module_id}/add-client --data '{"username": "ci", "hostname": "restore"}' | python3 -c 'import json,re,sys; open("/root/kopia-restore.sh","w").write(re.sub(r"curl -fsSL [^ ]+", "cat /enroll.sh", json.load(sys.stdin)["shell"]))'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${rc} =    Execute Command    mkdir -p /root/kopia-restore-home && echo restore-data > /root/kopia-restore-home/file.txt && ${CLIENT_LOCAL} -v /root/kopia-enroll.sh:/enroll.sh:ro,Z -v /root/kopia-restore.sh:/command.sh:ro,Z --entrypoint sh ${KOPIA_IMAGE} -c 'sh /command.sh >/dev/null && kopia snapshot create /home/u >/dev/null'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${local_count} =    Count snapshots    ${CLIENT_LOCAL}
    ${s3_count} =    Count snapshots    ${CLIENT_S3}
    Should Not Be Equal As Integers    ${local_count}    0
    Should Not Be Equal As Integers    ${s3_count}    0
    Set Suite Variable    ${local_count}
    Set Suite Variable    ${s3_count}
    ${local_uuid} =    Execute Command    runagent -m ${module_id} printenv MODULE_UUID
    ${s3_uuid} =    Execute Command    runagent -m ${s3_module_id} printenv MODULE_UUID
    Set Suite Variable    ${local_uuid}
    Set Suite Variable    ${s3_uuid}
    ${output}  ${rc} =    Execute Command    api-cli run cluster/add-backup --data '{"name": "kopia-ci", "repository": "${repository}", "schedule": "daily", "retention": 1, "instances": ["${module_id}", "${s3_module_id}"], "enabled": true}'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Set Suite Variable    ${backup_id}    ${output}
    ${rc} =    Execute Command    api-cli run cluster/run-backup --data '{"id": ${backup_id}}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Check if both instances come back after a loss
    FOR    ${instance}    IN    ${module_id}    ${s3_module_id}
        ${rc} =    Execute Command    remove-module --no-preserve ${instance}
        ...    return_rc=True  return_stdout=False
        Should Be Equal As Integers    ${rc}  0
    END
    ${restored} =    Restore instance    ${local_uuid}
    Set Global Variable    ${module_id}    ${restored}
    ${restored} =    Restore instance    ${s3_uuid}
    Set Global Variable    ${s3_module_id}    ${restored}

Check if the restored local instance runs with its history
    # A local backup carries the repository: the instance starts on its own
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user -q is-active kopia-server.service
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${count} =    Count snapshots    ${CLIENT_LOCAL}
    Should Be Equal As Integers    ${count}    ${local_count}
    ${output}  ${rc} =    Execute Command    ${CLIENT_LOCAL} --entrypoint sh ${KOPIA_IMAGE} -c 'kopia snapshot restore /home/u /tmp/restored >/dev/null && cat /tmp/restored/file.txt'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Contain    ${output}    restore-data

Check if the restored S3 instance waits for the admin
    # The source could still write to the bucket: nothing starts until the settings are saved
    ${rc} =    Execute Command    runagent -m ${s3_module_id} systemctl --user -q is-active kopia-server.service
    ...    return_rc=True  return_stdout=False
    Should Not Be Equal As Integers    ${rc}  0
    ${rc} =    Execute Command    api-cli run update-module --data '{"module_url": "${IMAGE_URL}", "instances": ["${s3_module_id}"], "force": true}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${rc} =    Execute Command    runagent -m ${s3_module_id} systemctl --user -q is-active kopia-server.service
    ...    return_rc=True  return_stdout=False
    Should Not Be Equal As Integers    ${rc}  0
    ${output}  ${rc} =    Execute Command    api-cli run module/${s3_module_id}/configure-module --data '{"repository_backend": "filesystem"}'
    ...    return_rc=True
    Should Not Be Equal As Integers    ${rc}  0
    Should Contain    ${output}    backend_locked

Check if the restored S3 instance starts on its bucket
    # The Save button of Settings sends the stored fields back, without the keys
    ${rc} =    Execute Command    api-cli run module/${s3_module_id}/get-configuration | python3 -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps({k: d[k] for k in ("host", "lets_encrypt", "client_port", "repository_backend", "s3_endpoint", "s3_region", "s3_bucket", "s3_prefix", "s3_tls_verify", "s3_ca_pem", "cache_size_gb")}))' | api-cli run module/${s3_module_id}/configure-module --data -
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${rc} =    Execute Command    runagent -m ${s3_module_id} systemctl --user -q is-active kopia-server.service
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${count} =    Count snapshots    ${CLIENT_S3}
    Should Be Equal As Integers    ${count}    ${s3_count}
    ${output}  ${rc} =    Execute Command    ${CLIENT_S3} --entrypoint sh ${KOPIA_IMAGE} -c 'kopia snapshot restore /home/u /tmp/restored >/dev/null && cat /tmp/restored/file.txt'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Contain    ${output}    s3-data

*** Keywords ***
Count snapshots
    # Seen from the machine, as a user browsing its history would
    [Arguments]    ${client}
    ${output}  ${rc} =    Execute Command    ${client} --entrypoint sh ${KOPIA_IMAGE} -c 'kopia snapshot list /home/u --json' | python3 -c 'import json,sys; print(len(json.load(sys.stdin)))'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    RETURN    ${output}

Restore instance
    [Arguments]    ${uuid}
    ${output}  ${rc} =    Execute Command    api-cli run cluster/restore-module --data '{"node": 1, "repository": "${repository}", "path": "kopia/${uuid}", "snapshot": "", "replace": false}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["module_id"])'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    RETURN    ${output}
