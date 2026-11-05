#!/usr/bin/env bash
# Run the local Odoo 19 spike instance (EAO-4). Usage: run.sh [init|start|stop|status|agent-user]
set -euo pipefail
SRC=${ODOO_SRC:-/home/user/src/odoo}
VENV=${ODOO_VENV:-/home/user/src/odoo-venv}
DB=${ODOO_DB:-eao_spike}
PORT=${ODOO_PORT:-8069}
LOG=${ODOO_LOG:-/home/user/src/odoo-$DB.log}
PIDFILE=/home/user/src/odoo-$DB.pid
COMMON=(--addons-path="$SRC/addons" --db_host=localhost --db_port=5432 --db_user=odoo --db_password=odoo
        --db-filter="^$DB\$" --http-port="$PORT" --data-dir=/home/user/src/odoo-data)
case "${1:-start}" in
  init)  # create DB with demo data + modules (one-off, ~3-5 min)
    "$VENV/bin/python" "$SRC/odoo-bin" "${COMMON[@]}" -d "$DB" -i base,contacts,sale_management,stock,crm \
      --with-demo --stop-after-init --log-level=warn ;;
  start)
    if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then echo "already running"; exit 0; fi
    nohup "$VENV/bin/python" "$SRC/odoo-bin" "${COMMON[@]}" -d "$DB" >"$LOG" 2>&1 &
    echo $! >"$PIDFILE"; echo "started pid $(cat "$PIDFILE"), log $LOG" ;;
  stop)  kill "$(cat "$PIDFILE")" && rm -f "$PIDFILE" ;;
  agent-user)  # create non-admin agent user + API key -> odoo-mcp/.env
    HERE=$(cd "$(dirname "$0")" && pwd); ENVF="$HERE/../../odoo-mcp/.env"; umask 077
    out=$("$VENV/bin/python" "$SRC/odoo-bin" shell "${COMMON[@]}" -d "$DB" --http-port=8099 --log-level=error <"$HERE/create_agent_user.py" | grep '^AGENT_API_KEY=')
    printf 'ODOO_URL=http://localhost:%s\nODOO_DB=%s\nODOO_LOGIN=agent.sales@erptek.local\n%s\n' "$PORT" "$DB" "$out" >"$ENVF"
    chmod 600 "$ENVF"; echo "wrote $ENVF" ;;
  status) curl -s -X POST -H "Content-Type: application/json" -d "{}" "http://localhost:$PORT/web/webclient/version_info" || echo down ;;
esac
