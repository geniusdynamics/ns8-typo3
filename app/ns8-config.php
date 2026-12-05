<?php

declare(strict_types=1);

$config = '/var/www/typo3/config/system/additional.local.php';
if (is_file($config)) {
    require $config;
}

// Traefik forwards these hostnames to the loopback-only application port.
$primary = getenv('TRAEFIK_HOST');
if (is_string($primary) && $primary !== '') {
    $sites = json_decode(getenv('TYPO3_SITE_ROUTES') ?: '[]', true, flags: JSON_THROW_ON_ERROR);
    $hosts = array_merge([$primary], array_column($sites, 'host'));
    $patterns = array_map(static fn (string $host): string => preg_quote($host, '/'), $hosts);
    $GLOBALS['TYPO3_CONF_VARS']['SYS']['trustedHostsPattern'] =
        '(?:' . implode('|', $patterns) . ')(?::[0-9]+)?';
}

$authFile = '/var/www/typo3/config/system/ns8-auth.json';
if (is_readable($authFile)) {
    $auth = json_decode(file_get_contents($authFile), true, flags: JSON_THROW_ON_ERROR);
    if (($auth['module_id'] ?? '') === getenv('MODULE_ID')) {
        if (!empty($auth['ldap'])) {
            require_once '/usr/local/lib/typo3/Ns8LdapAuthentication.php';
            $GLOBALS['TYPO3_CONF_VARS']['EXTCONF']['ns8']['ldap'] = $auth['ldap'];
            \TYPO3\CMS\Core\Utility\ExtensionManagementUtility::addService(
                'core', 'auth', 'ns8LdapAuthentication',
                [
                    'title' => 'NS8 LDAP',
                    'description' => 'Authenticate selected TYPO3 backend users against an NS8 directory',
                    'subtype' => 'authUserBE',
                    'available' => true,
                    'priority' => 76,
                    'quality' => 80,
                    'os' => '',
                    'exec' => '',
                    'className' => \NS8\Typo3\Ns8LdapAuthentication::class,
                ]
            );
        }
        if (!empty($auth['oidc'])) {
            $GLOBALS['TYPO3_CONF_VARS']['EXTENSIONS']['oidc'] = array_replace(
                $GLOBALS['TYPO3_CONF_VARS']['EXTENSIONS']['oidc'] ?? [],
                $auth['oidc']
            );
        }
    }
}

$valkeyFile = '/var/www/typo3/config/system/ns8-valkey.json';
if (is_readable($valkeyFile)) {
    $valkey = json_decode(file_get_contents($valkeyFile), true, flags: JSON_THROW_ON_ERROR);
    if (($valkey['module_id'] ?? '') === getenv('MODULE_ID') && !empty($valkey['nodes'])) {
        require_once '/usr/local/lib/typo3/Ns8ValkeyBackend.php';
        $GLOBALS['TYPO3_CONF_VARS']['EXTCONF']['ns8']['valkey'] = $valkey;
        $GLOBALS['TYPO3_CONF_VARS']['SYS']['caching']['cacheConfigurations']['pages']['backend'] =
            \NS8\Typo3\Ns8ValkeyBackend::class;
        $GLOBALS['TYPO3_CONF_VARS']['SYS']['caching']['cacheConfigurations']['pages']['options'] = [];
    }
}

$openbaoFile = '/var/www/typo3/config/system/ns8-openbao.json';
if (is_readable($openbaoFile)) {
    $openbao = json_decode(file_get_contents($openbaoFile), true, flags: JSON_THROW_ON_ERROR);
    if (($openbao['module_id'] ?? '') === getenv('MODULE_ID') && !empty($openbao['token'])) {
        $address = $openbao['address'];
        $host = parse_url($address, PHP_URL_HOST);
        if (is_string($host)) {
            $GLOBALS['TYPO3_CONF_VARS']['HTTP']['allowed_hosts'][] = $host;
        }
        putenv('TYPO3_NS8_OPENBAO_TOKEN=' . $openbao['token']);
        $GLOBALS['TYPO3_CONF_VARS']['EXTENSIONS']['nr_vault']['storageAdapter'] = 'hashicorp';
        $GLOBALS['TYPO3_CONF_VARS']['EXTENSIONS']['nr_vault']['hashicorp'] = [
            'address' => $address,
            'path' => $openbao['path'],
            'authMethod' => 'token',
            'tokenEnvVar' => 'TYPO3_NS8_OPENBAO_TOKEN',
            'allowInsecureHttp' => $openbao['address_type'] === 'vpn' && str_starts_with($address, 'http://'),
        ];
    }
}

// Match the HTTP entry point enforced by Apache. Turning on dynamic client
// registration is a separate administrator choice.
$GLOBALS['TYPO3_CONF_VARS']['EXTENSIONS']['ms_mcp_server']['mcpBasePath'] = '/mcp';
$GLOBALS['TYPO3_CONF_VARS']['EXTENSIONS']['ms_mcp_server']['dynamicClientRegistrationEnabled'] =
    getenv('TYPO3_MCP_DYNAMIC_REGISTRATION') === 'True';
