Personal Kali Adaptation of [Ippsec's](https://github.com/IppSec/parrot-build/tree/master) Parrot OS Ansible Build

# Instructions

On Kali, clone this repository and enter its directory, then run:

```bash
bash setup.sh
```

The script uses `sudo apt` to install Ansible if it is missing, installs the
roles and collections in `requirements.yml`, and runs the playbook with
`--ask-become-pass`. You need network access and sudo privileges. Additional
playbook arguments can be passed through, for example:

```bash
bash setup.sh --syntax-check
```

Dependency version pinning is deferred; the current requirements use available
versions, so installations may change over time.

## Offline regression tests

On Kali, install `python3-requests` and `python3-yaml`, then run:

```bash
python3 -m unittest discover -s tests -v
bash -n setup.sh
```

The suite exercises bootstrap failure handling with fake executables, archive
extraction with local fixtures, and static safety contracts for the Ansible
tasks. It does not provision the machine or start containers. A clean Kali VM
run and a second-run idempotence check are still required before deployment.

This first audit-fix batch addresses bootstrap dependencies, release download
failures, staged CyberChef updates, container data preservation, and VS Code
extension scoping. Krew/kubectl rerun behavior, desktop-session configuration,
Burp certificate acquisition, upgrade policy, and security opt-in settings
remain follow-up work.

Existing BloodHound Compose configuration and credentials are preserved by
default. To deliberately replace its Compose file with the bundled version,
review the mount, image, and port differences first, then pass
`-e bloodhound_update_compose=true`. Replacement retains an Ansible backup of
the previous file; it does not rotate existing database credentials.