# TYPO3 CMS for NethServer 8

This module runs TYPO3 14 LTS with Apache, PHP 8.4 and PostgreSQL 17 in a
rootless Podman pod. It requires NS8 Core 3.20.1 or newer.

## Install

On the NS8 cluster leader, install a published module image on the desired
node. Replace `TYPO3_TAG` with the tag of a TYPO3 14 module image and `1`
with the target node ID.

```sh
add-module ghcr.io/geniusdynamics/typo3:TYPO3_TAG 1
```

In Cluster Admin, open the module's Settings. Enter the site's DNS hostname,
the TYPO3 administrator username and email, then enter a password or use
**Generate password**. Copy the generated password before saving. Point the hostname at the selected NS8 node. Enable HTTPS
and request a Let's Encrypt certificate if the hostname is publicly reachable.
After setup, open `https://<hostname>/typo3/` and sign in with the administrator
account you created.

The hostname chosen during setup is the initial TYPO3 site base. If you change
the route later, also update the site base in TYPO3's site configuration.

## Multiple sites

In Cluster Admin, open the TYPO3 module's **Settings** and add each hostname
under **Additional TYPO3 sites**. Point each DNS record at the NS8 node.
The HTTP-to-HTTPS redirect applies to all configured hostnames. You can
request a Let's Encrypt certificate separately for each one.

For each additional hostname, create or update a site under **Site Management
→ Sites** in the TYPO3 backend. Choose its root page and set its base URL to
that hostname, including the scheme and trailing slash. TYPO3 uses these
site bases to select the site that serves each request. Removing a hostname
from Cluster Admin removes its Traefik route and keeps the TYPO3 site and
its content.

Restore and clone recreate the routes with certificate requests disabled.
Enable the requests after the hostnames resolve to the destination node.

## DNS Helper

Install [ns8-dnshelper](https://github.com/danb35/ns8-dnshelper) and configure
the relevant DNS zones. In DNS Helper's **Access** page, grant the TYPO3
instance write access to A and/or AAAA records for the site hostnames.

In TYPO3 **Settings → DNS Helper**, enter the public IPv4 and/or IPv6 address
that reaches the node's Traefik instance. Saving checks each configured
hostname and creates missing records in authorized zones. Existing conflicting
records are reported, and removing a route leaves its DNS records available
for review in DNS Helper. Blank addresses leave DNS publication disabled.
If you newly publish a hostname, allow its DNS records to propagate before
enabling the Let's Encrypt option for that hostname.

## Extensions

In **Settings → TYPO3 extensions**, enter the Composer package name from
[Packagist](https://packagist.org/) and optionally an exact release. The
installer checks that the package is a TYPO3 extension compatible with the
currently installed core. TYPO3 extension settings, content types and plugins
are configured in the TYPO3 backend after installation.

The installed releases persist in the module's extension volume and are
included in its backup. On image updates the module re-resolves those
releases against the new image's Composer dependencies when necessary.
Extensions run as part of the TYPO3 application, so install packages from
publishers you trust.

## Backend sign-in

- **LDAP**. Choose an NS8 user domain and enter the matching TYPO3 backend
  usernames. Create these non-administrator accounts and assign their TYPO3
  permissions in **System → Backend Users** first. Selected accounts use
  their directory password. The initial administrator continues to use
  local TYPO3 credentials. Both OpenLDAP and Active Directory are supported.
- **NS8 identity provider**. Choose the provider and realm in Cluster Admin,
  then use **OIDC** on the primary hostname's TYPO3 backend login page.
  The primary hostname must use HTTPS. The first sign-in creates a regular
  backend account. A TYPO3 administrator can then assign it the appropriate
  backend groups. The module registers the callback with NS8 automatically.

Restore and clone leave external sign-in and DNS publication disabled so an
administrator can select the destination's identity provider, directory,
and public addresses. Configure any additional site by matching its DNS
hostname, Traefik route, and TYPO3 site base.

## Optional Valkey page cache

Install and configure [NS8 Valkey](https://github.com/geniusdynamics/ns8-valkey).
In TYPO3 **Settings → Page cache**, select a discovered Valkey 9 or newer
instance. Both standalone and cluster modes are supported. The default
uses TYPO3's usual cache, and switching providers starts with an empty page
cache. Administrator accounts, sessions, TYPO3 content and uploads remain
in their regular stores.

The module requests an ACL restricted to its own cache keys. Cache entries
expire within seven days, including entries for which TYPO3 requests an
unlimited lifetime. A temporary Valkey outage causes page cache misses.
Cache invalidation reports a connection failure so it can be retried.
A restored or cloned instance uses the default cache until a provider is
selected again. The Valkey server's cache contents are disposable.

## AI and secrets

The image includes LUFOX Digital's [LLM Foundation](https://github.com/lufox-digital/t3x-nr-llm)
and [Secrets Vault](https://github.com/lufox-digital/t3x-nr-vault) extensions.
Configure LLM providers and their API credentials in TYPO3. The LLM extension
uses Secrets Vault for API keys. TYPO3 encrypts its secrets locally by default.

To store new encrypted secrets in NS8 OpenBao, enable [client provisioning](https://github.com/geniusdynamics/ns8-openbao/blob/main/docs/client-provisioning.md)
on the OpenBao instance. Choose the instance in **Settings → Secrets vault**
and save. Approve TYPO3's request in OpenBao, then save again to connect
immediately. The module checks pending approvals and renews or replaces its
scoped OpenBao token in the background. The public endpoint uses HTTPS.
The cluster network API can use HTTP inside the NS8 WireGuard network.

Existing local secrets stay local. OpenBao-backed secrets are stored under
this TYPO3 instance's KV v2 prefix. The TYPO3 database retains their metadata
and the site's encryption key. Back up both systems. After a restore,
reapprove the instance as needed. A clone needs its own approval and
does not copy secrets from the source OpenBao prefix.

## Agent access via MCP

The module bundles [TYPO3 MCP Server](https://github.com/marekskopal/typo3-mcp-server).
To connect a remote agent, enable **Settings → Agent access → Enable remote MCP**
in Cluster Admin. Use `https://<primary-hostname>/mcp` in the MCP client
with Streamable HTTP and OAuth 2.1 with PKCE.

In **System → MCP Server** in TYPO3, register the client and its exact callback
URI. Assign it to a dedicated backend user with access to the site pages and
content the agent should manage. TYPO3 applies that user's permissions to
all tool calls. If a client needs dynamic registration, enable it separately
in Cluster Admin and review the redirect destination in TYPO3's consent screen.

Remote MCP is disabled on a fresh install and after a restore or clone.
The endpoint is available only on the primary HTTPS hostname when enabled.

## Application data

The database is reachable only within the pod. NS8 backups include a PostgreSQL
dump, the database credential, TYPO3 configuration and uploaded files.
Migration from the older module is deferred.

The original [phillopp/ns8-typo3](https://github.com/phillopp/ns8-typo3) informed
the module layout and TYPO3 setup.
