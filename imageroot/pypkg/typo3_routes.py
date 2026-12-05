# SPDX-License-Identifier: GPL-3.0-or-later
import hashlib
import json
import os
import sys

import agent
import agent.tasks

SITE_ROUTES_ENV = "TYPO3_SITE_ROUTES"


def saved_sites(environment=os.environ):
    return json.loads(environment.get(SITE_ROUTES_ENV, "[]"))


def requested_sites(data):
    return [
        {"host": site["host"].lower(), "lets_encrypt": site.get("lets_encrypt", False)}
        for site in data.get("sites", saved_sites())
    ]


def site_route_id(host):
    digest = hashlib.sha256(host.encode()).hexdigest()[:24]
    return f"{os.environ['MODULE_ID']}-site-{digest}"


def traefik_task(action, data):
    response = agent.tasks.run(
        agent_id=agent.resolve_agent_id("traefik@node"),
        action=action,
        data=data,
        extra={"isNotificationHidden": True},
    )
    agent.assert_exp(response["exit_code"] == 0, f"Traefik {action} failed.")
    return response["output"]


def list_routes():
    return traefik_task("list-routes", {"expand_list": True})


def set_route(route_id, host, data, lets_encrypt=None, *, additional=False):
    route = {
        "instance": route_id,
        "url": "http://127.0.0.1:" + os.environ["TCP_PORT"],
        "host": host,
        "http2https": data.get("http2https", True),
    }
    if lets_encrypt is not None:
        route["lets_encrypt"] = lets_encrypt
    if not additional:
        agent.set_route(route)
        return

    # Map an ACME validation error to the additional hostname in Cluster Admin.
    route.update(lets_encrypt_check=True, lets_encrypt_cleanup=True)
    response = agent.set_route(route, error_passthrough=False)
    if response["exit_code"] != 0:
        errors = response["output"]
        if isinstance(errors, list) and any(
            error.get("error") == "newcert_acme_error" for error in errors
        ):
            agent.set_status("validation-failed")
            json.dump([{
                "field": "sites", "parameter": "sites", "value": host,
                "error": "site_certificate_failed",
            }], sys.stdout)
            sys.exit(3)
        agent.assert_exp(False, f"Traefik could not publish the site route for {host}.")
