#!/usr/bin/env bash
# Create/refresh the two spike profiles under $HERMES_HOME (outside the repo).
# Secrets are generated here and written ONLY into each profile's own .env.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
export HERMES_HOME="${HERMES_HOME:-/home/user/src/hermes-home}"
VENV="${HERMES_VENV:-/home/user/src/hermes-venv}"
HERMES="$VENV/bin/hermes"
mkdir -p "$HERMES_HOME"
for p in erptek-staff-brain erptek-sales; do
  [ -d "$HERMES_HOME/profiles/$p" ] || "$HERMES" profile create "$p" >/dev/null
  d="$HERMES_HOME/profiles/$p"
  sed -e "s#__VENV__#$VENV#g" -e "s#__REPO__#$REPO#g" "$HERE/profiles/$p/config.yaml" > "$d/config.yaml"
  cp "$HERE/profiles/$p/SOUL.md" "$d/SOUL.md"
  if [ ! -s "$d/.env.generated" ]; then
    {
      echo "ERPTEK_PROFILE_SECRET=secret-${p}-$(head -c12 /dev/urandom | od -An -tx1 | tr -d ' \n')"
      # a variable name that exists in ONE profile only (isolation probe)
      echo "$(echo "${p#erptek-}" | tr 'a-z-' 'A-Z_')_ONLY_TOKEN=only-${p}-$(head -c8 /dev/urandom | od -An -tx1 | tr -d ' \n')"
      echo "API_SERVER_ENABLED=true"; echo "API_SERVER_HOST=127.0.0.1"
      if [ "$p" = erptek-staff-brain ]; then echo "API_SERVER_PORT=8642"; else echo "API_SERVER_PORT=8643"; fi
      echo "API_SERVER_KEY=apikey-$p-$(head -c16 /dev/urandom | od -An -tx1 | tr -d ' \n')"
    } > "$d/.env.generated"
  fi
  cp "$d/.env.generated" "$d/.env"; chmod 600 "$d/.env" "$d/.env.generated"
  echo "profile $p ready at $d"
done
