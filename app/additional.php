<?php

declare(strict_types=1);

// The NS8 route supplies the exact hostname. The application port is loopback-only.
$hostname = getenv('TRAEFIK_HOST');
if (is_string($hostname) && $hostname !== '') {
    $GLOBALS['TYPO3_CONF_VARS']['SYS']['trustedHostsPattern'] =
        preg_quote($hostname, '/') . '(?::[0-9]+)?';
}
