# TYPO3 CMS for NethServer 8

This module runs TYPO3 13 LTS with Apache, PHP 8.4 and PostgreSQL 17 in a
rootless Podman pod. It requires NS8 Core 3.20.1 or newer.

## Install

On the NS8 cluster leader, install a published module image on the desired
node. For the initial development branch on node 1:

```sh
add-module ghcr.io/geniusdynamics/typo3:initial-typo3 1
```

In Cluster Admin, open the module's Settings. Enter the site's DNS hostname,
the TYPO3 administrator username, a password of at least 12 characters, and
an email address. Point the hostname at the selected NS8 node. Enable HTTPS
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

## Application data

The database is reachable only within the pod. NS8 backups include a PostgreSQL
dump, the database credential, TYPO3 configuration and uploaded files.
The application and its extensions are built into the image. Composer package
management, migration from the older module, and upgrade testing are beyond
this first implementation.

The original [phillopp/ns8-typo3](https://github.com/phillopp/ns8-typo3) informed
the module layout and TYPO3 setup.
