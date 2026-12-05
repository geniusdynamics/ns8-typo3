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
    ${version}  ${rc} =    Execute Command
    ...    runagent -m ${module_id} podman exec --user=www-data typo3-app vendor/bin/typo3 --version --no-ansi
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}    0
    Should Match Regexp    ${version}    TYPO3.*14[.]3[.][0-9]+
    ${rc} =    Execute Command
    ...    runagent -m ${module_id} podman exec --user=www-data typo3-app php -r 'require "vendor/autoload.php"; require "/usr/local/lib/typo3/Ns8ValkeyBackend.php"; require "/usr/local/lib/typo3/Ns8LdapAuthentication.php";'
    ...    return_rc=True    return_stdout=False
    Should Be Equal As Integers    ${rc}    0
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

Check that the additional hostname serves a separate site
    ${page}  ${rc} =    Execute Command
    ...    runagent -m ${module_id} podman exec postgresql-app psql --no-psqlrc -U postgres -d typo3 -Atqc "INSERT INTO pages (pid,title,slug,doktype,is_siteroot) VALUES (0,'Secondary TYPO3 site','/',1,1) RETURNING uid"
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}    0
    ${rc} =    Execute Command
    ...    printf '%s\\n' '{"base":"http://${SECOND_HOST}/","rootPageId":${page},"languages":[{"title":"English","enabled":true,"languageId":0,"base":"/","locale":"en_US.UTF-8"}]}' | runagent -m ${module_id} podman exec -i -u www-data typo3-app sh -c 'mkdir -p config/sites/secondary && cat >config/sites/secondary/config.yaml'
    ...    return_rc=True    return_stdout=False
    Should Be Equal As Integers    ${rc}    0
    ${rc} =    Execute Command
    ...    printf '%s\\n' 'page = PAGE' 'page.10 = TEXT' 'page.10.value = Secondary TYPO3 site' | runagent -m ${module_id} podman exec -i -u www-data typo3-app sh -c 'cat >config/sites/secondary/setup.typoscript && vendor/bin/typo3 cache:flush'
    ...    return_rc=True    return_stdout=False
    Should Be Equal As Integers    ${rc}    0
    TYPO3 Homepage Should Contain    ${TEST_HOST}    Home
    TYPO3 Homepage Should Contain    ${SECOND_HOST}    Secondary TYPO3 site

Remove the additional TYPO3 hostname
    ${rc} =    Execute Command
    ...    api-cli run module/${module_id}/configure-module --data '{"host":"${TEST_HOST}","http2https":false,"sites":[]}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    Wait Until Keyword Succeeds    15 seconds    2 seconds    Additional Route Should Be Gone
    TYPO3 Backend Should Be Served    ${TEST_HOST}

Remote MCP is disabled by default
    MCP Route Should Return    ${TEST_HOST}    404

Enable the primary HTTPS MCP route
    ${rc} =    Execute Command
    ...    api-cli run module/${module_id}/configure-module --data '{"host":"${TEST_HOST}","http2https":false,"mcp_enabled":true}'
    ...    return_rc=True    return_stdout=False
    Should Be Equal As Integers    ${rc}    0
    Wait Until Keyword Succeeds    25 seconds    2 seconds    MCP Route Should Return    ${TEST_HOST}    401
    ${response}  ${rc} =    Execute Command
    ...    curl --insecure --silent --show-error --max-time 10 --header 'Authorization: Bearer ns8-test-invalid' --resolve ${TEST_HOST}:443:127.0.0.1 https://${TEST_HOST}/mcp
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}    0
    Should Contain    ${response}    Authentication failed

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

TYPO3 Homepage Should Contain
    [Arguments]    ${host}    ${content}
    ${output}  ${rc} =    Execute Command
    ...    curl --fail --silent --show-error --max-time 10 --resolve ${host}:80:127.0.0.1 http://${host}/
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}    0
    Should Contain    ${output}    ${content}

MCP Route Should Return
    [Arguments]    ${host}    ${expected}
    # The ephemeral QEMU installation has Traefik's test certificate.
    ${status}  ${rc} =    Execute Command
    ...    curl --insecure --silent --show-error --max-time 10 --output /dev/null --write-out '\%{http_code}' --resolve ${host}:443:127.0.0.1 https://${host}/mcp
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}    0
    Should Be Equal    ${status}    ${expected}
