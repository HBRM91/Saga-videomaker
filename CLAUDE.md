# Saga Videomaker: guide for Claude Code

Purpose: fully automated short-video studio for **Chef Jaouad** (AI avatar, Morocco-first, Darija + French) for TikTok /
Instagram Reels / YouTube Shorts. Strategy lives in `docs/STRATEGY.md`; weekly routine in `docs/RUNBOOK.md`.

## Pipeline (each stage is resumable and cached)
`ideas` -> `plan` -> `script` (write + lint + fact-check + revise) -> **human approval** -> `make`
(voice -> clips -> word-timed captions -> ffmpeg render -> post pack with cover, copy, AI-disclosure checklist).

## Session mode (default): Claude is the text engine
`llm.provider: session`. When the user gives an idea, **you** write the script, fact-check it (WebSearch, every scene), write post copy and subtitle translations,
and feed them to the CLI with `saga lint | import-script | import-ideas | import-package | import-subtitles`. Follow `.claude/skills/saga-session/SKILL.md`.
Never call a paid text API (Gemini/OpenRouter chat) for text the session can write; a command that exits with code 3 / `SESSION MODE` is asking you for text, not credit.

## Format sans avatar (défaut depuis le 5 déc. 2026): série `reflexe`
`config/series.yaml` -> `reflexe` a `avatar: none`: voix off + b-roll + mots-clés géants à l'écran, **aucun avatar, aucun lip-sync**, <= 48 mots, 18-26 s, `hook_title.fr` obligatoire et `on_screen` par scène (affiché pendant tout le plan).
`saga lint` refuse les scènes avatar dans une série `avatar: none`. Fiche: `docs/FORMAT_REFLEXE.md`; données YouTube et décisions: `docs/STRATEGY.md` § 11. Les affirmations sur « ce que fait l'industrie » exigent un fact-check et un wording prudent; les plans d'usine sont des illustrations IA.

**Audio = brouillon minimal (6 déc. 2026).** Jaouad enregistre lui-même la voix ET choisit la musique: ne pas investir dans l'audio. Brouillon = `SAGA_PROFILE=draft` (voix ElevenLabs Flash, 1 prise, ~0,01 $, sans lip-sync, sans musique générée, son natif Kling coupé). Toutes les séries sont `avatar: none`; les 50 scripts de `docs/bank/` sont au format sans avatar. But du compte: augmenter la notoriété et la visibilité de Jaouad.

**Étude de marché (6 déc. 2026)** : `docs/ETUDE_MARCHE.md` (Maroc, France, Maghreb) et `docs/STRATEGY.md` § 12. Accroches = affirmation ou objet, pas de question; une preuve par vidéo (étiquette réelle ou source officielle); aucune promesse de santé, aucun régime viral, aucune marque nommée sans fait prouvé; les images IA ne servent jamais de preuve; fin de vidéo: partage WhatsApp.

## Rules that must not be broken
- **Le site de lecture (`docs/bank/site/`) se met à jour EN PREMIER, toujours** (demande de l'utilisateur, 6 déc. 2026): toute modification de la banque, des scripts ou de la stratégie commence par régénérer `docs/bank/site/banque.json` (`bank.site_json`) et `index.html`, puis le reste (md/csv, docs, commit). Vérifier le rendu (Playwright) avant de répondre.
- **Chaque plan montre LE produit pertinent, reconnaissable au premier regard** (demande de l'utilisateur, 6 déc. 2026: le sachet doré de la vidéo n°10 n'avait pas l'air d'un produit d'épices). Avant d'écrire un prompt b-roll: nommer le produit réel de la scène et son emballage typique au Maroc (ex. cumin: sachet kraft transparent ou pot en verre de cumin moulu avec les graines à côté; huile d'olive: bouteille verte ou bidon; lait: brique), le décrire avec ses indices visuels (couleur de la poudre, graines entières, pot, cuillère, étal de souk) et, si le sachet doit être « lu », partir d'une image fixe (Kling image, 1 crédit) ou d'une vraie photo de référence (Unsplash/recherche web) puis `image_to_video`. Contrôle des images: « un Marocain reconnaît-il ce produit sans sous-titre ? » sinon on refait, avec l'accord de l'utilisateur. Jamais d'emballage générique (sachet doré/blanc sans indice).
- Never publish or approve a script that the fact-checker marked `block`. High-risk series (`vrai_faux`) always need a human.
- The avatar is AI-generated: every post pack must keep the AI-disclosure checklist.
- Captions: Arabic needs libass + RTL handling. `captions.chunk_markup` emits RTL words in REVERSE block order on purpose
  (libass lays override blocks out left-to-right). `tests/test_captions_render.py` verifies it pixel-wise. Don't "simplify" it.
- Voice is Jaouad's own recording (`voice.provider: human`): `saga record` -> `saga voice-import` -> `saga make`. Synthetic voices were rejected.
- Kling cannot lip-sync external audio and cannot speak Darija (it translates to English). Lip-sync = HeyGen via OpenRouter, or the ElevenLabs connector (`heygen-avatar6-turbo`, OmniHuman). Spending ElevenLabs/Kling credits needs the user's explicit OK (the auto-mode classifier blocked an unapproved ElevenLabs generation).
- Captions are language-neutral data (`subtitles/`); burned captions are a render variant (`render.variant`). Don't bake a language into the base render.
- Do not spend generation credits without telling the user the estimate (`saga cost <project>`).
- No secrets in the repo; keys live in `.env` (gitignored).

- Anything addressed to Jaouad (notes, teleprompter, banners) is FRENCH ONLY. Units are Moroccan/metric: °C, g/kg, ml/L, dirhams (the linter rejects °F/oz/lb).
- Guide cuts (Kling speech) carry a permanent banner; captions show the approved script, never the engine's speech (it misspeaks numbers).

- **LLM cost**: `saga bank -n 50` with the Gemini Pro model + web-search fact-checks exhausted the connected Google AI Studio prepayment credit mid-run (17 scripts failed with HTTP 402). Tell the user the expected spend BEFORE large batches; use `--workers` and a cheaper model for ideas, keep Pro + search for the fact-check only.
- The idea bank (`docs/bank/`) is for Jaouad: **French only** (statuses, notes, labels). English notes from the automatic checker are hidden by `bank.note_fr`.

## Commands
`saga doctor | ideas | plan | script | review | approve | record | voice-import | make | subtitles | render | clips | jobs | cost | batch | localize | learn | music | status | lint | import-script | import-ideas | import-package | import-subtitles`
Free dry run of everything: `SAGA_MOCK=1 saga ...`. Tests: `pytest -q`.

## Kling subscription
`visuals.*.provider: external` + the `kling-fulfil` skill (`.claude/skills/kling-fulfil/SKILL.md`).
