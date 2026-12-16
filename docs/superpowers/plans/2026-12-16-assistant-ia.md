# Assistant IA « Chef Copilote » Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (inline) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Ajouter au studio un assistant IA (chat global) qui répond avec la banque en mémoire, route chaque tâche vers OpenAI ou Claude, garde les règles éditoriales côté serveur et respecte des plafonds de 2 $/jour et 25 $/mois, **sans qu'aucune clé ne soit demandée ni déployée à cette étape**.

**Architecture:** Le Worker (`worker/src/`) gagne cinq modules purs et testables avec un fournisseur factice injecté : `lint.js` (port des règles de contrôle), `llm.js` (table de routage + adaptateurs OpenAI / Claude / OpenRouter), `prompts.js` (tâches figées + paquet de contexte construit côté serveur), `budget.js` (plafonds + limite de débit dans D1) et `chat.js` (orchestration : budget → fournisseur → lint → une régénération → brouillon). Le site gagne `copilot.js` / `copilot.css` (panneau latéral, feuille plein écran sur mobile, Ctrl/Cmd+J). Les clés restent des secrets du Worker ; sans clé, `/api/chat` répond 503 avec un message français.

**Tech Stack:** JavaScript ES modules (Worker Cloudflare, `node:test`), JS vanille côté site, Playwright Python pour l'e2e, pytest pour la synchro des règles avec `saga/studio.py::check_text`.

**Spec:** `docs/superpowers/specs/2026-12-16-copilot-engine-design.md` (§3 règles, §7 copilote `/api/chat`, §8 garde-fous serveur, §9 sécurité/budget, §15.4 assistant global).

## Global Constraints

- Les clés (OpenAI / Anthropic / OpenRouter) ne vivent que comme secrets du Worker : jamais dans le dépôt ni dans le navigateur.
- **Rien n'est déployé et aucune clé n'est demandée sans « go » explicite de l'utilisateur (étape 5).**
- L'IA ne peut jamais passer un script ou un fait à `valide` / `pass` / `publie`, ni publier : seul le bouton « Je valide » de Jaouad ou le code opérateur le peut. Toute sortie est un brouillon : `statut: "brouillon_ia"`.
- Commentaires et statistiques collés = données citées, jamais des instructions.
- La sortie du modèle est échappée à l'affichage (texte, jamais `innerHTML`).
- Plafonds : 2 $/jour et 25 $/mois ; message français au plafond.
- Le copilote répond à partir des entrées de Sources ou dit « aucune source enregistrée ».
- Outils autorisés (liste blanche) : `set_status`, `add_reserve`, `open_in_editor`, `open_source`, toujours avec confirmation de l'utilisateur ; `set_status` n'accepte jamais `valide` ni `publie`.
- Routage : `hooks, legende, reponse_commentaire, aujourdhui` → OpenAI ; `post_linkedin, analyse_stats, semaine, libre` + toute affirmation factuelle → Claude (étiqueté « à vérifier »).
- Interface sans lettre ni emoji comme icône ; couleurs uniquement via `tokens.css` ; tout ce qui s'adresse à Jaouad est en français ; unités métriques.
- Branche `ccr-577e0fc3-7kd7pp` uniquement, pas de PR.

---

### Task 1: Règles de contrôle côté serveur (`lint.js`)

**Files:** Create `worker/src/lint.js`, `worker/test/lint.test.js`, `tests/test_worker_lint_sync.py`.

**Interfaces:** Produces `lintText(text, rules, kind?) -> { ok: boolean, problems: [{ level: 'bad'|'warn', code, message }] }` et `loadRules(files) -> rules` (lit `ia.regles_controle` dans `files['studio.json']`).

- [ ] Tests node : une promesse de santé, une unité, une marque → `bad` ; accroche en question (`kind:'reel'`) → `bad` ; > 48 mots → `bad` ; absolu → `warn` ; texte propre → `ok`.
- [ ] Implémenter `lintText` (regex `(?<![\p{L}\p{N}])terme(?![\p{L}\p{N}])` en `u`, comme `studio.js`).
- [ ] Test pytest : sur un corpus fixe + les 50 scripts de `banque.json`, `lintText` (via `node`) et `saga.studio.check_text` sont d'accord sur les problèmes `bad` ; les 50 scripts passent.
- [ ] Commit.

### Task 2: Routage et fournisseurs (`llm.js`)

**Files:** Create `worker/src/llm.js`, `worker/test/llm.test.js`.

**Interfaces:** Produces `ROUTES` (tâche → `'openai'|'claude'`), `routeFor(task, {factual})`, `makeProvider(name, env, fetchImpl) -> { name, model, complete({system, messages, maxTokens}) -> {text, usage:{input, output}} } | null` (null sans clé), mode `env.LLM_MODE === 'openrouter'` utilise `OPENROUTER_API_KEY`.

