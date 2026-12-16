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
- **Rien n'est déployé** : le déploiement (D1, secrets, `wrangler`) n'a lieu que sur « go » explicite de l'utilisateur (étape 5 du plan). Le bundle `deploy/` embarque maintenant tout le site.
- Plan et spec : `docs/superpowers/specs/2026-12-16-copilot-engine-design.md`, `docs/superpowers/plans/2026-12-16-studio-foundation.md`.

## Mode Jaouad (16 déc. 2026, étape 2)
Section `#aujourdhui` (français, mobile d'abord, barre d'onglets basse) : **Aujourd'hui** (la prochaine vidéo : `a_tourner` d'abord, puis vague, puis score; jamais un script `block`), **Je filme** (checklist du plan réel + conseils lumière/cadre, « C'est filmé » → `filme`), **Je lis** (téléprompteur arabe/darija à défilement, repère FR, vitesse, taille; bandeau « brouillon à reformuler »), **Je m'enregistre** (micro du navigateur, réécoute, téléchargement; rien n'est envoyé), **Je valide** (« Je valide » → `valide`; « À corriger » avec note obligatoire → `monte`). Seul le bouton de Jaouad écrit `valide`. Rôle `jaouad` (via `/api/me`) : navigation réduite (Aujourd'hui, Banque, Sources, Reels). Logique pure : `jaouad-logic.js` (tests `tests/js/`), interface : `jaouad.js` / `jaouad.css`. Plan : `docs/superpowers/plans/2026-12-16-mode-jaouad.md`.
