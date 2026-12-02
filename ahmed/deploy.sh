#!/usr/bin/env bash
# Publish the Radar Ahmed Worker (site + 50 topics). The password is a Worker secret, never stored in the repo.
# Usage: SITE_PASSWORD='...' ahmed/deploy.sh     (credential: proxy-injected, or export CLOUDFLARE_API_TOKEN)
set -euo pipefail
cd "$(dirname "$0")"
: "${SITE_PASSWORD:?set SITE_PASSWORD}"
ACC=b1b56dcea807e48c9d3bc918bf1266ec; NS=269d78f1e26048a2b78dfe0692d78fda; NAME="${WORKER_NAME:-ahmed-radar}"
python3 merge_topics.py && python3 build_worker.py
META=$(mktemp); trap 'rm -f "$META"' EXIT
python3 -c 'import json,os,sys; json.dump({"main_module":"worker.js","compatibility_date":"2026-11-01","bindings":[{"type":"secret_text","name":"PASSWORD","text":os.environ["SITE_PASSWORD"]},{"type":"kv_namespace","name":"NEWS","namespace_id":sys.argv[2]}]}, open(sys.argv[1],"w"))' "$META" "$NS"
AUTH=(); [ -n "${CLOUDFLARE_API_TOKEN:-}" ] && AUTH=(-H "Authorization: Bearer $CLOUDFLARE_API_TOKEN")
API="https://api.cloudflare.com/client/v4/accounts/$ACC/workers/scripts/$NAME"
curl -fsS -X PUT "$API" "${AUTH[@]}" -F "metadata=<$META;type=application/json" -F "worker.js=@dist/worker.js;type=application/javascript+module" >/dev/null
curl -fsS -X POST "$API/subdomain" "${AUTH[@]}" -H 'content-type: application/json' -d '{"enabled":true,"previews_enabled":false}' >/dev/null
echo "deployed worker $NAME"
