# Radar Ahmed

Private, password-protected site on Cloudflare Workers: **50 topic cards** (finance, green energy, green finance, Moroccan economy, markets, world & tech; French + Darija, sourced and dated)
and **10 new news/research items every day** (French + Darija, with sources).

- Site + Worker: `site/index.html`, `worker.template.js`; deploy with `SITE_PASSWORD='…' ahmed/deploy.sh` (password = Worker secret, never in the repo).
- Topics: `data/parts/topics_*.json` -> `merge_topics.py` -> `data/topics.json` (embedded in the Worker). Rules and schemas: `EDITORIAL.md`. Validate: `python3 ahmed/validate.py topics ahmed/data/parts/topics_*.json`.
- Daily news: a scheduled Claude Code session follows `DAILY.md` (researches the live web, writes `data/news/<date>.json`, `publish_news.py` validates and writes it to Cloudflare KV; no redeploy, no password, no text-API credit).
- Cloudflare account/KV ids are in `publish_news.py` and `deploy.sh` (not secrets).
- Topic cards carry an "à revérifier avant publication" note: numbers move, re-check before posting.
