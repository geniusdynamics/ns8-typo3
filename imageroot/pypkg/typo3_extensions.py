# SPDX-License-Identifier: GPL-3.0-or-later
import subprocess


def installed_extensions():
    result = subprocess.run(
        ["podman", "exec", "--user=www-data", "typo3-app", "cat",
         "/var/lib/typo3-packages/current/.extensions"],
        capture_output=True, text=True, timeout=10,
    )
    return result.stdout.splitlines() if result.returncode == 0 else []
