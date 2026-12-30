---
name: saga-session
description: Run the Saga pipeline inside the Claude Code session, on the user's Claude subscription. Use whenever the user gives an idea, topic or "fais une vidéo sur …" for Chef Jaouad, or asks for ideas, a script, a fact-check, post copy or subtitle translations. Claude writes every text step itself; the saga CLI only validates, imports and renders. No external text-LLM API is called.
---

# Saga in session mode (`llm.provider: session`)

**Rule:** never call a paid text API (Gemini/OpenRouter chat) for ideas, scripts, fact-checks, post copy or translations.
*You* (Claude in this session) write them, then hand them to the CLI with the `saga import-*` commands.
If a `saga` command prints `SESSION MODE: text step ...` (exit 3) it needs text from you, not credit.

New videos use the stills-first flow (`docs/PIPELINE_V2.md`): after the script, search the real product (web, never a brand in a prompt), write `docs/fiches/<slug>.json` (`saga fiche`), write one shot spec per scene and attach it with `saga shots`.

**Before the fiche, search the real format and size** (never from memory):
1. `saga product check` lists what the catalogue already has; reuse it.
2. Missing: `saga product search "<words>" --save <category>` (net contents, brands to ban).
3. Web-search each size on a manufacturer, packaging-supplier or shop page and open the page. Write
   `docs/products/<category>.json` (copy the shape of an existing file) with `size_url` and `size_quote` copied word for
   word. No page: `size_basis: "unverified"` and no numbers. Never fill a gap with an estimate marked `verified`.
4. `saga product check <category> --online`. Put `format: "<category>/<id>"` in each product shot.

Spending that still needs the user's explicit OK: Kling credits (`saga cost <project>` first), HeyGen lip-sync (OpenRouter). ElevenLabs is voice only: never its video, image, lip-sync, music or sound tools.
Anything addressed to Jaouad (notes, teleprompter, banners) is **French only**; units are Moroccan (°C, g/kg, ml/L, DH).

## When the user launches an idea ("fais une vidéo sur le safran")

1. **Read the editorial brain** (once per session): `saga/prompts/script.md` (rules + JSON schema), `saga/prompts/hooks.md`,
   `config/brand.yaml` (guardrails), `config/series.yaml` (pick the series), `config/market_morocco.md`, `config/voice_samples.md`.
2. **Write the script JSON** in `scratchpad/<slug>.json` following the schema of `script.md`:
   `title, series, language (fr; ary only when the user asks for Darija), hook_title{fr,ary}, scenes[{role,visual,text,on_screen,broll_prompt}], claims[], needs_expert_review, search_keywords`.
   Spoken French (tutoiement, short lines; in a Darija script: Arabic script, Casablanca style), sentences <= 11 words, 6-8 scenes, **all b-roll (no avatar, every series is `avatar: none`)**, <= 48 words in total, `hook_title.fr` + an `on_screen` keyword (French CAPS, 2-5 words) on every scene, hook first, voice-over sign-off/question last (docs/FORMAT_REFLEXE.md).
   In a Darija script, add `fr_reference` (one French line per scene). Add `idea` / `verify` notes (French).
2b. **Format du produit dans chaque plan**: les `broll_prompt` décrivent la forme et le contenu typiques de la catégorie (pot, sachet kraft transparent, bouteille, brique), reconnaissables sans sous-titre, **sans marque, sans logo, sans texte lisible, jamais un vrai produit** (voir `docs/PROMPTS.md` § 1b).
3. **Fact-check it yourself, every scene**, not only the listed claims: WebSearch (or Firecrawl search) primary sources (FSA, USDA/FSIS, CDC, ONSSA, COI, EU texts).
   Check: numbers, temperatures (°C), health wording, internal consistency between scenes, home tests state their limit.
   Fix the text until it holds. Record the result in the JSON as
   `"factcheck": {"verdict": "pass|revise|block", "claims": [{"claim","status": supported|partly|unsupported|false|risky,"note","sources":[...]}], "issues": [], "sources": [urls], "required_disclaimer": ""}`.
   `block` means do not produce it. High-risk topics (`vrai_faux`, meat re-freezing, CO/charcoal, parasites, medical) always need Jaouad/expert validation: set `needs_expert_review: true`.
4. `saga lint <file>.json` -> fix errors, read warnings. Then `saga import-script <file>.json [--idea <id>]` -> creates `output/<date>_<slug>/` with `review.md`.
5. **Show the user** the script (the spoken French lines), the fact-check verdict with sources and the open points. **Stop and wait for approval**:
   `saga approve <project>` only after the user says yes. Never approve a `block`.

## After approval

6. **Voice**: Jaouad records. `saga record <project>` -> teleprompter page (French UI); the user gives the audio; `saga voice-import <project> <audio>`.
   (Guide cut with Kling's own voice: `SAGA_PROFILE=guide`, `--native`.)
7. **Clips**: `saga make <project>` stops with pending Kling jobs -> run the **`kling-fulfil`** skill (tell the user the credit estimate first: `saga cost <project>`).
8. **Audio = draft only.** Jaouad records the real voice and picks the music, so do not invest in audio: use `SAGA_PROFILE=draft` (one cheap Flash take ~$0.01, no lip-sync, no generated music, Kling native audio off). No lip-sync step exists in the avatar-free format.
9. `saga make <project>` renders everything it can. If it ends with `waiting-text`, write the missing text yourself:
   - **Post copy** -> `post_copy.json` following `saga/prompts/package.md` (TikTok/Instagram/YouTube captions, hashtags, pinned comment, `cover_text{fr,ary}`);
     import: `saga import-package <project> post_copy.json`. Darija + French search words in the first line; no medical claims; reflect any disclaimer.
   - **Subtitle translations** -> `subs.json` = `{"fr": {"hook_title","scenes":[{"text","on_screen"}]}, "en": {...}}` following `saga/prompts/subs.md`
     (same scene count, numbers/units unchanged, no `[tags]`); import: `saga import-subtitles <project> subs.json`.
   - Then `saga make <project>` again (it does not re-render a finished video) -> `livraison/` (raw video, subtitle files, thumbnail), `post.md`.
10. Keep the AI-disclosure checklist in every post pack. Report to the user: files, what was spent (Kling credits), what Jaouad must still check.

## Ideas (no script yet)
When the user asks for ideas: write a JSON list following `saga/prompts/ideas.md` (series, working_title, product, angle, claim_risk, virality, feasibility,
season_fit, hooks[{fr, ary}], why_it_works, publish_window, verify), then `saga import-ideas ideas.json` (dedupe + score) and `saga ideas --list`.

## Batches
Write scripts one by one with the same procedure (no external API, so no surprise cost). The 50-idea bank in `docs/bank/` was built that way;
`saga load-bank docs/bank/banque.json` recreates its scripts as projects.

## Don't
- Don't call `saga bank`, `saga script`, `saga batch` or `saga localize` for text generation in session mode: they need an API (they exit with code 3).
- Don't approve scripts yourself, don't use ElevenLabs for anything but voice, don't spend Kling/ElevenLabs credits without telling the user the estimate, don't put secrets in the repo.

## Delivery model (every video, user request 30 Dec 2026)
- Write and import scripts with `language: fr` (French voice). Darija only when the user asks.
- Send the user the four files of `output/<project>/livraison/`: `video.mp4` (raw: no text, voice only), `sous-titres_fr.srt`, `titres-ecran.srt`, `miniature.jpg`. Not `final.mp4`, unless asked.
- `saga deliver <project>` rebuilds that folder for free. Bank scripts need their French lines under the word limit first (`load-bank` says which).

