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
