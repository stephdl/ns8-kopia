*** Settings ***
Library    SSHLibrary
Resource    kopia.resource

*** Test Cases ***
Check if read errors of a backup are reported
    # Root in the client container reads any file, so drop the capabilities that bypass the modes
    ${rc} =    Execute Command    mkdir -p /root/kopia-ci-err && echo secret > /root/kopia-ci-err/locked && chmod 000 /root/kopia-ci-err/locked
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${rc} =    Execute Command    ${CLIENT} --cap-drop=DAC_OVERRIDE,DAC_READ_SEARCH -v /root/kopia-ci-err:/err:Z --entrypoint sh ${KOPIA_IMAGE} -c 'kopia snapshot create /err; true'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${output}  ${rc} =    Execute Command    api-cli run module/${module_id}/list-clients | python3 -c 'import json,sys; print([c["error_count"] for c in json.load(sys.stdin)["clients"] if c["name"] == "ci@runner"])'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Be Equal As Strings    ${output}    [1]
    ${output}  ${rc} =    Execute Command    api-cli run module/${module_id}/list-client-folders --data '{"name": "ci@runner"}' | python3 -c 'import json,sys; print([e["path"] for f in json.load(sys.stdin)["folders"] if f["path"] == "/err" for e in f["errors"]])'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Be Equal As Strings    ${output}    ['locked']
    ${rc} =    Execute Command    api-cli run module/${module_id}/remove-client-folder --data '{"name": "ci@runner", "path": "/err"}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${output}  ${rc} =    Execute Command    api-cli run module/${module_id}/list-clients | python3 -c 'import json,sys; print([c["error_count"] for c in json.load(sys.stdin)["clients"] if c["name"] == "ci@runner"])'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Be Equal As Strings    ${output}    [0]
    Execute Command    rm -rf /root/kopia-ci-err

Check if a folder can be added without the Kopia web UI
    ${rc} =    Execute Command    api-cli run module/${module_id}/add-client-folder --data '{"name": "ci@runner", "path": "C:\\\\Users\\\\ci\\\\Documents"}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${output}  ${rc} =    Execute Command    api-cli run module/${module_id}/list-client-folders --data '{"name": "ci@runner"}' | python3 -c 'import json,sys; print([f["policy"] for f in json.load(sys.stdin)["folders"] if f["path"].endswith("Documents")])'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Be Equal As Strings    ${output}    [True]

Check if a folder can be disabled, enabled and removed
    ${rc} =    Execute Command    api-cli run module/${module_id}/disable-client-folder --data '{"name": "ci@runner", "path": "/home/u"}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${output}  ${rc} =    Execute Command    api-cli run module/${module_id}/list-client-folders --data '{"name": "ci@runner"}' | python3 -c 'import json,sys; print([f["disabled"] for f in json.load(sys.stdin)["folders"] if f["path"] == "/home/u"])'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Be Equal As Strings    ${output}    [True]
    ${rc} =    Execute Command    api-cli run module/${module_id}/enable-client-folder --data '{"name": "ci@runner", "path": "/home/u"}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${output}  ${rc} =    Execute Command    api-cli run module/${module_id}/list-client-folders --data '{"name": "ci@runner"}' | python3 -c 'import json,sys; print([f["disabled"] for f in json.load(sys.stdin)["folders"] if f["path"] == "/home/u"])'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Be Equal As Strings    ${output}    [False]
    ${rc} =    Execute Command    api-cli run module/${module_id}/remove-client-folder --data '{"name": "ci@runner", "path": "/home/u"}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${output}  ${rc} =    Execute Command    api-cli run module/${module_id}/list-client-folders --data '{"name": "ci@runner"}' | python3 -c 'import json,sys; print(len([f for f in json.load(sys.stdin)["folders"] if f["path"] == "/home/u"]))'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Be Equal As Strings    ${output}    0

Check if a machine leaves out its own paths and patterns
    # Kopia keeps only the closest ignore list, so the folder must still skip the built-in and global patterns
    ${rc} =    Execute Command    for f in skip/f sub/skip/f keep/f .cache/f a.machx b.glob; do mkdir -p /root/kopia-ci-mx/$(dirname $f) && echo x > /root/kopia-ci-mx/$f; done
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${rc} =    Execute Command    api-cli run module/${module_id}/add-client-folder --data '{"name": "ci@runner", "path": "/mx"}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${output}  ${rc} =    Execute Command    api-cli run module/${module_id}/set-client-excludes --data '{"name": "ci@runner", "excludes": [], "folder_excludes": {"/mx": ["/opt/elsewhere"]}}'
    ...    return_rc=True
    Should Not Be Equal As Integers    ${rc}  0
    Should Contain    ${output}    path_outside_folders
    ${rc} =    Execute Command    api-cli run module/${module_id}/set-client-excludes --data '{"name": "ci@runner", "excludes": ["*.machx"], "folder_excludes": {"/mx": ["/mx/skip"]}}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${output}  ${rc} =    Execute Command    api-cli run module/${module_id}/list-client-folders --data '{"name": "ci@runner"}' | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["excludes"], [e["rule"] for f in d["folders"] if f["path"] == "/mx" for e in f["excludes"]])'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Be Equal As Strings    ${output}    ['*.machx'] ['/skip']
    # A pattern saved for every machine afterwards reaches the folder that has its own list
    ${rc} =    Execute Command    api-cli run module/${module_id}/configure-module --data "$(api-cli run module/${module_id}/get-configuration | python3 -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps({"host": d["host"], "excludes": d["excludes"] + ["*.glob"]}))')"
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${obj}  ${rc} =    Execute Command    ${CLIENT} -v /root/kopia-ci-mx:/mx:ro,Z --entrypoint sh ${KOPIA_IMAGE} -c 'kopia snapshot create /mx >/dev/null && kopia snapshot list /mx --json' | python3 -c 'import json,sys; print(json.load(sys.stdin)[-1]["rootEntry"]["obj"])'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    ${output}  ${rc} =    Execute Command    ${CLIENT} --entrypoint kopia ${KOPIA_IMAGE} ls -r ${obj} | python3 -c 'import sys; print(sorted(l.strip().split("/", 1)[1] for l in sys.stdin if not l.strip().endswith("/")))'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Be Equal As Strings    ${output}    ['keep/f', 'sub/skip/f']
    ${rc} =    Execute Command    api-cli run module/${module_id}/configure-module --data "$(api-cli run module/${module_id}/get-configuration | python3 -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps({"host": d["host"], "excludes": [p for p in d["excludes"] if p != "*.glob"]}))')"
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${rc} =    Execute Command    api-cli run module/${module_id}/set-client-excludes --data '{"name": "ci@runner", "excludes": [], "folder_excludes": {}}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${rc} =    Execute Command    api-cli run module/${module_id}/remove-client-folder --data '{"name": "ci@runner", "path": "/mx"}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    Execute Command    rm -rf /root/kopia-ci-mx
