#!/usr/bin/env bash
# Re-generates evidence/*.txt against the running stub (:8700) and Hermes API (:8642).
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; OUT="$HERE/evidence"; mkdir -p "$OUT"
export HERMES_HOME="${HERMES_HOME:-/home/user/src/hermes-home}"
HERMES="${HERMES_VENV:-/home/user/src/hermes-venv}/bin/hermes"
KEY=$(grep '^API_SERVER_KEY=' "$HERMES_HOME/profiles/erptek-staff-brain/.env" | cut -d= -f2)
API=http://127.0.0.1:8642
pp() { python3 -c 'import sys,json;print(json.dumps(json.load(sys.stdin),ensure_ascii=False,indent=2))'; }

{ echo "## health (no auth required)"; curl -s $API/health; echo
  echo "## unauthenticated chat/completions"; curl -s -i -m10 $API/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"erptek-staff-brain","messages":[{"role":"user","content":"hi"}]}' | sed -n '1p;/^{/p'
  echo "## wrong key"; curl -s -o /dev/null -w 'HTTP %{http_code}\n' $API/v1/chat/completions -H 'Authorization: Bearer wrong' -H 'Content-Type: application/json' -d '{"model":"x","messages":[]}'
  echo "## authenticated chat/completions (stub model -> mcp__kb__kb_search -> cited answer)"
  curl -s -m60 $API/v1/chat/completions -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
    -d '{"model":"erptek-staff-brain","messages":[{"role":"user","content":"Đại lý có được trả lại hàng chưa mở không?"}]}' | pp
} > "$OUT/api-server-auth.txt" 2>&1

{ echo "## /v1/runs + SSE (what Paperclip hermes_gateway uses)"
  R=$(curl -s -m30 $API/v1/runs -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' -d '{"input":"Chiết khấu theo sản lượng của đại lý là bao nhiêu?"}'); echo "$R"
  ID=$(echo "$R" | python3 -c 'import sys,json;print(json.load(sys.stdin)["run_id"])')
  timeout 15 curl -s -N $API/v1/runs/$ID/events -H "Authorization: Bearer $KEY" | grep '^data:' | cut -c1-900
} > "$OUT/api-runs-sse.txt" 2>&1

{ echo "## stub model request log (last tool-call round trip: request 1 = tool_calls, request 2 = final text)"
  tail -n 6 "$HERE/stub_model/requests.jsonl" | python3 -c '
import sys,json
for l in sys.stdin:
    d=json.loads(l)
    if not d["tools"]: continue
    last=d["messages"][-1]
    print("tools offered:", len(d["tools"]), "| has kb_search:", any("kb_search" in t for t in d["tools"]))
    print("  last msg role:", last["role"], "|", str(last.get("content"))[:120].replace("\n"," "))
    print("  stub reply  :", json.dumps(d["reply"],ensure_ascii=False)[:260])
'; } > "$OUT/mcp-transcript-stublog.txt" 2>&1

{ for q in "PROBE_ENV SALES_ONLY_TOKEN" "PROBE_ENV STAFF_BRAIN_ONLY_TOKEN"; do
    echo "### erptek-sales: $q"; (cd /tmp && env -i PATH="$PATH" HOME="$HOME" HERMES_HOME="$HERMES_HOME" "$HERMES" -p erptek-sales chat -Q --oneshot -q "$q" 2>&1 | head -3 | sed -E "s/(only-erptek-[a-z-]+-)[0-9a-f]+/\1****/"); done
  echo "### erptek-staff-brain env file (for comparison; secrets masked)"; sed -E 's/(=.{10}).*/\1.../' "$HERMES_HOME/profiles/erptek-staff-brain/.env"
  echo "### erptek-sales env file (masked)"; sed -E 's/(=.{10}).*/\1.../' "$HERMES_HOME/profiles/erptek-sales/.env"
} > "$OUT/isolation.txt" 2>&1

{ echo "## cron job"; (cd /tmp && "$HERMES" -p erptek-staff-brain cron list 2>&1 | tail -9)
  echo "## runs (output files)"; for f in $(ls "$HERMES_HOME"/profiles/erptek-staff-brain/cron/output/*/*.md | tail -2); do echo "--- $f"; sed -n '/^## Response/,$p' "$f" | cut -c1-400; done
} > "$OUT/cron.txt" 2>&1
{ echo "## OPTIONAL: erptek-sales (API :8643) -> read-only odoo-mcp search_records (product.product, limit 3)"
  SK=$(grep '^API_SERVER_KEY=' "$HERMES_HOME/profiles/erptek-sales/.env" | cut -d= -f2)
  curl -s -m60 http://127.0.0.1:8643/v1/chat/completions -H "Authorization: Bearer $SK" -H 'Content-Type: application/json' -d '{"model":"x","messages":[{"role":"user","content":"ODOO_PRODUCTS"}]}' | pp
} > "$OUT/odoo-mcp-via-sales.txt" 2>&1
echo "evidence written to $OUT"
