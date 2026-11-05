#!/usr/bin/env bash
# Run BY HERMES (its `terminal` tool) to call Paperclip back with Hermes' OWN Paperclip agent key.
# With a real model the model would write this curl itself from the wake prompt; the deterministic
# stub model cannot, so the stub's PROBE_CMD rule runs this script instead. The key never appears in
# the prompt, only the path of the key file does.
#   usage: hermes_callback.sh <issueId> <query>      env: PAPERCLIP_URL, PAPERCLIP_KEY_FILE
set -euo pipefail
ISSUE="$1"; QUERY="$2"
URL="${PAPERCLIP_URL:-http://127.0.0.1:3100}"
KEY="$(cat "${PAPERCLIP_KEY_FILE:?}")"
KB_DIR="${KB_DIR:-/home/user/erptek-agents-os/spikes/hermes/mcp_demo}"
ANSWER="$(python3 -I -c '
import sys, importlib.util
spec = importlib.util.spec_from_file_location("kb", sys.argv[1] + "/server.py"); m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m); r = m.search(sys.argv[2])
print(r["answer"] + ("\nSource: " + r["source"] if r["source"] else ""))' "$KB_DIR" "$QUERY")"
# Paperclip rejects agent writes without X-Paperclip-Run-Id (error cross_issue_influence_run_context_required).
# A real model reads "Run ID" from the wake prompt; this script finds its own running heartbeat run instead.
ME="$(curl -sS "$URL/api/agents/me" -H "Authorization: Bearer $KEY")"
AGENT="$(python3 -I -c 'import sys,json; d=json.load(sys.stdin); print(d["id"], d["companyId"])' <<<"$ME")"
RUN_ID="$(curl -sS "$URL/api/companies/${AGENT#* }/heartbeat-runs?agentId=${AGENT% *}&limit=5" -H "Authorization: Bearer $KEY" \
  | python3 -I -c 'import sys,json; print(next(r["id"] for r in json.load(sys.stdin) if r["status"]=="running"))')"
BODY="$(python3 -I -c 'import json,sys; print(json.dumps({"body": "Hermes callback answer:\n\n" + sys.argv[1]}))' "$ANSWER")"
curl -sS -o /dev/null -w "callback comment HTTP %{http_code}\n" -X POST "$URL/api/issues/$ISSUE/comments" \
  -H "Authorization: Bearer $KEY" -H "X-Paperclip-Run-Id: $RUN_ID" -H "Content-Type: application/json" -d "$BODY"
