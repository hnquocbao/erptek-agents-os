#!/usr/bin/env bash
# Start/stop the pinned Paperclip for the EAO-2 spike.
#   ./run.sh start   [main|auth]   main = local_trusted on :3100 (DB paperclip); auth = authenticated/private on :3101 (DB paperclip_auth)
#   ./run.sh stop    [main|auth]
#   ./run.sh status
# Runs with a scrubbed environment (env -i) so nothing from the caller's shell (API keys, proxies,
# ANTHROPIC_*) reaches Paperclip or the agent processes it spawns. First start creates the config
# via `paperclipai onboard --yes`, then pins DATABASE_URL (external Postgres), turns telemetry off.
set -euo pipefail
cd "$(dirname "$0")"
HERE="$PWD"
BIN="$HERE/node_modules/.bin"
INST="${2:-main}"
PGBASE="${PG_BASE:-postgres://postgres:postgres@localhost:5432}"
case "$INST" in
  main) HOME_DIR="$HERE/data";      PORT_=3100; DB=paperclip;      MODE=local_trusted ;;
  auth) HOME_DIR="$HERE/data-auth"; PORT_=3101; DB=paperclip_auth; MODE=authenticated ;;
  *) echo "instance must be main|auth"; exit 2 ;;
esac
mkdir -p "$HERE/var" "$HOME_DIR"
LOG="$HERE/var/$INST-server.log"
CFG="$HOME_DIR/instances/default/config.json"
clean_env() { env -i PATH="$BIN:/usr/local/bin:/usr/bin:/bin" HOME="$HOME" LANG=C.UTF-8 \
  PAPERCLIP_HOME="$HOME_DIR" DATABASE_URL="$PGBASE/$DB" PORT="$PORT_" \
  BETTER_AUTH_SECRET="${BETTER_AUTH_SECRET:-spike-only-auth-secret-change-me-0123456789}" \
  PAPERCLIP_TELEMETRY_DISABLED=1 DO_NOT_TRACK=1 "$@"; }
patch_config() { # pin mode/port, disable telemetry + update checks
  node -e '
    const fs=require("fs"),[p,mode,port]=process.argv.slice(1);
    const c=JSON.parse(fs.readFileSync(p,"utf8"));
    c.telemetry={enabled:false}; c.updates={checkEnabled:false};
    c.server.deploymentMode=mode; c.server.exposure="private"; c.server.port=+port;
    fs.writeFileSync(p,JSON.stringify(c,null,2));' "$CFG" "$MODE" "$PORT_"; }
pids() { pgrep -f "paperclipai (run|onboard).* -d $HOME_DIR" || true; }
case "${1:-status}" in
  start)
    if curl -fs "http://127.0.0.1:$PORT_/api/health" >/dev/null 2>&1; then echo "$INST already up on :$PORT_"; exit 0; fi
    if [ ! -f "$CFG" ]; then
      echo "first start: onboarding $INST (database $DB)"
      PGPASSWORD="${PGPASSWORD:-postgres}" psql "$PGBASE/postgres" -tc "select 1 from pg_database where datname='$DB'" | grep -q 1 \
        || psql "$PGBASE/postgres" -c "create database $DB"
      clean_env setsid nohup "$BIN/paperclipai" onboard --yes -d "$HOME_DIR" >"$LOG" 2>&1 &
      for i in $(seq 1 90); do [ -f "$CFG" ] && break; sleep 1; done
      sleep 5; pkill -f "paperclipai onboard.* -d $HOME_DIR" || true; sleep 2
    fi
    patch_config
    clean_env setsid nohup "$BIN/paperclipai" run -d "$HOME_DIR" >>"$LOG" 2>&1 &
    for i in $(seq 1 90); do curl -fs "http://127.0.0.1:$PORT_/api/health" >/dev/null 2>&1 && break; sleep 1; done
    curl -fs "http://127.0.0.1:$PORT_/api/health" | head -c 160; echo; echo "log: $LOG" ;;
  stop) pkill -f "paperclipai (run|onboard).* -d $HOME_DIR" && echo "stopped $INST" || echo "$INST not running" ;;
  status) for p in 3100 3101; do printf ":%s " $p; curl -fs "http://127.0.0.1:$p/api/health" | head -c 140 || printf "down"; echo; done ;;
esac
