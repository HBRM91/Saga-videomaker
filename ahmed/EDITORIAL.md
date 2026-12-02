# Radar Ahmed: editorial rules (finance, green energy, green finance, economy; Morocco + global)

Audience: Ahmed, who explains money, energy and the economy to a Moroccan audience (Darija + French), then French-speaking and world audiences.
The site UI is French. Every content field exists in **French (`fr`) and Darija (`ary`)**. Today in this project = see the task prompt (use the real date from `date`).

## Non-negotiable rules
1. **Facts only from sources you actually opened or saw in search results.** Every number, date, name, law, target, price or ranking must carry a source URL.
   Never invent or "remember" a figure. If you cannot confirm a figure, write the sentence without it. Your training data stops in mid-2026: **search for the current value** of anything that moves (rates, index levels, inflation, capacity, prices, targets, laws).
2. Prefer primary/institutional sources: Bank Al-Maghrib (bkam.ma), HCP (hcp.ma), Ministère de l'Économie et des Finances, Office des Changes, MASEN, ONEE, ADEREE/AMEE, OCP, AMMC, Bourse de Casablanca, CDG, IEA, IRENA, World Bank, IMF, AfDB (BAD), EIB, UNFCCC, BIS, ECB, Fed, Eurostat, UN Comtrade; then reputable press (Reuters, Bloomberg, FT, Le Monde, Les Échos, Médias24, Le360, L'Economiste, TelQuel, The Africa Report, Hespress FR). Research: arXiv, SSRN, NBER, journals, think tanks (Policy Center for the New South, IFRI, OECD, Brookings, Bruegel).
3. **Educational information, never investment advice.** No "achetez / vendez / garanti / rendement assuré / sûr à 100 %". No price predictions stated as certain. Say "scénario", "selon X", "à surveiller".
4. Neutral on politics. No accusations, no rumours, no unverified claims about people or companies. Present both sides when a topic is contested.
5. Units for Morocco: **MAD / DH** (also give € or $ when the source does), metric units, °C. MW/GW/TWh/Mt/km are fine. Always say the year or "à fin <mois année>" next to a figure (`as_of`).
6. No copying: write your own sentences (short quotes under 15 words are fine, in quotes, with the source).
7. Each item must stay true even if read alone (no "as said above").

## Language
- **fr**: clear, oral-friendly French, tutoiement NOT required (neutral "on/vous"), short sentences, define jargon once.
- **ary (Darija marocaine) written in Arabic letters**, like a Casablancais explaining to a friend: واش، كيفاش، شنو، بزاف، دابا، غادي، كاين، هاد/هادي، ديال/د، فين، حيت، بحال، خاصك، راه، ماشي، عندو، كيدير، تقدر.
  NEVER fusha (لأن، سوف، الذي، الذين، حيث أن، هل، يمكن أن). French/Latin loan-words are natural and encouraged for technical terms: taux directeur, inflation, obligations vertes, green bond, MASI, ESG, CBAM, kWh... (write them in Latin letters).
  Write digits as digits. Keep the same numbers, units and caution words as the French.

## Topic card schema (`ahmed/data/parts/topics_*.json`: a JSON list)
```json
{
 "id": "t01", "group": "energie|finance_verte|economie_maroc|marches|monde_tech",
 "scope": ["maroc","global"],
 "title": {"fr": "...", "ary": "..."},
 "hook": {"fr": "1 sentence that makes people curious (question or surprising fact)", "ary": "..."},
 "explainer": {"fr": "110-160 words, plain, structured in 2-3 short paragraphs separated by \n\n", "ary": "same content, 110-160 words"},
 "key_facts": [{"fact": {"fr": "one sourced fact", "ary": "..."}, "source": "https://...", "as_of": "2026-10"}],   // 3 to 5
 "morocco": {"fr": "2-3 sentences: the Moroccan angle", "ary": "..."},
 "global": {"fr": "2-3 sentences: the world context", "ary": "..."},
 "watch": {"fr": "what to follow next (dates, decisions, indicators)", "ary": "..."},
 "angles": ["French titles of 2-3 posts/videos Ahmed could make from this topic"],
 "risk": "low|medium|high",       // how easy it is to get this topic wrong (high = legal/market/health-type claims, fast-moving numbers)
 "sources": [{"title": "...", "publisher": "...", "url": "https://...", "date": "YYYY-MM-DD or YYYY-MM"}],   // >= 3, at least one primary/institutional
 "verify": "French note: what Ahmed must re-check before publishing (volatile numbers, pending decisions)"
}
```

## Daily news item schema (`ahmed/data/news/YYYY-MM-DD.json`: object `{ "date": "YYYY-MM-DD", "items": [10 items] }`)
```json
{
 "id": "n01", "category": "maroc_eco|marches|energie_verte|finance_verte|tech|recherche|asie|monde",
 "scope": "maroc|global",
 "kind": "news|research|data",
 "headline": {"fr": "<= 14 words, factual, no clickbait", "ary": "..."},
 "summary": {"fr": "2-3 sentences: what happened, with the key figure(s) and date", "ary": "..."},
 "why_it_matters": {"fr": "1-2 sentences, Moroccan angle first, else global impact", "ary": "..."},
 "post_idea": "French: one-line idea of how Ahmed could turn it into a post/video",
 "source": {"name": "publisher", "url": "https://...", "published": "YYYY-MM-DD"},
 "also": [{"name": "...", "url": "https://..."}],     // optional corroborating sources
 "confidence": "high|medium"    // medium = single secondary source or early report
}
```
Daily mix of 10: at least 4 Morocco (economy, markets, energy, finance verte), at least 1 research/report (IEA, IRENA, World Bank, IMF, BAM, arXiv/SSRN...),
at least 1 Asia item (China/Japan/India/ASEAN markets, trade or energy), at least 1 tech/AI/fintech item, rest global markets/energy/climate finance.
News must be from the last 48 hours (research/reports up to 14 days). No item twice across days (check the previous day files and headlines).

Validate before finishing: `python3 ahmed/validate.py topics ahmed/data/parts/topics_X.json` or `python3 ahmed/validate.py news ahmed/data/news/<date>.json`.
