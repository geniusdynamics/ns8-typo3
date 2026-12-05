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

The database is reachable only within the pod. NS8 backups include a PostgreSQL
dump, the database credential, TYPO3 configuration and uploaded files.
The application and its extensions are built into the image. Composer package
management, migration from the older module, and upgrade testing are beyond
this first implementation.

The original [phillopp/ns8-typo3](https://github.com/phillopp/ns8-typo3) informed
the module layout and TYPO3 setup.