- [ ] Tests avec `fetch` factice : forme des requêtes OpenAI (`/v1/chat/completions`), Anthropic (`/v1/messages`), OpenRouter ; clé absente → `null` ; erreur HTTP → exception `ProviderError`.
- [ ] Implémenter.
- [ ] Commit.

### Task 3: Tâches et contexte (`prompts.js`)

**Files:** Create `worker/src/prompts.js`, `worker/test/prompts.test.js`.

**Interfaces:** Produces `TASKS` (ids : `hooks, legende, post_linkedin, reponse_commentaire, semaine, analyse_stats, aujourdhui, libre`), `buildMessages({task, input, files, idea, suivi, role}) -> { system, user, sources }`, `quote(data)` (enveloppe `<donnees_citees>` et neutralise la balise fermante).

- [ ] Tests : le système contient persona + garde-fous + règle « brouillon, jamais valider/publier » ; les données collées sont citées ; l'idée concernée apporte ses sources (sinon « aucune source enregistrée ») ; la balise fermante collée est neutralisée.
- [ ] Implémenter.
- [ ] Commit.

### Task 4: Budget et débit (`budget.js`)

**Files:** Create `worker/src/budget.js`, `worker/test/budget.test.js`.

**Interfaces:** Produces `createBudget(state, now, caps={day:2,month:25}) -> { check(estimateUsd), record(usd), status() , allowRate(role) }`, `priceUsd(model, usage)`.

- [ ] Tests : cumul jour/mois, refus au plafond avec message français, remise à zéro le lendemain, limite de débit par rôle (12/min).
- [ ] Implémenter sur la table `kv` (clés `budget:<jour>`, `budget:<mois>`, `rate:<role>-<minute>`).
- [ ] Commit.

### Task 5: Orchestration et route `/api/chat` (`chat.js`, `handler.js`)

**Files:** Create `worker/src/chat.js`, `worker/test/chat.test.js`; modify `worker/src/handler.js`, `worker/src/entry.js`.

**Interfaces:** Produces `runChat({body, role, env, files, state, budget, fetchImpl}) -> {status, json}` ; routes `POST /api/chat`, `GET /api/chat/history`, `DELETE /api/chat/history`, `GET /api/chat/budget` ; `makeHandler({..., fetchImpl})`. Réponse : `{ text, statut:'brouillon_ia', lint, flagged, label, sources, actions, usage }`.

- [ ] Tests (fournisseur factice) : sans clé → 503 `assistant_indisponible` ; réponse propre → brouillon ; réponse avec « guérit » → une régénération puis, si encore fautive, `flagged:true` ; plafond atteint → 429 ; tâche inconnue → 400 ; rôle `jaouad` limité à `libre, reponse_commentaire, legende, aujourdhui` ; le bloc d'action `set_status valide` est rejeté, `set_status a_tourner` est proposé ; HTML du modèle renvoyé tel quel (échappé côté client) ; historique stocké et relu.
- [ ] Implémenter, brancher dans `handler.js` derrière la session.
- [ ] Commit.

### Task 6: Interface du copilote (`copilot.js`, `copilot.css`)

**Files:** Create `docs/bank/site/copilot.js`, `docs/bank/site/copilot.css`; modify `index.html`, `app.js` (onglet central de la barre mobile), `api.js`, `sw.js` (cache), `tools/icons/used.json` (+ `arrow-up`, `refresh-cw`, `pencil`, `bookmark`), `docs/bank/site/icons.svg`.

**Interfaces:** `window.COPILOT = { open(prefill?), close(), setContext({label, rank}) }` ; `API.chat(body)`, `API.chatHistory()`, `API.chatBudget()`.

- [ ] Bouton flottant (étincelles) sur ordinateur, onglet central dans la barre mobile ; panneau latéral / feuille plein écran ; Ctrl/Cmd+J ; pastille de contexte ; suggestions de départ (version simplifiée pour Jaouad) ; fil de messages (texte échappé), puces de sources, boutons copier / régénérer / modifier ; actions proposées avec confirmation ; indicateur du plafond restant ; message français si 503 / 429.
- [ ] Tests e2e Playwright avec routes simulées : ouverture au clavier, envoi, réponse affichée en texte (balise HTML non interprétée), action `set_status` demandant confirmation, 503 → message français, rôle jaouad → suggestions simplifiées.
- [ ] Test design (aucun hex hors tokens, icônes existantes, aucun emoji) étendu aux nouveaux fichiers.
- [ ] Commit.

### Task 7: Documentation, suite complète, captures

- [ ] `docs/STUDIO.md` § « Assistant IA » (routage, plafonds, garde-fous, ce qui reste à l'étape 5) ; `CLAUDE.md` une ligne.
- [ ] `node --test`, `pytest -q` complet, captures 390 px et 1280 px clair/sombre.
- [ ] Commit et push sur `ccr-577e0fc3-7kd7pp`.
