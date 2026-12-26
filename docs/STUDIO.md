# Studio Chef Jaouad (site web, 16 déc. 2026)

Ouvrir `docs/bank/site/index.html` (serveur statique : `python3 -m http.server -d docs/bank/site`). Une seule page, 10 onglets :

| Onglet | Contenu | Source |
|---|---|---|
| Banque | tableau de bord (avancement par vague, prochaine à tourner), **suivi** par idée (idée → à tourner → filmé → monté → validé → publié + note, mémorisé dans le navigateur, export/import JSON), filtres statut/peur/vague, tri, sous-onglet **Réserve** (30 graines à scripter), déclinaisons LinkedIn/reel/podcast + prompts Claude, bouton « Monter dans l'éditeur » | `docs/bank/banque.json` + `idees_reserve` |
| Sources | bibliothèque de preuves : scripts sans source (à sourcer en priorité, prompt prêt), points fragiles, 6 références officielles vérifiées, toutes les sources classées par type (officiel, science, industrie, presse, lien à remplacer) avec les idées qui les utilisent, faits vérifiés copiables | `banque.json` + `references_officielles` |
| LinkedIn | profil à optimiser, 7 segments de réseau avec messages, routine de 20 min, 12 posts d'autorité, 3 carrousels, newsletter | `docs/studio/studio.json` |
| Reels vie réelle | 20 contenus filmés par Jaouad (plans, preuve réelle, vague de tournage) | idem |
| Podcast | concept, déroulé, 12 épisodes, chaîne de production et d'extraits | idem |
| Marque | piliers, couleurs, typographies, ton, formules, garde-fous (lus dans `config/brand.yaml`), liste « avant de publier » | idem + brand.yaml |
| Atelier IA | prompts Claude prêts à coller (marque + garde-fous inclus), contrôleur de conformité local, générateur d'accroches | idem |
| Éditeur vidéo | montage 9:16 / 1:1 / 4:5 / 16:9 dans le navigateur (voir ci-dessous) | `editor.js` |
| Outils | pile d'outils : intégré / recommandé / à tester | idem |
| Plan 30 jours | quatre semaines à cocher | idem |

## Règle de travail
1. Modifier **`docs/studio/studio.json`** (français, relu par Jaouad), jamais `docs/bank/site/studio.json`.
2. `saga studio` valide (réserve : titre sans question, « Filme… », `a_verifier` ; références en https ; promesse de santé, unités non marocaines, marques, accroches en question, banque introuvable), fusionne la marque et écrit les données du site.
3. `pytest tests/test_studio.py` vérifie aussi que le site est synchronisé avec la source.

## IA : ce qui tourne et ce qui ne tourne pas
- **Pas d'API de texte payante.** Le texte est écrit par Claude dans la session (mode `session`). L'atelier génère le prompt complet (persona, interdits, format) à coller dans Claude, ou à ouvrir dans un nouvel onglet Claude.
- Le **contrôleur** fonctionne dans le navigateur avec les mêmes règles que `saga studio` (`ia.regles_controle`).
- Rien n'est envoyé à un serveur : fichiers et textes restent sur l'appareil.

## Éditeur vidéo
Importer plans (vidéo/image), voix, musique, sous-titres `.srt` (ceux de `saga`), couper (S), réordonner, vitesse, zoom lent, mots-clés géants (étiquette jaune), bandeau BROUILLON, mention « généré par IA », annuler/rétablir, sauvegarde du projet (`.json`, sans les médias), image de couverture, export MP4 (ou WebM selon le navigateur) par enregistrement en temps réel du canvas. Depuis la banque ou « Reels vie réelle », « Monter dans l'éditeur » crée un storyboard (un plan par ligne, mot-clé par scène) à remplir avec « Remplacer le média ».

Limites assumées : pas de transitions ni d'étalonnage avancés, pas de sous-titres automatiques (utiliser `saga` ou un outil dédié), l'export dure autant que la vidéo, Chrome ou Edge recommandés. Retirer le bandeau « BROUILLON » avant de publier ; vérifier les droits de la musique.

