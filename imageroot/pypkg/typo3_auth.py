# SPDX-License-Identifier: GPL-3.0-or-later
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import urlsplit

import agent
import agent.tasks
from agent.ldapproxy import Ldapproxy

SETTINGS = Path("typo3-auth.json")
APP = ["podman", "exec", "--user=www-data", "typo3-app"]


def saved():
    return json.loads(SETTINGS.read_text()) if SETTINGS.exists() else {}


def domains():
    proxy = Ldapproxy()
    return sorted(
        name for name in proxy.get_domains_list()
        if proxy.domains[name].get("schema") in {"ad", "rfc2307"}
    )


def providers():
    records = agent.list_service_providers(agent.redis_connect(use_replica=True), "oidc", "http")
    available = []
    realm_names = domains() if records else []
    for record in records:
        module = record.get("module_id", "")
        host = record.get("host", "")
        prefix = record.get("issuer_url_prefix", "")
        if re.fullmatch(r"idp[0-9]+", module) and record.get("module_uuid") and prefix == f"https://{host}/realms/":
            url = urlsplit(prefix)
            if not url.hostname or url.username or url.password or url.query or url.fragment:
                continue
            available.append({
                "id": record["module_uuid"],
                "label": record.get("ui_name") or module,
                "module": module,
                "prefix": prefix,
                "domains": [name for name in realm_names if not record.get("domain") or record["domain"] == name],
            })
    return available


def validate(request):
    auth = request.get("auth", saved())
    ldap_domain = auth.get("ldap_domain", "")
    users = sorted({user.lower() for user in auth.get("ldap_users", [])})
    oidc_domain = auth.get("oidc_domain", "")
    provider = auth.get("oidc_provider", "")
    endpoint = None
    if ldap_domain and (ldap_domain not in domains() or not users):
        raise ValueError("auth_ldap_invalid")
    if oidc_domain or provider:
        endpoint = next((item for item in providers() if item["id"] == provider), None)
        if not endpoint or oidc_domain not in endpoint["domains"]:
            raise ValueError("auth_idp_invalid")
        if not (request.get("http2https", True) or request.get("lets_encrypt", False)):
            raise ValueError("auth_idp_https")
    return {
        "ldap_domain": ldap_domain,
        "ldap_users": users if ldap_domain else [],
        "oidc_domain": oidc_domain,
        "oidc_provider": provider,
    }, endpoint


def wanted(settings):
    return list(dict.fromkeys(
        name for name in (settings.get("ldap_domain"), settings.get("oidc_domain")) if name
    ))


def oidc_config(endpoint, realm, host):
    issuer = endpoint["prefix"] + realm
    callback = f"https://{host.lower()}/"
    reply = agent.tasks.run(
        f"module/{endpoint['module']}", "register-client",
        data={"domain": realm, "redirect_uris": [callback], "post_logout_redirect_uris": []},
        extra={"isNotificationHidden": True},
    )
    output = reply.get("output") or {}
    if (reply["exit_code"] != 0 or output.get("issuer") != issuer or output.get("realm") != realm
            or output.get("client_id") != os.environ["MODULE_ID"] or not output.get("client_secret")):
        raise ValueError("auth_idp_registration_failed")

    protocol = issuer + "/protocol/openid-connect/"
    return {
        "enableBackendAuthentication": True,
        "enableFrontendAuthentication": False,
        "enableCodeVerifier": True,
        "enablePasswordCredentials": False,
        "oidcDisableCSRFProtection": False,
        "oidcUseRequestPathAuthentication": False,
        "frontendUserMustExistLocally": False,
        "reEnableFrontendUsers": False,
        "undeleteFrontendUsers": False,
        "authenticationServicePriority": 82,
        "authenticationServiceQuality": 80,
        "authenticationUrlRoute": "oidc/authentication",
        "usersStoragePid": "0",
        "usersDefaultGroup": "",
        "oidcRedirectUri": callback,
        "oidcClientKey": output["client_id"],
        "oidcClientSecret": output["client_secret"],
        "oidcClientScopes": "openid profile email",
        "oidcClientScopeSeparator": " ",
        "oidcEndpointAuthorize": protocol + "auth",
        "oidcEndpointToken": protocol + "token",
        "oidcEndpointUserInfo": protocol + "userinfo",
        "oidcEndpointLogout": "",
        "oidcEndpointRevoke": "",
        "oidcRevokeAccessTokenAfterLogin": False,
        "oidcAuthorizeLanguageParameter": "",
        "oauthProviderFactory": "",
    }


def write_app_config(filename, data):
    # Keep provider credentials in the private TYPO3 config volume and off argv.
    writer = (
        '$target = "config/system/" . $argv[1]; '
        '$tmp = tempnam(dirname($target), ".ns8-auth."); '
        'if ($tmp === false) { exit(1); } '
        'try { $data = stream_get_contents(STDIN); '
        'if (file_put_contents($tmp, $data) !== strlen($data) || !rename($tmp, $target)) { exit(1); } '
        '} finally { if (is_file($tmp)) { unlink($tmp); } }'
    )
    result = subprocess.run(
        APP[:2] + ["-i"] + APP[2:] + ["php", "-r", writer, filename],
        input=json.dumps(data), text=True, capture_output=True, timeout=30,
    )
    if result.returncode:
        raise ValueError("auth_write_failed")


def write_settings(settings):
    with tempfile.NamedTemporaryFile(mode="w", dir=".", delete=False) as stream:
        try:
            json.dump(settings, stream)
            stream.close()
            os.replace(stream.name, SETTINGS)
        finally:
            Path(stream.name).unlink(missing_ok=True)


def configure(request):
    old = saved()
    if "auth" not in request and not old:
        return
    settings, endpoint = validate(request)
    if not old and not wanted(settings):
        return
    previous = agent.get_bound_domain_list(agent.redis_connect())
    required = wanted(settings)
    staged = list(dict.fromkeys(previous + required))
    if staged != previous:
        agent.bind_user_domains(staged, check=True)
    config = {"module_id": os.environ["MODULE_ID"]}
    try:
        if settings["ldap_domain"]:
            info = Ldapproxy().get_domain(settings["ldap_domain"])
            if not info or not info.get("bind_dn") or not info.get("bind_password"):
                raise ValueError("auth_ldap_unavailable")
            config["ldap"] = {key: info[key] for key in ("schema", "port", "base_dn", "bind_dn", "bind_password")}
            config["ldap"]["users"] = settings["ldap_users"]
        if endpoint:
            config["oidc"] = oidc_config(endpoint, settings["oidc_domain"], request["host"])
            subprocess.run(
                APP + ["vendor/bin/typo3", "extension:setup", "--no-interaction"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=120,
            )
        write_app_config("ns8-auth.json", config)
        write_settings(settings)
    except Exception:
        if staged != previous:
            agent.bind_user_domains(previous)
        raise
    final = list(dict.fromkeys([name for name in previous if name not in wanted(old)] + required))
    if set(final) != set(staged):
        agent.bind_user_domains(final, check=True)
    subprocess.run(
        APP + ["vendor/bin/typo3", "cache:flush"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=45,
    )
