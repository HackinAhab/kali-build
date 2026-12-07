#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

if ! command -v ansible >/dev/null 2>&1; then
    sudo apt update
    sudo apt install -y ansible
fi

ansible-galaxy role install -r requirements.yml
ansible-galaxy collection install -r requirements.yml
ansible-playbook main.yml --ask-become-pass "$@"