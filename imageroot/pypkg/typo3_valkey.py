# SPDX-License-Identifier: GPL-3.0-or-later
from ipaddress import ip_address
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys

import agent
import agent.tasks

from typo3_auth import APP, write_app_config

ENV_KEY = "TYPO3_VALKEY_MODULE"
CONFIG = "ns8-valkey.json"


def discover():
    with agent.redis_connect(use_replica=True) as redis:
        records = agent.list_service_providers(redis, "valkey", "tcp")
    result = {}
    for record in records:
        module = record.get("module_id", "")
        version = re.match(r"^[vV]?(\d+)\.", record.get("version", ""))
        if re.fullmatch(r"valkey\d+", module) and version and int(version[1]) >= 9 and record.get("tls") == "false":
            result[module] = record
    return result


def choices():
    return [
        {"id": module, "label": record.get("ui_name") or module, "mode": record["ha_mode"]}
        for module, record in sorted(discover().items())
    ]


def read():
    result = subprocess.run(APP + ["cat", f"config/system/{CONFIG}"],
                            capture_output=True, text=True, timeout=10)
    return json.loads(result.stdout) if result.returncode == 0 else {}


def seed(host, port):
    if not 0 < int(port) < 65536:
        raise ValueError("valkey_invalid")
    return {"host": str(ip_address(host.strip("[]"))), "port": int(port)}


def grant(module, prefix):
    result = agent.tasks.run(
        f"module/{module}", "grant-client", data={"key_prefix": prefix},
        extra={"isNotificationHidden": True},
    )
    output = result["output"] or {}
    if (result["exit_code"] != 0 or output.get("client_id") != os.environ["MODULE_ID"]
            or output.get("key_prefix") != prefix or not output.get("username") or not output.get("password")):
        raise ValueError("valkey_grant_failed")
    return output


def revoke(module):
    try:
        result = agent.tasks.run(
            f"module/{module}", "revoke-client", data={},
            extra={"isNotificationHidden": True},
        )
        if result["exit_code"] == 0:
            return
    except Exception:
        pass
    print(agent.SD_WARNING + f"Could not revoke the TYPO3 cache client on {module}.", file=sys.stderr)


def configure(module, known=None):
    if known is None:
        known = discover() if module else {}
    old = read()
    previous = old.get("provider", "")
    cluster_id = old.get("cluster_id", "")
    current_module = os.environ["MODULE_ID"]
    if old.get("module_id") != current_module:
        previous = ""
        cluster_id = ""
    if not module:
        write_app_config(CONFIG, {})
        agent.set_env(ENV_KEY, "")
        if previous:
            revoke(previous)
        return

    entry = known.get(module)
    if not entry:
        raise ValueError("valkey_invalid")
    new_cluster = entry.get("cluster_id", "")
    same_backend = new_cluster == cluster_id and (module == previous or bool(new_cluster))
    prefix = f"{current_module}:typo3:"
    if same_backend:
        auth = old
        nodes = [seed(*value.rsplit(":", 1)) for value in entry["nodes"].split(",") if value]
    else:
        auth = grant(module, prefix)
        nodes = [seed(node["host"], node["port"]) for node in auth["nodes"]]
    if not nodes:
        raise ValueError("valkey_invalid")
    write_app_config(CONFIG, {
        "module_id": current_module,
        "provider": module,
        "cluster_id": new_cluster,
        "cluster": entry["ha_mode"] == "cluster",
        "username": auth["username"],
        "password": auth["password"],
        "key_prefix": prefix,
        "namespace": old.get("namespace") if same_backend and old.get("namespace") else secrets.token_hex(12),
        "nodes": nodes,
    })
    agent.set_env(ENV_KEY, module)
    if previous and not same_backend:
        revoke(previous)


def refresh(*, removed=False):
    selected = os.environ.get(ENV_KEY)
    if not selected:
        return
    providers = discover()
    if selected in providers:
        configure(selected, providers)
        return

    cluster_id = read().get("cluster_id")
    available = next((key for key, value in providers.items()
                      if cluster_id and value.get("cluster_id") == cluster_id), None)
    if available:
        configure(available, providers)
    elif removed:
        # The TYPO3 database is still available if the cache provider is removed.
        write_app_config(CONFIG, {})
        agent.set_env(ENV_KEY, "")


def handle_event(event, *, removal=False):
    selected = os.environ.get(ENV_KEY)
    if not selected:
        return
    module = event.get("module_id", event.get("module"))
    cluster_id = event.get("cluster_id")
    if module == selected or (cluster_id and cluster_id == read().get("cluster_id")):
        refresh(removed=removal and module == selected)
