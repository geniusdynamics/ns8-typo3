*** Settings ***
Library    SSHLibrary

*** Variables ***
# Any resolvable-looking name: the schema demands a dot, nothing resolves it.
${TEST_HOST}    typo3.ns8-ci.test
${SECOND_HOST}    second.typo3.ns8-ci.test

*** Test Cases ***
Check if typo3 is installed correctly
    ${output}  ${rc} =    Execute Command    add-module ${IMAGE_URL} 1
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    &{output} =    Evaluate    ${output}
    Set Suite Variable    ${module_id}    ${output.module_id}

Check if typo3 can be configured
    ${rc} =    Execute Command
    ...    api-cli run module/${module_id}/configure-module --data '{"host":"${TEST_HOST}","http2https":false,"lets_encrypt":false,"adminUsername":"admin","adminPassword":"Local-Test-61!","adminEmail":"admin@example.org"}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Check if typo3 configuration reads back
    ${output}  ${rc} =    Execute Command    api-cli run module/${module_id}/get-configuration --data '{}'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    ${config} =    Evaluate    json.loads('''${output}''')    modules=json
    Should Be Equal    ${config}[host]    ${TEST_HOST}

Check that TYPO3 serves its backend through Traefik
    TYPO3 Backend Should Be Served    ${TEST_HOST}

Add an additional TYPO3 hostname
    ${rc} =    Execute Command
    ...    api-cli run module/${module_id}/configure-module --data '{"host":"${TEST_HOST}","http2https":false,"sites":[{"host":"${SECOND_HOST}","lets_encrypt":false}]}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${output}  ${rc} =    Execute Command    api-cli run module/${module_id}/get-configuration --data '{}'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    ${sites} =    Evaluate    json.loads($output)["sites"]    modules=json
    ${expected} =    Evaluate    [{"host": $SECOND_HOST, "lets_encrypt": False}]
    Should Be Equal    ${sites}    ${expected}
    Wait Until Keyword Succeeds    15 seconds    2 seconds    TYPO3 Backend Should Be Served    ${SECOND_HOST}
    TYPO3 Backend Should Be Served    ${TEST_HOST}

Remove the additional TYPO3 hostname
    ${rc} =    Execute Command
    ...    api-cli run module/${module_id}/configure-module --data '{"host":"${TEST_HOST}","http2https":false,"sites":[]}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    Wait Until Keyword Succeeds    15 seconds    2 seconds    Additional Route Should Be Gone
    TYPO3 Backend Should Be Served    ${TEST_HOST}

Check if typo3 is removed correctly
    ${rc} =    Execute Command    remove-module --no-preserve ${module_id}
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

*** Keywords ***
TYPO3 Backend Should Be Served
    [Arguments]    ${host}
    ${output}  ${rc} =    Execute Command
    ...    curl --fail --silent --show-error --location --max-time 10 --resolve ${host}:80:127.0.0.1 http://${host}/typo3/login
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Contain    ${output}    TYPO3

Additional Route Should Be Gone
    ${status}  ${rc} =    Execute Command
    ...    curl --silent --show-error --max-time 10 --output /dev/null --write-out '\%{http_code}' --resolve ${SECOND_HOST}:80:127.0.0.1 http://${SECOND_HOST}/typo3/login
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Be Equal    ${status}    404