## À valider par Jaouad avant publication
Chaque post LinkedIn a un champ « À vérifier ». Les seuils d'acidité (huile) et la règle d'ordre des ingrédients sont à confirmer côté ONSSA. Les passages entre crochets (chiffres d'expérience, nombre de vidéos) sont à remplir avec des données réelles.

## Fondation (16 déc. 2026) : design, PWA, Worker
- **Design system** : `tokens.css` (clair par défaut, `[data-theme="dark"]`), palette bordeaux + safran sur crème. Aucune couleur hex en dur dans `app.css` / `shell.css` (test `tests/test_site_design.py`). Le safran ne sert jamais de texte (texte = `--gold-ink`). Contrastes AA vérifiés par test.
- **Icônes** : Lucide (ISC) en sprite `icons.svg`, liste dans `tools/icons/used.json`, régénération `cd tools/icons && npm install && node build.mjs`. Ni lettre ni emoji dans l'interface; logo et favicon = étiquette sous la loupe (`logo.svg`).
- **Polices** auto-hébergées (Inter, Source Serif 4, Noto Naskh Arabic) : `bash tools/fonts/fetch.sh`. Plus d'appel à Google Fonts.
- **Photos** Unsplash auto-hébergées, créditées dans `img/CREDITS.json` (`python3 tools/images/build.py`; bruts dans `tools/images/raw/`, ignorés par git). Photo `epices` marquée `review` (étiquettes de prix génériques lisibles); la photo du bandeau montre aussi une petite étiquette de prix, à remplacer si besoin.
- **PWA** : `manifest.webmanifest`, `sw.js`, icônes `pwa/` (`python3 tools/pwa/make_icons.py`).
- **Worker** (`worker/`) : `auth.js` (session HMAC, rôles `jaouad` / `operateur`, codes `JAOUAD_CODE` / `OPERATOR_CODE`, repli sur l'ancien `PASSWORD`), `state.js` + `schema.sql` (D1, table `kv`, suivi partagé), `handler.js` (connexion, `/api/me`, `/api/state/suivi`, statique). Tests : `cd worker && node --test test/*.test.js`. Module des fichiers : `python3 tools/build_files_module.py` (généré, ignoré par git).
- **Suivi partagé** : `SUIVI.set` écrit en local puis envoie au Worker s'il répond (`/api/me`); hors Worker, tout reste local.
- **Déployé le 16 déc. 2026** : `https://chef-jaouad-studio.hamzaelbouhali.workers.dev` (Worker `chef-jaouad-studio` + base D1 du même nom, compte Cloudflare du projet; aucune autre ressource du compte n'est touchée). Codes d'accès (opérateur, Jaouad) et `SESSION_SECRET` : secrets du Worker, jamais dans le dépôt. Test en direct : mauvais code 401, connexion des deux rôles, suivi partagé via D1, `/api/chat/budget` (`actif:false` tant qu'aucune clé IA n'est posée), `/api/chat` répond 503 en français.
- **Redéployer** : `CF_ACCOUNT_ID=… SESSION_SECRET=… OPERATOR_CODE=… JAOUAD_CODE=… python3 deploy/deploy_studio.py` (régénère `files.generated.js`, applique `schema.sql`, envoie les modules). Les secrets non fournis sont supprimés par un envoi complet : toujours repasser les clés IA déjà posées, ou les poser avec `wrangler secret put` après coup.
- **Activer l'assistant** : poser `OPENAI_API_KEY`, `MISTRAL_API_KEY`, `ANTHROPIC_API_KEY` (et au besoin `OPENAI_MODEL`, `MISTRAL_MODEL`, `CLAUDE_MODEL`) dans Cloudflare, Workers > chef-jaouad-studio > Settings > Variables and Secrets. Jamais dans le dépôt ni dans le chat.
- Plan et spec : `docs/superpowers/specs/2026-12-16-copilot-engine-design.md`, `docs/superpowers/plans/2026-12-16-studio-foundation.md`.

## Mode Jaouad (16 déc. 2026, étape 2)
Section `#aujourdhui` (français, mobile d'abord, barre d'onglets basse) : **Aujourd'hui** (la prochaine vidéo : `a_tourner` d'abord, puis vague, puis score; jamais un script `block`), **Je filme** (checklist du plan réel + conseils lumière/cadre, « C'est filmé » → `filme`), **Je lis** (téléprompteur arabe/darija à défilement, repère FR, vitesse, taille; bandeau « brouillon à reformuler »), **Je m'enregistre** (micro du navigateur, réécoute, téléchargement; rien n'est envoyé), **Je valide** (« Je valide » → `valide`; « À corriger » avec note obligatoire → `monte`). Seul le bouton de Jaouad écrit `valide`. Rôle `jaouad` (via `/api/me`) : navigation réduite (Aujourd'hui, Banque, Sources, Reels). Logique pure : `jaouad-logic.js` (tests `tests/js/`), interface : `jaouad.js` / `jaouad.css`. Plan : `docs/superpowers/plans/2026-12-16-mode-jaouad.md`.

## Assistant IA « Chef Copilote » (16 déc. 2026, étape 3)

Chat global du studio : bouton flottant (ordinateur), onglet central de la barre basse (mobile), raccourci Ctrl/Cmd + J, panneau latéral ou feuille plein écran. Il répond à partir de la banque, du suivi et des **sources enregistrées** ; sans source il écrit « aucune source enregistrée ».

**Code** : `worker/src/{lint,llm,prompts,budget,chat}.js` (route `/api/chat` dans `handler.js`) et `docs/bank/site/copilot.{js,css}`.

- **Routage** (révisé le 16 déc. : modèles bon marché d'abord, Claude Sonnet en secours) : `hooks, legende, reponse_commentaire, aujourdhui, post_linkedin, semaine, libre` → chaîne **GPT-6 Luna (OpenAI), puis Mistral, puis Claude Sonnet** (Terra écarté le 16 déc. sur décision de l'utilisateur). On passe au suivant si le fournisseur est en panne **ou** si la réponse enfreint encore le contrôle (santé, unités, marques) après une régénération; les essais de chaque fournisseur sont comptés dans le budget. `analyse_stats`, `veille` et toute question à affirmation factuelle (règlement, norme, ONSSA, %, étude, DLC…) → **Claude seul**, sans repli bon marché. Les sorties de `post_linkedin, semaine, libre, analyse_stats, veille` sont étiquetées « à vérifier » quel que soit le modèle. Secrets : `OPENAI_API_KEY`, `MISTRAL_API_KEY`, `ANTHROPIC_API_KEY`; modèles par défaut (`gpt-6-luna` à 0,10 / 0,50 $ par million de jetons, `mistral-small-latest`, `claude-sonnet-5-5`) remplaçables par `OPENAI_MODEL`, `MISTRAL_MODEL`, `CLAUDE_MODEL`. Pour GPT-6, le raisonnement est coupé (`reasoning_effort: none`) : textes courts, moins chers. Famille GPT-6 relevée sur developers.openai.com le 16 déc. 2026 : Luna, Terra 6.1, Sol 6.2 (2 / 10 $), Astra 6.3 (8 / 40 $); « Kuna » n'existe pas au catalogue.
- **Garde-fous serveur** : le contexte (persona, garde-fous, titres de la banque, suivi, sources de l'idée) est construit côté serveur ; chaque réponse est contrôlée par `lint.js` (promesses de santé, unités non marocaines, marques, accroche en question, 48 mots) avec **une régénération** automatique, puis signalée si elle reste fautive. `lint.js` est un port de `saga/studio.py::check_text` ; `tests/test_worker_lint_sync.py` vérifie l'accord sur 57 textes (dont les 50 scripts de la banque).
- **Brouillons seulement** : toute sortie porte `statut: "brouillon_ia"`. L'IA ne peut ni valider, ni publier : les actions proposées (`set_status`, `add_reserve`, `open_in_editor`, `open_source`) sont sur liste blanche, `set_status` refuse `valide` et `publie`, et chaque action attend un clic « Confirmer ». Commentaires et statistiques collés sont enveloppés dans `<donnees_citees>` (balise fermante neutralisée) et traités comme des données. Le texte du modèle est affiché en texte brut.
- **Budget** : 2 $/jour et 25 $/mois (table D1 `kv`, clés `budget:<jour>` / `budget:<mois>`), 12 requêtes/minute par rôle, message français au plafond. Les prix par million de jetons (`PRICES` dans `llm.js`) sont des estimations prudentes à ajuster à l'étape 5.
- **Réponse entière, pas de flux** : la réponse est contrôlée avant d'être montrée, donc le Worker la renvoie en un bloc et le navigateur l'affiche progressivement.
- **Rôle Jaouad** : seulement `libre`, `reponse_commentaire`, `legende`, `aujourdhui`, avec trois suggestions simples.
- **Sans clé** : `/api/chat` répond 503 « L'assistant n'est pas encore activé… » et le panneau affiche un bandeau. **À l'étape 5, sur « go » explicite** : secrets du Worker (`SESSION_SECRET`, `OPERATOR_CODE`, `JAOUAD_CODE`, clés du fournisseur), création de la base D1, `wrangler deploy`.

## Statistiques, commentaires, veille et cartes WhatsApp (16 déc. 2026, étape 4 et ajouts)

Quatre fonctions du site (`docs/bank/site/`), toutes sans nouvelle clé :

- **Statistiques** (`analytics-logic.js`, `analytics.js`) : import CSV TikTok Studio / Instagram / YouTube (alias de colonnes français et anglais, séparateurs `,` `;` tabulation). Appariement à une idée par `#numéro` dans le titre, sinon par titre très proche (jamais en cas d'ambiguïté). Calculs en code : taux de partage, d'enregistrement, d'engagement et de rétention **pondérés** par les vues, par série et par « peur », 20 % du haut et du bas. **Moins de 8 publications** (au total ou dans un groupe) : « pas assez de données », aucune conclusion. Le copilote (`analyse_stats`) ne reçoit que le tableau calculé. Les données restent dans le navigateur (localStorage `studio.analytics`) ; les tendances en D1 prévues par la spec ne sont pas faites.
- **Commentaires** (`commentaires-logic.js`, `commentaires.js`, visible aussi pour Jaouad) : tri local en question / remerciement / critique / spam / autre (français, darija latin, arabe), regroupement des questions qui reviennent (« ajouter à la réserve »), brouillon de réponse par le copilote (`reponse_commentaire`). Rien n'est publié.
- **Veille** (`veille.js`, données `veille` de `docs/studio/studio.json`, validées par `saga studio`) : calendrier saisonnier (Ramadan, Aïd, chaleur, rentrée ; **dates estimées, à confirmer**), alerte à traiter en 24-48 h (un lien officiel https est obligatoire, tâche `veille` réservée à l'opérateur, catégorie de produit jamais marque), sources officielles à lire (liens vérifiés le 16 déc. 2026). La lecture automatique des sites viendra avec le déploiement (étape 5) : aujourd'hui on colle le texte.
- **Cartes WhatsApp** (`cartes-logic.js`, `cartes.js`, bouton dans chaque fiche de la Banque) : image 1080 × 1080 (fait clé, source, nom de Jaouad), couleurs lues dans `tokens.css`. **Refusée sans source https utilisable** (les liens de redirection `vertexaisearch` ne comptent pas : aujourd’hui 24 scripts sur 50 ont une carte possible, 26 attendent une source) et si le texte enfreint les règles de contrôle. Partage natif sur téléphone (`navigator.share` avec fichier), sinon téléchargement.

## Réserve classée par mots-clés (16 déc. 2026)

- **430 idées** dans `idees_reserve` (30 d'origine + 2 lots de 100 + 1 lot de 200 ajoutés le 16 déc.; le lot de 200, rs-231 à rs-430, ajoute un champ `accroche` : accroche proposée, jamais une question), chacune avec `categorie` (une des 14 de `categories_reserve`) et 2 à 6 `mots_cles`. Les 50 scripts de la banque sont classés dans `classement_banque` (rang -> catégorie), donc le même filtre marche sur les deux vues.
- **14 catégories** : épices et aromates ; huiles et matières grasses ; viandes et volailles ; poissons et fruits de mer ; lait, œufs et fromages ; pain, céréales et légumineuses ; fruits et légumes ; sucre, miel et pâtisserie ; boissons, thé et eau ; conserves et épicerie ; Ramadan et fêtes ; hygiène, froid et matériel ; étiquettes et réglementation ; budget et anti-gaspillage.
- **Dans l'onglet Banque** : filtre « Toutes les catégories », rangée de pastilles cliquables avec le nombre d'idées par catégorie, mots-clés cliquables sur chaque fiche (un clic lance la recherche). `saga studio` valide (catégorie connue, mots-clés présents, pas de doublon de titre dans le test) et écrit `docs/bank/reserve_par_categorie.md`.
- **Règles gardées** : aucune affirmation chiffrée ni sanitaire dans un titre (tout est dans « À vérifier », à sourcer avant d'écrire); plan réel « Filme… » obligatoire; pas de marque, pas de question dans le titre.

## Aide, manuel et Fabrique (18 déc. 2026)

- **Menu regroupé** (16 pages) : Au quotidien (Aujourd'hui, Banque, Commentaires), Créer (Fabrique, Reels vie réelle, LinkedIn, Podcast, Éditeur vidéo), Piloter (Statistiques, Veille, Sources, Plan 30 jours), Réglages (Marque, Atelier de prompts, Outils, Aide et manuel). Jaouad voit Aujourd'hui, Banque, Commentaires, Fabrique, Reels, Sources, Aide. Barre basse mobile : Aujourd'hui, Banque, Copilote, Fabrique, Menu.
- **Aide par page** (`guide.js`, `guide.css`) : bandeau « à quoi sert cette page » + bouton Aide qui ouvre un panneau (pas à pas, astuces, à éviter) ; astuce de première visite (mémorisée par page, `studio.aide.vu.<page>`). Contenu : clé `aide` de `docs/studio/studio.json` (français, tutoiement), validée par `saga studio` (`saga/studio.py` : `SECTION_IDS`, `validate_aide`, `manuel_markdown`).
- **Manuel** : section « Aide et manuel » (`aide.js` : démarrer en 3 minutes, journée type, une fiche par page selon le rôle, glossaire, FAQ, « Ce que l'IA ne fait jamais », recherche, impression) et `docs/MANUEL_JAOUAD.md` (généré par `saga studio`, ne pas éditer à la main). Carte « Premiers pas » sur Aujourd'hui (masquable).
- **Banque simplifiée** : recherche, catégorie et statut visibles ; série, risque, période, vague, peur et tri dans « Plus de filtres et tri » ; la note « À lire d'abord » est repliable. Chaque fiche a « Créer le dossier de tournage » (vers la Fabrique) et « Carte WhatsApp ».
- **Fabrique** (`fabrique.js`, côté serveur `worker/src/agent*.js`) : complément du chat. Une recette = un artefact complet, fabriqué étape par étape (lecture → rédaction → contrôle des règles → révision ≤ 2 → assemblage) ; le navigateur pilote chaque étape (`POST /api/agent/runs/:id/step`). Recettes : `dossier_tournage` et `pack_publication` (tous), `plan_semaine` (tous), `carrousel_linkedin` (opérateur). Routes : `GET /api/agent/recipes`, `POST|GET /api/agent/runs`, `GET|DELETE /api/agent/runs/:id`, `POST /api/agent/runs/:id/step`. Les fiches sont rangées dans D1 (`agent:<id>`, 30 par rôle, visibles seulement par leur auteur). Mêmes garde-fous que le chat : budget 2 $/jour et 25 $/mois, chaîne Luna → Mistral → Claude, `lintText`, aucun lien écrit par le modèle (les sources viennent de la banque), sorties `brouillon_ia` « à vérifier », l'IA ne valide ni ne publie. Les textes saisis sont cités comme données, jamais comme consignes.
- **Déploiement** : tout cela exige un nouveau déploiement du Worker, sur « go » explicite (voir règles).

## Identité « grande maison » (18 déc. 2026)
- **Palette** : ivoire `#FAF7F2`, bordeaux `#7B1E3A`, rail bordeaux nuit (`--rail`), laiton (`--brass` pour les filets, `--brass-lt` pour texte et boutons sur le rail). Paires de contraste AA ajoutées dans `tests/test_site_design.py`.
- **Typographie** : Bodoni Moda (titres, rangs, chiffres du tableau de bord), Inter (interface), Source Serif 4 (chapôs), Noto Naskh (arabe).
- **Structure** : rail latéral plein hauteur avec marque en khatam; titre de page + filet laiton orné; Banque en carte de menu (lignes à filets, pas de cartes arrondies); bandeau de chiffres cliquables; « Aujourd'hui » de Jaouad = grande carte photo « service de ce soir ».
- **Fichiers** : `premium.css` (surcouche, aucun hex), `tokens.css` (jetons), `img/laiton-*.webp` (Unsplash, Adhitya Sibikumar, crédité), page de connexion dans `worker/src/handler.js`.
- Service worker en `studio-v8`.
- **Vocabulaire « maison de cuisine »** (revue du chef, 19 déc. 2026) : groupes du menu Le service / La cuisine / La salle / La maison; Commentaires = « Retours de salle », Veille = « Marché du jour », Fabrique = « Mise en place », Copilote = « Sous-chef ». Les identifiants techniques (`commentaires`, `veille`, `fabrique`, `/api/chat`) ne changent pas; le manuel (`docs/studio/studio.json` → `aide`) utilise les nouveaux noms.

## Base de tous les scripts

`saga db` réunit dans une seule base les scripts vidéo, les reels vie réelle, les épisodes de podcast, les posts et carrousels LinkedIn, et la réserve d’idées.

| Fichier | Rôle |
|---|---|
| `docs/bank/site/base.json`, `base.csv` | sous-onglet « Tous les scripts » de la Banque (recherche, filtres, export tableur) |
| `docs/bank/base/scripts.sql` | schéma et données : `sqlite3 scripts.db < scripts.sql` |
| `output/scripts.db` | la base SQLite (`saga db miel` pour chercher) |

Tables : `scripts`, `lines`, `claims`, `sources`, `ideas`, `keywords`, `search` (plein texte, sans accents). Identifiants : `V001` vidéo, `R001` reel, `P001` podcast, `L001` post, `C001` carrousel, `rs-…` idée de la réserve.
Le suivi de production (tourné, monté, publié) n’est pas dans cette base. Les fichiers JSON restent la source : après toute modification, relancer `saga db`. Le chargement dans Cloudflare D1 efface puis recrée ces seules tables ; il n’est pas fait sans « go » explicite.
