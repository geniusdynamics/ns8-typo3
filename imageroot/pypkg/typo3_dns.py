# SPDX-License-Identifier: GPL-3.0-or-later
"""Create address records for the configured TYPO3 hostnames through DNS Helper."""
from ipaddress import ip_address, IPv4Address, IPv6Address
import json
import os
from pathlib import Path

import agent
import agent.tasks

STATE = Path("typo3-dns-status.json")
SETTINGS = "TYPO3_DNS_ADDRESSES"


def addresses(data, environment=os.environ):
    if "dns_addresses" not in data:
        return json.loads(environment.get(SETTINGS, "{}"))
    entered = data["dns_addresses"]
    return {
        kind: str(converter(entered[key]))
        for key, kind, converter in (("ipv4", "A", IPv4Address), ("ipv6", "AAAA", IPv6Address))
        if entered.get(key)
    }


def run(helper, action, data):
    response = agent.tasks.run(
        f"module/{helper}", action, data=data, extra={"isNotificationHidden": True}
    )
    if response["exit_code"] != 0:
        raise RuntimeError("dns_error")
    return response["output"] or {}


def publish_host(helper, host, values):
    zone_info = run(helper, "has-zone", {
        "name": host,
        "records": [{"name": host, "type": kind} for kind in values],
    })
    if not zone_info.get("managed"):
        return "dns_unmanaged"
    if not zone_info.get("allowed") or zone_info.get("access") not in (None, "write"):
        return "dns_denied"
    zone = zone_info["zone"].lower().rstrip(".")
    if host != zone and not host.endswith("." + zone):
        return "dns_error"
    name = "@" if host == zone else host[: -len(zone) - 1]
    records = run(helper, "get-records", {"zone": zone, "name": name}).get("records", [])
    additions = []
    for kind, value in values.items():
        existing = {str(ip_address(record["data"])) for record in records if record.get("type") == kind}
        if (existing and existing != {value}) or any(record.get("type") == "CNAME" for record in records):
            return "dns_conflict"
        if not existing:
            additions.append({"name": name, "type": kind, "data": value})
    if not additions:
        return "dns_in_sync"
    run(helper, "apply-changes", {"zone": zone, "add": additions, "label": f"{os.environ['MODULE_ID']} {host}"})
    return "dns_published"


def publish(hosts, values):
    if not values:
        STATE.unlink(missing_ok=True)
        return
    status = {}
    with agent.redis_connect(use_replica=True) as redis:
        helper = redis.get("cluster/default_instance/dnshelper")
    for host in hosts:
        try:
            status[host] = publish_host(helper, host, values) if helper else "dns_missing"
        except Exception:
            status[host] = "dns_error"
    with agent.safe_open(STATE) as stream:
        json.dump(status, stream)
