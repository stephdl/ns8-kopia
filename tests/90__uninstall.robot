*** Settings ***
Library    SSHLibrary
Resource    kopia.resource

*** Test Cases ***
Check if kopia is removed correctly
    ${rc} =    Execute Command    remove-module --no-preserve ${module_id}
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Check if the S3 instance and RustFS are removed
    ${installed} =    Run Keyword And Return Status    Variable Should Exist    \${s3_module_id}
    IF    ${installed}
        ${rc} =    Execute Command    remove-module --no-preserve ${s3_module_id}
        ...    return_rc=True  return_stdout=False
        Should Be Equal As Integers    ${rc}  0
    END
    Execute Command    podman rm -f ci-rustfs
    Execute Command    rm -rf /root/kopia-s3-home /root/kopia-s3.sh
