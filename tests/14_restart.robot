*** Settings ***
Library    SSHLibrary
Resource    kopia.resource
# An update must not cut the running backups: the server restarts only when a unit changed
Suite Setup    Settle the server
Suite Teardown    Restore the instance

*** Variables ***
@{UNITS}    kopia.service    kopia-server.service
${clone_id}    ${EMPTY}

*** Test Cases ***
Check if a forced update keeps the server running
    ${before} =    Server state
    # A hand edit of the global policy: the update must push the module value back
    ${keep} =    Global keep latest
    Execute Command    runagent -m ${module_id} python3 -c 'import kopia_module as km; km.kopia(["policy", "set", "--global", "--keep-latest=77"])'
    ${changed} =    Global keep latest
    Should Be Equal As Strings    ${changed}    77
    Update the module
    ${after} =    Server state
    Should Be Equal    ${after}    ${before}
    ${restored} =    Global keep latest
    Should Be Equal As Strings    ${restored}    ${keep}

Check if a changed comment keeps the server running
    # The drop-in adds a [Service] line, which is no comment: the first update restarts the server
    Write a drop-in    kopia-server.service    \# first comment
    Update the module
    ${before} =    Server state
    Write a drop-in    kopia-server.service    \# second comment
    Update the module
    ${after} =    Server state
    Should Be Equal    ${after}    ${before}
    [Teardown]    Remove the drop-ins

Check if a changed directive restarts the server
    FOR    ${unit}    IN    @{UNITS}
        # Without the drop-ins and settled, so the restart below comes from the directive alone
        Remove the drop-ins
        Update the module
        ${before} =    Server state
        Write a drop-in    ${unit}    TimeoutStopSec=71
        Update the module
        ${after} =    Server state
        Should Not Be Equal    ${after}    ${before}
    END
    [Teardown]    Remove the drop-ins

Check if an update starts a stopped server
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user stop kopia.service kopia-server.service
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    Unit state should be    ${module_id}    kopia-server.service    inactive
    Update the module
    Unit state should be    ${module_id}    kopia.service    active
    Unit state should be    ${module_id}    kopia-server.service    active

Check if an update leaves a waiting clone stopped
    # The clone keeps the client port of its source, so it waits for the admin
    ${output}  ${rc} =    Execute Command    api-cli run cluster/clone-module --data '{"module": "${module_id}", "node": 1, "replace": false}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["module_id"])'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Set Suite Variable    ${clone_id}    ${output.strip()}
    # The core enabled the timers of the clone: the update must not touch them
    ${rc} =    Execute Command    runagent -m ${clone_id} systemctl --user disable --now kopia-check.timer kopia-verify.timer
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    # The core stops the source and starts it again during the clone
    Wait until the server answers
    ${source} =    Server state
    ${rc} =    Execute Command    api-cli run update-module --data '{"force":true,"module_url":"${IMAGE_URL}","instances":["${clone_id}"]}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    Unit state should be    ${clone_id}    kopia.service    inactive
    Unit state should be    ${clone_id}    kopia-check.timer    inactive
    Unit state should be    ${clone_id}    kopia-verify.timer    inactive
    ${output} =    Execute Command    runagent -m ${clone_id} systemctl --user is-enabled kopia-check.timer kopia-verify.timer kopia.service; true
    Should Be Equal As Strings    ${output}    disabled\ndisabled\ndisabled
    ${after} =    Server state
    Should Be Equal    ${after}    ${source}

*** Keywords ***
Settle the server
    # A first update, so no case depends on a fingerprint left by an older release
    Update the module

Update the module
    ${rc} =    Execute Command    api-cli run update-module --data '{"force":true,"module_url":"${IMAGE_URL}","instances":["${module_id}"]}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    Wait until the server answers

Wait until the server answers
    ${rc} =    Execute Command    for i in $(seq 30); do curl -sk -o /dev/null -w '\%{http_code}' https://127.0.0.1:$(runagent -m ${module_id} printenv CLIENT_PORT)/ | grep -q 401 && exit 0; sleep 2; done; exit 1
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Server state
    # Container ID and start time: both change when the server restarts
    ${output}  ${rc} =    Execute Command    runagent -m ${module_id} podman inspect kopia-server --format '{{.Id}} {{.State.StartedAt}}'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    RETURN    ${output.strip()}

Global keep latest
    ${output}  ${rc} =    Execute Command    runagent -m ${module_id} python3 -c 'import kopia_module as km; print(km.kopia_json(["policy", "show", "--global"])["retention"]["keepLatest"])'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    RETURN    ${output.strip()}

Unit state should be
    [Arguments]    ${instance}    ${unit}    ${expected}
    ${output} =    Execute Command    runagent -m ${instance} systemctl --user is-active ${unit}; true
    Should Be Equal As Strings    ${output}    ${expected}

Write a drop-in
    [Arguments]    ${unit}    ${line}
    # The state folder sits next to the systemd one in the home of the instance
    ${rc} =    Execute Command    runagent -m ${module_id} sh -c 'd="$AGENT_STATE_DIR/../systemd/user/$0.d" && mkdir -p "$d" && printf "[Service]\\n%s\\n" "$1" > "$d/ops92.conf" && systemctl --user daemon-reload' ${unit} '${line}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Remove the drop-ins
    FOR    ${unit}    IN    @{UNITS}
        Execute Command    runagent -m ${module_id} sh -c 'd="$AGENT_STATE_DIR/../systemd/user/$0.d"; rm -f "$d/ops92.conf"; rmdir "$d"' ${unit}
    END
    Execute Command    runagent -m ${module_id} systemctl --user daemon-reload

Restore the instance
    # Runs after a failed case too: the next suites need the module as the install left it
    IF    '${clone_id}' != ''
        Run Keyword And Ignore Error    Execute Command    remove-module --no-preserve ${clone_id}
    END
    Remove the drop-ins
    Execute Command    runagent -m ${module_id} systemctl --user reset-failed
    Update the module
