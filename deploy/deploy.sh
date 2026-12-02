#!/usr/bin/env bash
# Publish docs/bank/site behind a password as a Cloudflare Worker.
# Usage: SITE_PASSWORD='...' CF_ACCOUNT_ID=... deploy/deploy.sh   (needs CLOUDFLARE_API_TOKEN, or an authenticated proxy)
set -euo pipefail
cd "$(dirname "$0")"
: "${SITE_PASSWORD:?set SITE_PASSWORD}" "${CF_ACCOUNT_ID:?set CF_ACCOUNT_ID}"
NAME="${WORKER_NAME:-chef-jaouad-banque}"
python3 build_worker.py
META=$(mktemp); trap 'rm -f "$META"' EXIT
python3 -c 'import json,os,sys; json.dump({"main_module":"worker.js","compatibility_date":"2026-11-01","bindings":[{"type":"secret_text","name":"PASSWORD","text":os.environ["SITE_PASSWORD"]}]}, open(sys.argv[1],"w"))' "$META"
AUTH=(); [ -n "${CLOUDFLARE_API_TOKEN:-}" ] && AUTH=(-H "Authorization: Bearer $CLOUDFLARE_API_TOKEN")
API="https://api.cloudflare.com/client/v4/accounts/$CF_ACCOUNT_ID/workers/scripts/$NAME"
curl -fsS -X PUT "$API" "${AUTH[@]}" -F "metadata=<$META;type=application/json" -F "worker.js=@dist/worker.js;type=application/javascript+module" >/dev/null
curl -fsS -X POST "$API/subdomain" "${AUTH[@]}" -H 'content-type: application/json' -d '{"enabled":true,"previews_enabled":false}' >/dev/null
echo "deployed worker $NAME (password is stored as a Cloudflare secret, not in the repo)"
