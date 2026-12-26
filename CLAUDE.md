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

**Studio web (16 déc. 2026)** : `docs/bank/site/` est un studio à 10 onglets (banque avec suivi/réserve/tableau de bord, sources, LinkedIn, reels vie réelle, podcast, marque, atelier IA, éditeur vidéo, outils, plan 30 j). Source de contenu : `docs/studio/studio.json` (français); `saga studio` valide et écrit `docs/bank/site/studio.json`; fiche: `docs/STUDIO.md`. Les posts LinkedIn n'affirment rien sans source (champ « verification »); l'éditeur et l'atelier tournent dans le navigateur, sans API de texte payante. Bibliothèque (16 déc.) : la banque a un suivi par idée (localStorage) et une réserve de 430 idées (`idees_reserve`, 30 graines + 2 × 100 + 200 ajoutées le 16 déc., ces 200 avec un champ `accroche` = accroche proposée, affirmation ou objet, jamais une question) classées en 14 catégories de mots-clés (`categories_reserve`, champs `categorie` + `mots_cles`; les 50 scripts de la banque sont classés dans `classement_banque`; vue à plat: `docs/bank/reserve_par_categorie.md`); l'onglet Sources classe les preuves de `banque.json` + `references_officielles` et signale les 23 scripts sans source: ne rien affirmer sans source officielle.

**Fondation du studio (16 déc. 2026)** : interface sans lettre ni emoji (icônes Lucide en sprite), couleurs uniquement via `tokens.css` (aucun hex en dur ailleurs, test `tests/test_site_design.py`), thème clair/sombre, PWA, et `worker/` (Worker Cloudflare : session à deux rôles + D1 pour le suivi partagé). Le Worker est **déployé** (16 déc. 2026, sur « go » explicite) à `chef-jaouad-studio.hamzaelbouhali.workers.dev`; tout nouveau déploiement ou toute clé IA exige un « go » explicite; aucune clé IA dans le dépôt ni le navigateur. Fiche: `docs/STUDIO.md` § Fondation; spec et plans dans `docs/superpowers/`.

**Assistant IA (16 déc. 2026)** : le Worker porte `/api/chat` (`worker/src/chat.js`): routage OpenAI/Claude, lint serveur (port de `check_text`, test de synchro), plafonds 2 $/jour et 25 $/mois, sorties `brouillon_ia` uniquement, actions sur liste blanche avec confirmation, jamais de validation ni de publication par l'IA. Aucune clé n'est demandée ni déployée sans « go » explicite. Fiche: `docs/STUDIO.md` § Assistant IA.

**Statistiques, commentaires, veille, cartes (16 déc. 2026)** : onglets `statistiques` (CSV, < 8 publications = « pas assez de données », le copilote ne reçoit que le tableau calculé), `commentaires` (tri local, brouillons seulement), `veille` (alerte = lien officiel https obligatoire, catégorie jamais marque, dates de fêtes estimées) et boutons « Carte WhatsApp » (refusée sans source https hors redirection). Fiche: `docs/STUDIO.md`.

**Aide, manuel et Fabrique (18 déc. 2026)** : menu en 4 groupes (16 pages), bandeau + panneau d'aide par page (`guide.js`), section `aide` (manuel de Jaouad, contenu dans `docs/studio/studio.json` → `aide`, `saga studio` écrit `docs/MANUEL_JAOUAD.md`), Banque simplifiée (« Plus de filtres »), section `fabrique` = agent côté Worker (`worker/src/agent*.js`, `/api/agent/*`, artefacts `brouillon_ia` étape par étape, mêmes plafonds et lint que le chat). Fiche: `docs/STUDIO.md` § Aide, manuel et Fabrique. Tout déploiement reste soumis à un « go » explicite.

**Identité « grande maison » (18 déc. 2026)** : demande de l'utilisateur (« premium hotels and chef »). Rail latéral bordeaux nuit (`--rail`), laiton (`--brass`, `--brass-lt`), titres en Bodoni Moda (`--font-display`, auto-hébergée, jamais sous 19 px), filet orné avec khatam en masque CSS, Banque en carte de menu (rangs en chiffres laiton italiques), bandeau de chiffres, héros photo laiton (Unsplash, `img/CREDITS.json`) sur Aujourd'hui, page de connexion du Worker assortie. Tout passe par `docs/bank/site/premium.css` (chargé en dernier, aucun hex; test `tests/test_site_design.py`); ne pas remettre de cartes arrondies ni de couleurs en dur. Vocabulaire de l'interface : Retours de salle (commentaires), Marché du jour (veille), Mise en place (fabrique), Sous-chef (copilote); groupes du menu Le service / La cuisine / La salle / La maison.

