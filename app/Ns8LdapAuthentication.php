<?php

declare(strict_types=1);

namespace NS8\Typo3;

use TYPO3\CMS\Core\Authentication\AuthenticationService;

final class Ns8LdapAuthentication extends AuthenticationService
{
    public function authUser(array $user): int
    {
        $configuration = $GLOBALS['TYPO3_CONF_VARS']['EXTCONF']['ns8']['ldap'];
        $username = strtolower((string) ($user['username'] ?? ''));
        if (!empty($user['admin']) || !empty($user['tx_oidc'])
            || !in_array($username, $configuration['users'], true)
            || ($this->login['status'] ?? '') !== 'login'
            || ($this->login['uname'] ?? '') === ''
        ) {
            return 100;
        }

        $password = (string) ($this->login['uident_text'] ?? '');
        if ($password === '' || str_contains($password, "\0")) {
            return 0;
        }

        $connection = ldap_connect('ldap://accountprovider:' . (int) $configuration['port']);
        if ($connection === false) {
            return 0;
        }

        try {
            ldap_set_option($connection, LDAP_OPT_PROTOCOL_VERSION, 3);
            ldap_set_option($connection, LDAP_OPT_REFERRALS, 0);
            ldap_set_option($connection, LDAP_OPT_NETWORK_TIMEOUT, 5);
            ldap_set_option($connection, LDAP_OPT_TIMELIMIT, 5);
            if (!@ldap_bind($connection, $configuration['bind_dn'], $configuration['bind_password'])) {
                return 0;
            }

            $escaped = ldap_escape($username, '', LDAP_ESCAPE_FILTER);
            $query = $configuration['schema'] === 'ad'
                ? "(&(objectCategory=person)(objectClass=user)(sAMAccountName=$escaped)(!(userAccountControl:1.2.840.113556.1.4.803:=2)))"
                : "(&(objectClass=posixAccount)(uid=$escaped))";
            $result = @ldap_search($connection, $configuration['base_dn'], $query, ['1.1'], 0, 2, 5);
            if ($result === false || ldap_count_entries($connection, $result) !== 1) {
                return 0;
            }

            $entry = ldap_first_entry($connection, $result);
            $dn = $entry === false ? false : ldap_get_dn($connection, $entry);
            return $dn && @ldap_bind($connection, $dn, $password) ? 200 : 0;
        } finally {
            ldap_unbind($connection);
        }
    }
}
