# SPDX-License-Identifier: GPL-3.0-or-later
import fcntl
from ipaddress import ip_address
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

import agent
import agent.tasks

from typo3_auth import APP, write_app_config

CONFIG = "ns8-openbao.json"
STATE = Path("typo3-openbao.json")
WRAP_PATH = "auth/token/create/ns8-client"
TIMER = ["systemctl", "--user"]
MODULE = re.compile(r"openbao[0-9]+")
RENEW_AHEAD = 6 * 3600


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def choices():
    with agent.redis_connect(use_replica=True) as redis:
        modules = redis.hkeys("cluster/module_node")
        return [
            {"id": module, "label": redis.get(f"module/{module}/ui_name") or module}
            for module in sorted(modules) if MODULE.fullmatch(module)
        ]


def saved():
    data = json.loads(STATE.read_text()) if STATE.exists() else {}
    return data if data.get("owner") == os.environ["MODULE_ID"] else {}


def store(module, status, connected=False):
    with agent.safe_open(STATE) as stream:
        json.dump({"module": module, "status": status, "connected": connected, "owner": os.environ["MODULE_ID"]}, stream)


def task(module, action):
    response = agent.tasks.run(
        f"module/{module}", action, data={}, extra={"isNotificationHidden": True}
    )
    if response["exit_code"] != 0:
        raise ValueError("openbao_unavailable")
    result = response["output"] or {}
    if result.get("module_id") != os.environ["MODULE_ID"] or result.get("openbao_module_id") != module:
        raise ValueError("openbao_unavailable")
    return result


def endpoint(record):
    address = record.get("address", "").rstrip("/")
    mode = record.get("address_type")
    url = urlsplit(address)
    if (not url.hostname or url.username or url.password or url.path or url.query or url.fragment
            or any(c.isspace() or c == "\\" for c in address)):
        raise ValueError("openbao_address")
    if url.scheme != "https":
        if url.scheme != "http" or mode != "vpn":
            raise ValueError("openbao_address")
        if not ip_address(url.hostname).is_private:
            raise ValueError("openbao_address")
    return address


def api(address, path, *, token=None, data=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Vault-Token"] = token
    request = Request(
        f"{address}/v1/{path}", data=json.dumps(data or {}).encode(),
        headers=headers, method="POST",
    )
    with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=15) as response:
        return json.load(response)


def read_token():
    result = subprocess.run(
        APP + ["cat", f"config/system/{CONFIG}"], capture_output=True, text=True, timeout=15
    )
    settings = json.loads(result.stdout) if result.returncode == 0 else {}
    return settings if settings.get("module_id") == os.environ["MODULE_ID"] else {}


def provision(module):
    result = task(module, "provision-client")
    address = endpoint(result)
    if (result.get("kv_version") != 2 or result.get("wrap_creation_path") != WRAP_PATH
            or result.get("kv_prefix") != f"modules/{os.environ['MODULE_ID']}"
            or not re.fullmatch(r"[a-zA-Z0-9_-]+", result.get("kv_mount", ""))):
        raise ValueError("openbao_unavailable")
    wrapped = result.get("wrapped_token")
    if not wrapped:
        raise ValueError("openbao_unavailable")
    lookup = api(address, "sys/wrapping/lookup", data={"token": wrapped})
    if lookup.get("data", {}).get("creation_path") != WRAP_PATH:
        raise ValueError("openbao_unavailable")
    details = api(address, "sys/wrapping/unwrap", token=wrapped).get("auth", {})
    token = details.get("client_token")
    ttl = int(details.get("lease_duration") or 0)
    if not token or ttl <= 0:
        raise ValueError("openbao_unavailable")
    return {
        "module_id": os.environ["MODULE_ID"], "provider": module, "address": address,
        "address_type": result["address_type"], "path": f"{result['kv_mount']}/data/{result['kv_prefix']}",
        "token": token, "expires": int(time.time()) + ttl,
    }


def refresh(module, *, request=False):
    current = read_token()
    status = task(module, "get-client-status")
    if not status.get("client_provisioning") or not status.get("ready"):
        store(module, "unavailable")
        return
    if status["status"] in ("none", "stale") and request:
        status = task(module, "request-client-access")
    if status["status"] != "approved":
        store(module, status["status"])
        return

    now = int(time.time())
    address = endpoint(status)
    if current.get("provider") == module and current.get("address") == address and current.get("token"):
        remaining = current["expires"] - now
        if remaining > RENEW_AHEAD:
            store(module, "approved", connected=True)
            return
        if remaining > 0:
            try:
                result = api(address, "auth/token/renew-self", token=current["token"])
                ttl = int(result.get("auth", {}).get("lease_duration") or 0)
                if ttl > RENEW_AHEAD:
                    current["expires"] = now + ttl
                    write_app_config(CONFIG, current)
                    store(module, "approved", connected=True)
                    return
            except HTTPError as error:
                if error.code not in (400, 403):
                    raise
    write_app_config(CONFIG, provision(module))
    store(module, "approved", connected=True)


def has_external_secrets():
    query = ["podman", "exec", "postgresql-app", "psql", "-XAtq", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "typo3"]
    table = subprocess.run(query + ["-c", "SELECT to_regclass('tx_nrvault_secret')"],
                           check=True, timeout=15, capture_output=True, text=True)
    if not table.stdout.strip():
        return False
    sql = "SELECT EXISTS (SELECT 1 FROM tx_nrvault_secret WHERE adapter = 'hashicorp')"
    result = subprocess.run(query + ["-c", sql], check=True, timeout=15, capture_output=True, text=True)
    return result.stdout.strip() == "t"


def configure(module):
    previous = saved().get("module", "")
    if previous != module and previous and has_external_secrets():
        raise ValueError("openbao_existing_secrets")
    with open("openbao-token.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not module:
            if previous:
                write_app_config(CONFIG, {})
                STATE.unlink(missing_ok=True)
                subprocess.run(TIMER + ["disable", "--now", "typo3-openbao.timer"], check=True, stdout=subprocess.DEVNULL)
            return
        if module != previous:
            write_app_config(CONFIG, {})
            store(module, "pending")
        try:
            refresh(module, request=True)
        except (OSError, ValueError, subprocess.SubprocessError):
            store(module, "unavailable")
        subprocess.run(TIMER + ["enable", "--now", "typo3-openbao.timer"], check=True, stdout=subprocess.DEVNULL)


def scheduled_refresh():
    with open("openbao-token.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        module = saved().get("module")
        if not module:
            return
        ready = subprocess.run(APP + ["test", "-w", "config/system"], timeout=15, capture_output=True)
        if ready.returncode != 0:
            return
        try:
            refresh(module)
        except (OSError, ValueError, subprocess.SubprocessError):
            store(module, "unavailable")
