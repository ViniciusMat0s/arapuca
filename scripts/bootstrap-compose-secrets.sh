#!/usr/bin/env bash
set -euo pipefail
umask 077

compose_linux=false
if [[ $# -gt 0 ]]; then
  if [[ $# -ne 1 || "$1" != '--compose-linux' ]]; then
    printf '%s\n' 'Usage: bootstrap-compose-secrets.sh [--compose-linux]' >&2
    exit 1
  fi
  if [[ "$EUID" -ne 0 ]]; then
    printf '%s\n' '--compose-linux requires root to set the container reader group.' >&2
    exit 1
  fi
  compose_linux=true
fi

secret_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)/secrets"
if [[ -e "$secret_dir" ]]; then
  if [[ -n "$(find "$secret_dir" -mindepth 1 -maxdepth 1 -print -quit)" ]]; then
    printf '%s\n' 'Local secrets directory is not empty; refusing to overwrite existing material.' >&2
    exit 1
  fi
else
  mkdir -m 700 -- "$secret_dir"
fi
chmod 700 -- "$secret_dir"

openssl rand -base64 32 > "$secret_dir/db_password.txt"
openssl rand -base64 32 > "$secret_dir/auth_encryption_key.txt"
chmod 600 -- "$secret_dir/db_password.txt" "$secret_dir/auth_encryption_key.txt"
if [[ "$compose_linux" == true ]]; then
  # Compose file-backed secrets are bind mounts on Linux; their source file
  # permissions apply. Backend GID 10001 and PostgreSQL's supplementary group
  # may read only the secrets mounted into their respective containers.
  chgrp 10001 -- "$secret_dir/db_password.txt" "$secret_dir/auth_encryption_key.txt"
  chmod 440 -- "$secret_dir/db_password.txt" "$secret_dir/auth_encryption_key.txt"
fi
if [[ "$compose_linux" == true ]]; then
  printf '%s\n' 'Created Compose secrets restricted to root and container reader group 10001.'
else
  printf '%s\n' 'Created local Compose secrets with owner-only permissions.'
fi
