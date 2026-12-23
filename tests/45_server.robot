*** Settings ***
Library    SSHLibrary
Library    Collections
Resource    kopia.resource
Suite Setup    Prepare the server tests
Suite Teardown    Restore the server

*** Variables ***
# CI has no smarthost: the real kopia-check runs with one admin, a mail recorder and a short wait
${RECORDER}    import runpy, shutil, kopia_module as km; wait = km.wait_server; km.wait_server = lambda attempts=60: wait(2); km.send_mail = lambda rdb, to, subject, body, sender=None: (print("MAIL " + subject), [])[1]; runpy.run_path(shutil.which("kopia-check"), run_name="__main__")
${ADMINS}    ["ci-admin@example.org"]

*** Test Cases ***
Check if the hourly check runs without a server
    Stop the server
    # The unit waits about 2 minutes for a server that does not come back
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user start kopia-check.service
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${output} =    Execute Command    runagent -m ${module_id} systemctl --user show -p Result --value kopia-check.service
    Should Be Equal As Strings    ${output}    success
    ${output} =    Execute Command    runagent -m ${module_id} systemctl --user show -p ExecMainStatus --value kopia-check.service
    Should Be Equal As Strings    ${output}    0

Check if a stopped server sends one mail
    Stop the server
    ${first}  ${rc} =    Run the check
    Should Be Equal As Integers    ${rc}  0
    ${second}  ${rc} =    Run the check
    Should Be Equal As Integers    ${rc}  0
    Should Be Equal As Strings    ${first}    MAIL Kopia server down on kopia.test.example.org
    Should Be Empty    ${second}
    ${after} =    Read alerts
    Should Be Equal    ${after}[server_up]    ${False}
    # The machines, the folders and the bucket state stay as they were before the first case
    Remove From Dictionary    ${after}    server_up
    Should Be Equal    ${after}    ${baseline}

Check if the return of the server sends one mail
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user start kopia.service
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    Wait for the server
    ${first}  ${rc} =    Run the check
    Should Be Equal As Integers    ${rc}  0
    ${second}  ${rc} =    Run the check
    Should Be Equal As Integers    ${rc}  0
    Should Contain X Times    ${first}    MAIL Kopia server back on kopia.test.example.org    1
    Should Not Contain    ${second}    MAIL Kopia server
    ${after} =    Read alerts
    Should Be Equal    ${after}[server_up]    ${True}

Check if a disabled instance sends nothing
    ${before} =    Execute Command    runagent -m ${module_id} sh -c 'cat "$AGENT_STATE_DIR/alerts.json"'
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user disable --now kopia.service
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${start} =    Get Time    epoch
    ${output}  ${rc} =    Run the check
    ${end} =    Get Time    epoch
    Should Be Equal As Integers    ${rc}  0
    # A check that waited for the server would take 2 minutes or more
    Should Be True    ${end} - ${start} < 30
    Should Be Empty    ${output}
    ${after} =    Execute Command    runagent -m ${module_id} sh -c 'cat "$AGENT_STATE_DIR/alerts.json"'
    Should Be Equal As Strings    ${after}    ${before}

*** Keywords ***
Prepare the server tests
    # The timer must not run a check between two steps of a case
    Execute Command    runagent -m ${module_id} systemctl --user stop kopia-check.timer
    Wait for the server
    # A first run puts alerts.json in its current format, so the cases compare the same keys
    ${output}  ${rc} =    Run the check
    Should Be Equal As Integers    ${rc}  0
    ${baseline} =    Read alerts
    Set Suite Variable    ${baseline}

Run the check
    ${output}  ${rc} =    Execute Command    runagent -m ${module_id} sh -c 'cd "$AGENT_STATE_DIR" && ADMIN_RECIPIENTS="$1" python3 -c "$0"' '${RECORDER}' '${ADMINS}'
    ...    return_rc=True
    RETURN    ${output.strip()}    ${rc}

Read alerts
    ${output} =    Execute Command    runagent -m ${module_id} sh -c 'cat "$AGENT_STATE_DIR/alerts.json"'
    ${data} =    Evaluate    json.loads($output)    modules=json
    RETURN    ${data}

Stop the server
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user stop kopia-server.service
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Wait for the server
    ${rc} =    Execute Command    for i in $(seq 30); do curl -sk -o /dev/null -w '\%{http_code}' https://127.0.0.1:$(runagent -m ${module_id} printenv CLIENT_PORT)/ | grep -q 401 && exit 0; sleep 2; done; exit 1
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Restore the server
    # Runs after a failed case too: the next suites need an enabled and answering server
    Execute Command    runagent -m ${module_id} systemctl --user enable kopia.service
    Execute Command    runagent -m ${module_id} systemctl --user start kopia.service
    Execute Command    runagent -m ${module_id} systemctl --user reset-failed
    Execute Command    runagent -m ${module_id} systemctl --user start kopia-check.timer
    Wait for the server
