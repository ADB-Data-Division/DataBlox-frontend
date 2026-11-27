#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
if [ "$#" -lt 1 ]; then
    echo "Usage: $0 <sha-full-commit-or-semver-tag> [ansible-playbook options]" >&2
    exit 1
fi
VERSION=$1
shift

ansible-playbook -i inventory.ini app-deployment-playbook.yml \
    -e "deploy_version=$VERSION" "$@"
