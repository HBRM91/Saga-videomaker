# Studio Chef Jaouad : moteur et copilote (spec de design)

Date : 16 déc. 2026. Statut : **à relire** (aucun code d'implémentation écrit).

## 1. But
Transformer le site `docs/bank/site/` en moteur et copilote pour Jaouad : un mode téléphone très simple pour lui, un mode Studio pour l'opérateur, un état partagé entre les deux, un copilote IA (OpenAI + Claude) et une boucle d'apprentissage à partir des statistiques. But du compte : augmenter la notoriété et la visibilité de Jaouad.

## 2. Décisions déjà prises (utilisateur)
- Deux modes : **Jaouad** (téléphone) et **Studio** (ordinateur).
- Le copilote appelle les API depuis le site, via un **Worker Cloudflare** qui garde les clés. Fournisseurs : **OpenAI et Claude** (directement, ou via OpenRouter, déjà connecté ; à trancher au déploiement).
- v1 : « Aujourd'hui » (mode Jaouad), chat copilote avec la banque en mémoire, analytics et boucle d'apprentissage.
- Approche A : un seul Worker sert le site et `/api`; état partagé en D1; deux codes d'accès; plafonds **2 $/jour et 25 $/mois** (modifiables).
- Hors v1 : commentaires et DM, upload de la voix vers R2, publication automatique, tout changement de la règle du pipeline CLI.

## 3. Règles qui restent vraies
- Le pipeline CLI reste en mode session : scripts et fact-checks sont écrits et vérifiés dans la session Claude Code. L'API du Worker n'est **pas** utilisée pour le pipeline.
- Le copilote web produit des **brouillons** (`statut: "brouillon_ia"`). Aucune route ne peut passer un script en `valide`, `pass` ou `publie` : seuls le bouton « Je valide » de Jaouad ou le code opérateur le peuvent. `vrai_faux` exige toujours un humain.
- Tout ce qui s'adresse à Jaouad est en français, unités métriques, aucune promesse de santé, aucune marque nommée, accroche sans question, aucune source inventée.
- Aucune clé dans le dépôt ni dans le navigateur. Rien n'est déployé et aucune clé n'est demandée sans accord explicite de l'utilisateur.
- Le site se met à jour en premier ; rendu vérifié avec Playwright.

## 4. Architecture
```
Téléphone Jaouad ─┐                        ┌ D1 : suivi, notes, journal, stats
                  ├─► Worker (site + /api) ┤ KV : sessions, budget
Ordinateur Studio ┘                        └ OpenAI (rapide) · Claude (soigneux)
CLI / Claude Code ─► /api/op (code opérateur) : même état
```
Dossiers : `worker/` (`index.js`, `auth.js`, `llm.js`, `lint.js`, `state.js`, `prompts.js`, `schema.sql`, `wrangler.toml`), `docs/bank/site/` (`jaouad.js`, `copilot.js`, `analytics.js`, client `api()` dans `app.js` avec repli local). `deploy/` actuel (`worker.template.js`, `build_worker.py`) est remplacé.

**Bug existant à corriger** : `deploy/build_worker.py` n'embarque que `.html` et `.json` ; un déploiement actuel n'enverrait ni `app.js` ni `app.css` ni les autres scripts. Le nouveau build embarque tous les fichiers du site, et un test échoue si un fichier manque.

## 5. Mode Jaouad (`#aujourdhui`, mobile-first, français)
1. **Aujourd'hui** : la vidéo à tourner maintenant (état « à tourner », ordre des vagues).
2. **Je filme** : checklist du plan réel (`preuve_reelle`), conseils lumière et durée, bouton « c'est fait » (→ « filmé »).
3. **Je lis** : téléprompteur grand texte à défilement, script approuvé uniquement.
4. **Je m'enregistre** : enregistrement navigateur, fichier téléchargeable (upload R2 hors v1).
5. **Je valide** : « Je valide » ou « À corriger » avec une note.
Repli : sans API, tout fonctionne en local comme aujourd'hui (localStorage).

## 6. Mode Studio
Les 10 onglets existants plus **Copilote** et **Analytics**. Le suivi de la Banque est lu et écrit via l'API (état partagé), avec repli local.

## 7. Copilote (`/api/chat`)
- Entrée : question, mode, type de tâche. Le **paquet de contexte** est construit côté serveur : persona et garde-fous, titres de la banque, suivi, sources de l'idée concernée, statistiques récentes.
- Tâches à prompts fixes (issus de `studio.json`) : `hooks`, `legende`, `post_linkedin`, `reponse_commentaire`, `semaine`, `analyse_stats`, `libre`.
- Routage (table de config, pas en dur) : `hooks, legende, reponse_commentaire, aujourdhui` → OpenAI ; `post_linkedin, analyse_stats, semaine, libre` → Claude ; toute affirmation factuelle → Claude, étiquetée « à vérifier ».
- Réponses en flux. Le mode Jaouad n'expose qu'un sous-ensemble de tâches.
- Sources : le copilote répond depuis les entrées de l'onglet Sources ou dit « aucune source enregistrée ».

## 8. Garde-fous serveur
- `worker/lint.js` porte les règles `ia.regles_controle` (termes de santé, unités interdites, marques, absolus, accroche en question, 48 mots pour un script).
- Réponse fautive : **une** régénération avec la liste des fautes ; si elle échoue encore, elle est renvoyée signalée avec les passages en cause.
- Test de synchronisation pytest : `lint.js` et `saga/studio.py` donnent le même verdict sur un corpus fixe (les 50 scripts de la banque doivent passer).

## 9. Sécurité et budget
- Deux codes (secrets du Worker) : Jaouad (tâches limitées) et opérateur (tout, y compris `/api/op`). Échange contre un cookie de session signé avec expiration. Le mot de passe existant devient le code opérateur.
- Clés `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` (ou `OPENROUTER_API_KEY`) uniquement en secrets du Worker.
- Plafonds en KV : 2 $/jour, 25 $/mois, limite de débit par session. Au plafond, message en français ; le reste du site continue. Un panneau Studio affiche la consommation par type de tâche.
- Les commentaires et stats collés sont passés comme données citées, jamais comme instructions ; les sorties du modèle sont échappées à l'affichage.

## 10. Analytics (`/api/analytics`)
- Import CSV TikTok Studio, Instagram ou YouTube, analysé dans le navigateur (mapping de colonnes par plateforme). Appariement à une idée par titre ou par `#id` dans la description.
- **Calculs en code**, testés : moyennes par série et par « peur », taux de partage et de sauvegarde, rétention de l'accroche, 20 % haut et bas. Moins de 8 posts dans une série : « pas assez de données ».
- Claude n'**interprète** que le tableau calculé : à doubler, à arrêter, trois expériences, trois prochaines vidéos tirées de la Réserve et de la Banque. Résultats stockés en D1 (tendances).

## 11. Tests
- Worker (local, sans réseau) : auth et expiration, limites de rôle, plafonds, routage, boucle de lint avec modèle simulé, absence de route qui valide seule.
- pytest : synchronisation des deux linters ; le bundle contient tous les fichiers du site.
- Playwright : mode Jaouad à 390 px (5 écrans, défilement, synchronisation entre deux contextes), copilote avec API simulée, import CSV d'exemple, repli hors ligne.

## 12. Livraison en étapes (chacune livrable seule)
1. Fondation : `worker/`, auth, état D1 partagé, correction du bundle, repli local. Pas d'IA.
2. Mode Jaouad (5 écrans).
3. Copilote : chat, routage, lint serveur, budget.
4. Analytics : import CSV, calculs, interprétation.
5. Déploiement : sur accord explicite de l'utilisateur ; liste des secrets (codes, clés) et commandes préparées par Claude.

## 13. Risques et points ouverts
- Coût : les plafonds protègent le budget ; la consommation réelle est inconnue avant usage.
- Deux linters (Python et JS) : le test de synchronisation limite la dérive.
- Fournisseur : OpenAI/Anthropic en direct ou OpenRouter, décidé au déploiement ; le code est indépendant du choix.
- Les 23 scripts sans source et les 10 liens de redirection de la banque restent à traiter avant que le copilote puisse s'appuyer sur toutes les sources.
