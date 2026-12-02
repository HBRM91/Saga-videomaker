# Daily routine: 10 news + research items for Radar Ahmed (run by a scheduled Claude Code session)

Goal: every morning (Morocco time) publish exactly 10 new items to the site, fully based on real news and research, in French and Darija.
No external text API is used: Claude (this session, on the user's subscription) researches and writes; scripts only validate and publish.

1. `date +%F` = today. Read `ahmed/EDITORIAL.md` (rules, schema, required mix, Darija style).
2. Read the last 3 files in `ahmed/data/news/` if present (and, if missing, the previous days from KV: `curl -s https://api.cloudflare.com/client/v4/accounts/b1b56dcea807e48c9d3bc918bf1266ec/storage/kv/namespaces/269d78f1e26048a2b78dfe0692d78fda/values/news:<date>`)
   to avoid repeating a story. A follow-up with a genuinely new development is allowed.
3. Search the live web (WebSearch / Firecrawl): Morocco (Médias24, Le360, L'Economiste, Hespress FR, TelQuel, Bank Al-Maghrib, HCP, MASEN, ONEE, Bourse de Casablanca),
   global markets (Reuters, Bloomberg, FT), Asia (China/Japan/India/ASEAN), energy and climate finance (IEA, IRENA, Carbon Brief), tech/AI/fintech, and research/reports
   (IMF, World Bank, BIS, OECD, arXiv/SSRN/NBER, Policy Center for the New South). Open the sources; every figure written must be in the source.
4. Write `ahmed/data/news/<today>.json` (schema in EDITORIAL.md): 10 items with the required mix, news <= 48 h old, research <= 14 days, distinct source URLs, FR + Darija, never advice.
5. `python3 ahmed/publish_news.py ahmed/data/news/<today>.json` validates and publishes to the site (Cloudflare KV). Fix every validator ERROR first.
6. Check `https://ahmed-radar.hamzaelbouhali.workers.dev/` is up (login page = 200). Report in 5 lines: the 10 headlines (FR), mix, and any medium-confidence item.
   If the web search tools fail, publish nothing rather than inventing: say so.
