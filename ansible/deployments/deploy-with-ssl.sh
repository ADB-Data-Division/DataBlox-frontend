#!/usr/bin/env bash
# TLS is managed by the shared Traefik instance; never reprovision it for an app release.
set -euo pipefail
exec bash "$(dirname "$0")/deploy-app.sh" "$@"