## Rules that must not be broken
- **Pipeline v2 = stills first** (`docs/PIPELINE_V2.md`, user request 26 Dec 2026). New videos: (1) search the real product: its **formats and dimensions** go in `docs/products/` with the quoted source line (`saga product search` / `check`; no page found = `unverified`, never an invented number), then write a fiche (`docs/fiches/`), (2) write one shot spec per scene (`docs/shots/`, `saga shots`), (3) generate stills (~1 credit each), answer the checklist, show the contact sheet, and run `saga approve-stills --sheet <code> --by <name>` **only after the user's explicit yes**, (4) record the voice, (5) move stills with ffmpeg by default; pay for Kling video only for one allowed action. A real commercial photo is read for facts only, **never sent to an image or video model**. Never add `--legacy-broll` or `--over-cap` without the user asking.
- **Physical accuracy**: nothing is inserted, opened, closed, cut, squeezed or mixed on screen (before still + after still); a thing goes into a container only if declared, sourced sizes fit (sizes come from `docs/products/`, never typed into a shot); an opaque closed pack shows no contents; no text-bearing surface in a prompt. The linter only reads words and declared sizes: the picture check and the human approval decide.
- **Kling calls pin model, duration, resolution, audio** (copy the job's `engine_args`). The MCP default (4.5 Preview, 30 s, 1080p) could spend most of the balance in one call.
- **ElevenLabs = voice only** (user rule, 26 Dec 2026). Allowed: the draft voice-over (TTS) and transcribing that voice to time captions (STT). Forbidden: video, images, lip-sync/avatar, music, sound effects, voice agents or any creative flow, through the API or the connector (`creative_generate_video`, `creative_generate_image`, `creative_edit_image`, `creative_run_flow_nodes`…), even as a fallback and even when credits are about to expire. `saga` refuses an ElevenLabs engine in `visuals` (`config.voice_only_guard`, `tests/test_voice_only.py`).
- **Le site de lecture (`docs/bank/site/`) se met à jour EN PREMIER, toujours** (demande de l'utilisateur, 6 déc. 2026): toute modification de la banque, des scripts ou de la stratégie commence par régénérer `docs/bank/site/banque.json` (`bank.site_json`) et `index.html`, puis le reste (md/csv, docs, commit). Vérifier le rendu (Playwright) avant de répondre.
- **Chaque plan montre le FORMAT et la FORME typiques du produit, jamais un vrai produit de marque** (demande de l'utilisateur, 6 déc. 2026: le sachet doré de la vidéo n°10 n'évoquait pas des épices, mais on ne montre pas non plus une vraie marque). Le plan est un exemple de la catégorie: emballage reconnaissable au premier regard mais **sans marque, sans logo, sans texte lisible, sans photo d'un produit réel**. Ex. épices: pot en verre ou sachet kraft transparent avec la poudre visible et des graines entières à côté; huile: bouteille verte ou bidon; lait: brique blanche neutre. Dans le prompt, décrire la forme, la matière, la couleur et le contenu visible; ne jamais nommer de marque ni utiliser de vraie photo de référence. Un emballage générique sans indice (sachet doré) reste un défaut. Contrôle: « un Marocain reconnaît-il la catégorie de produit sans sous-titre, sans reconnaître une marque ? » sinon on refait, avec l'accord de l'utilisateur. Le vrai produit n'apparaît que dans le plan filmé par Jaouad lui-même (`preuve_reelle`).
- Never publish or approve a script that the fact-checker marked `block`. High-risk series (`vrai_faux`) always need a human.
- The avatar is AI-generated: every post pack must keep the AI-disclosure checklist.
- Captions: Arabic needs libass + RTL handling. `captions.chunk_markup` emits RTL words in REVERSE block order on purpose
  (libass lays override blocks out left-to-right). `tests/test_captions_render.py` verifies it pixel-wise. Don't "simplify" it.
- Voice is Jaouad's own recording (`voice.provider: human`): `saga record` -> `saga voice-import` -> `saga make`. Synthetic voices were rejected.
- Kling cannot lip-sync external audio and cannot speak Darija (it translates to English). Lip-sync = HeyGen via OpenRouter only (never ElevenLabs). Spending Kling, OpenRouter or ElevenLabs voice credits needs the user's explicit OK.
- Captions are language-neutral data (`subtitles/`); burned captions are a render variant (`render.variant`). Don't bake a language into the base render.
- Do not spend generation credits without telling the user the estimate (`saga cost <project>`).
- No secrets in the repo; keys live in `.env` (gitignored).

- Anything addressed to Jaouad (notes, teleprompter, banners) is FRENCH ONLY. Units are Moroccan/metric: °C, g/kg, ml/L, dirhams (the linter rejects °F/oz/lb).
- Guide cuts (Kling speech) carry a permanent banner; captions show the approved script, never the engine's speech (it misspeaks numbers).

- **LLM cost**: `saga bank -n 50` with the Gemini Pro model + web-search fact-checks exhausted the connected Google AI Studio prepayment credit mid-run (17 scripts failed with HTTP 402). Tell the user the expected spend BEFORE large batches; use `--workers` and a cheaper model for ideas, keep Pro + search for the fact-check only.
- The idea bank (`docs/bank/`) is for Jaouad: **French only** (statuses, notes, labels). English notes from the automatic checker are hidden by `bank.note_fr`.

## Commands
`saga doctor | studio | ideas | plan | script | review | approve | record | voice-import | make | subtitles | render | clips | jobs | cost | batch | localize | learn | music | status | lint | import-script | import-ideas | import-package | import-subtitles`
Free dry run of everything: `SAGA_MOCK=1 saga ...`. Tests: `pytest -q`.

## Kling subscription
`visuals.*.provider: external` + the `kling-fulfil` skill (`.claude/skills/kling-fulfil/SKILL.md`).
