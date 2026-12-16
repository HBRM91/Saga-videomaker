# Studio Chef Jaouad : moteur et copilote (spec de design)

Date : 16 déc. 2026. Statut : **à relire** (aucun code d'implémentation écrit). Révision 2 : ajout du § 14, barre de qualité design et UX « niveau application Claude ». Révision 3 : § 15 (identité visuelle propre, icônes sans lettres, photos libres de droits, assistant IA présent partout).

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

## 14. Barre de qualité design et UX (« niveau application Claude »)

### 14.1 Audit de l'existant (16 déc. 2026, captures Playwright)
Constats sur le site actuel, à corriger dans l'étape « Fondation » :
- **Navigation** : 10 onglets dans une barre horizontale qui défile ; elle ne tient plus à 12 onglets et cache les fonctions. Le bandeau bordeaux plein est lourd.
- **Aucune interaction d'IA conversationnelle** : l'Atelier montre un prompt brut dans un `textarea` à copier-coller ; c'est un outil de développeur, pas un copilote.
- **Accessibilité** : un seul attribut ARIA dans tout le site, aucun style `:focus-visible`, pas de landmarks, pas de `prefers-reduced-motion`. Les boutons-icônes sont des emojis (rendu différent selon l'appareil).
- **Aucun retour visuel** : pas de transitions, pas de squelettes de chargement, pas de toasts (la copie d'un texte change juste le libellé du bouton), pas d'état vide pensé (éditeur : grand rectangle noir sans guidage).
- **Pas de thème sombre**, police `Inter` déclarée mais non chargée (repli système), pas d'installation sur l'écran d'accueil, pas de hors-ligne.
- **Arabe/darija** : affiché mais sans composition dédiée (direction, police, interlignage).

### 14.2 Principes (ce qui rend l'application Claude agréable)
1. **Calme** : une colonne lisible (≈ 70 caractères), beaucoup de blanc, une seule couleur d'accent, aucun bruit. Le contenu passe avant le décor.
2. **Conversation au centre** : le copilote est la porte d'entrée, pas un onglet de plus. Zone de saisie fixe en bas, réponses en flux mot à mot, actions au survol (copier, régénérer, modifier, utiliser dans le script).
3. **Panneau latéral « brouillon »** (équivalent des artefacts) : un post, un script ou une légende générés s'ouvrent à côté du chat, éditables, avec le contrôle de conformité en direct et le bouton « Envoyer dans la Banque / l'éditeur ».
4. **Sources visibles** : chaque fait cite une pastille de source cliquable (de l'onglet Sources) ; sans source, la pastille dit « aucune source enregistrée ».
5. **Rapidité ressentie** : première réponse visible en moins d'une seconde (flux), squelettes, mises à jour optimistes du suivi, aucun écran blanc.
6. **Clavier d'abord** : palette de commandes `Ctrl/Cmd+K` (aller à une idée, lancer une tâche, ouvrir une source), `/` pour les tâches du copilote, `?` pour l'aide des raccourcis.
7. **Honnêteté d'interface** : toujours dire ce qui est brouillon IA, ce qui est vérifié, ce qui est validé par Jaouad ; erreurs en français clair avec une action (« Réessayer », « Copier le prompt »).

### 14.3 Système de design
- **Jetons** (variables CSS) : couleurs sémantiques (surface, texte, bordure, accent, ok/attention/erreur) en **clair et sombre** (`prefers-color-scheme` + commutateur), échelle d'espacement 4/8, rayons, ombres douces, durées 120/200 ms.
- **Typographie** : famille sans-serif auto-hébergée (Inter variable, `font-display: swap`) pour l'interface ; une serif éditoriale pour les titres et le texte long (approche « page de livre » du copilote) ; **police arabe dédiée** (Noto Naskh Arabic ou Cairo) avec `dir="rtl"` et interlignage 1,8 pour le darija.
- **Icônes** : un seul jeu d'icônes SVG en ligne (trait 1,5 px), plus d'emojis comme icônes.
- **Composants** : navigation latérale repliable (bureau) et barre d'onglets du bas à 5 entrées (téléphone) ; carte, étiquette, bouton (primaire, secondaire, fantôme), champ, menu, boîte de dialogue, toast, squelette, état vide avec suggestions cliquables, message de chat, pastille de source, panneau brouillon.
- **Mode Jaouad** : même système, échelle plus grande (texte ≥ 18 px, zones tactiles ≥ 48 px), un seul bouton primaire par écran, aucun jargon, retour haptique et sonore doux sur « c'est fait » quand l'appareil le permet.
- **Mouvement** : transitions discrètes ; tout est désactivé sous `prefers-reduced-motion`.

### 14.4 Application installable et hors ligne
PWA : manifeste, icône, `display: standalone`, service worker qui met en cache le site et les données de la Banque ; l'état modifié hors ligne est mis en file et rejoué à la reconnexion ; pastille « hors ligne » visible. Jaouad ajoute le site à l'écran d'accueil et l'ouvre comme une application.

### 14.5 Critères d'acceptation vérifiables
- Lighthouse (mobile) : **Accessibilité ≥ 95, Bonnes pratiques ≥ 95, Performance ≥ 90**, PWA installable.
- Contraste WCAG AA partout, clair et sombre ; navigation complète au clavier ; focus toujours visible ; lecteurs d'écran : landmarks, `aria-live` pour le flux du chat, étiquettes sur chaque bouton-icône.
- Capture Playwright à 390 px et 1280 px de chaque écran, en clair et sombre, sans débordement horizontal ni texte tronqué.
- Premier octet du flux du copilote affiché en moins d'une seconde (mesuré avec un modèle simulé), aucun décalage de mise en page visible (CLS < 0,05).
- Chaque état vide, chargement, erreur et plafond atteint a un écran conçu (liste dans le plan d'implémentation).
- Rendu arabe vérifié visuellement (RTL, ligatures, chiffres) sur les scripts de la banque.

### 14.5 bis Ordre de livraison ajusté
L'étape 1 « Fondation » inclut désormais le système de design, la nouvelle navigation et la PWA ; les écrans existants (Banque, Sources, etc.) sont migrés dessus avant d'ajouter le copilote. Ainsi le copilote naît dans le bon cadre, et aucun écran ne reste à l'ancien style.

### 14.6 Hors périmètre design v1
Illustrations sur mesure, animations de marque, thèmes multiples au-delà de clair/sombre, version arabe de l'interface (l'interface reste en français ; seul le contenu darija est en arabe).

## 15. Exigences ajoutées par l'utilisateur (révision 3)
Demande du 16 déc. 2026 : site **propre comme l'application Claude**, couleurs, icônes et images de haut niveau issues de sources libres (type Unsplash), **aucune icône faite d'une lettre**, et **un assistant IA conversationnel**.

### 15.1 Aucune icône-lettre
- Inventaire à corriger : le logo « J » (en-tête) et l'icône « in » de l'onglet LinkedIn. Aucune pastille, aucun monogramme, aucune lettre comme symbole nulle part (y compris favicon et icône d'application PWA).
- **Marque** : un symbole graphique propre à Jaouad (une étiquette alimentaire stylisée avec une loupe ou une cuillère, en SVG), dessiné une fois, utilisé pour le logo, le favicon et l'icône PWA. Le nom « Chef Jaouad » s'écrit en toutes lettres à côté, jamais à la place.
- **Icônes d'interface** : jeu unique **Lucide** (licence ISC, libre), servi en sprite SVG auto-hébergé, trait 1,5 px, couleur héritée du texte. Correspondances : Banque = `lightbulb`, Sources = `library`, LinkedIn = `briefcase` (pas le logo de marque), Reels = `clapperboard`, Podcast = `mic`, Marque = `palette`, Assistant = `sparkles`, Éditeur = `scissors`, Outils = `wrench`, Plan = `calendar-days`, Aujourd'hui = `sun`.
- Test automatisé : un contrôle Playwright échoue si un élément d'icône contient du texte alphabétique ou un emoji.

### 15.2 Palette (propre, chaude, comme l'application Claude)
Base neutre chaude et accent unique, tirés de la marque existante pour rester cohérents :
- Clair : fond crème `#FAF7F2`, surface `#FFFFFF`, texte encre `#1F2328`, secondaire `#6B7280`, bordure `#E7E1D6`.
- Accent : **bordeaux `#7B1E3A`** (boutons principaux, liens, focus) ; **or safran `#C8962B`** réservé aux petits repères (numéros, étoile du statut, accents de marque) ; vert `#1F7A4D` = validé, ambre = à vérifier, rouge = erreur.
- Sombre : fond `#16120F`, surface `#1F1A16`, texte `#F3EEE7`, accent éclairci `#D4728F`, bordures `#2E2722` ; contrastes AA vérifiés par script.
- L'en-tête bordeaux plein disparaît : en-tête blanc cassé, bordeaux seulement pour l'accent. Un seul bouton primaire par écran.
- **Décision utilisateur (16 déc.)** : direction **bordeaux + safran sur crème**, avec thème sombre brun chaud. Valeurs finales confirmées sur maquette avant le plan ; pas de variante sauge.

### 15.3 Images libres de droits
- **Source** : Unsplash (licence Unsplash : usage gratuit, sans attribution obligatoire) via le connecteur déjà disponible, plus Pexels en secours. **Téléchargées et auto-hébergées** (pas de lien direct), redimensionnées en AVIF/WebP à 3 tailles, `loading="lazy"`, avec dimensions fixes (pas de saut de mise en page) et **légende de crédit** (photographe + lien) dans un fichier `docs/bank/site/img/CREDITS.json` affiché dans la page « À propos ».
- **Usage permis** : ambiance et illustration (en-têtes de section, états vides, cartes de réserve, écran d'accueil de Jaouad) : épices en vrac, marchés, mains qui cuisinent, étagères de supermarché **sans marque lisible**.
- **Règles de marque conservées** : une photo du site n'est **jamais une preuve** (la preuve reste l'étiquette réelle ou la source officielle) ; aucune photo avec logo, marque ou texte d'emballage lisible ; aucune personne identifiable présentée comme Jaouad ; pas de photo de produit réel utilisée comme « plan » d'une vidéo (le plan reste filmé par Jaouad ou généré générique).
- Un test refuse l'intégration d'une image absente de `CREDITS.json`, et un contrôle visuel vérifie l'absence de marque lisible (revue manuelle lors de la sélection).
- Budget : ≤ 600 Ko d'images au premier écran, WebP/AVIF, aucune image bloquante.

### 15.4 Assistant IA conversationnel (« Chef Copilote »)
Remplace l'idée d'un simple onglet : l'assistant est **présent sur tous les écrans**.
- **Accès** : un bouton flottant (icône `sparkles`) en bas à droite sur ordinateur, et un onglet central de la barre du bas sur téléphone ; raccourci `Ctrl/Cmd+J`. Il s'ouvre en **panneau latéral** (ordinateur) ou **feuille plein écran** (téléphone) sans quitter la page.
- **Conscient du contexte** : il sait sur quel écran on est et quelle idée est ouverte (« sur cette idée : propose 3 accroches »). Une pastille indique le contexte, retirable en un clic.
- **Capacités v1** : répondre en français dans la voix de Jaouad ; proposer accroches, légendes, posts LinkedIn, réponses aux commentaires ; lire et expliquer le suivi et les sources ; préparer « la semaine » ; analyser les stats importées ; lancer des **actions** avec confirmation (« passer l'idée 12 à *à tourner* », « ajouter à la Réserve », « ouvrir dans l'éditeur »), jamais de validation ni de publication.
- **Mode Jaouad** : une version simplifiée : grosses suggestions touchables (« Que filmer aujourd'hui ? », « Aide-moi à dire ce texte plus simplement », « Réponds à ce commentaire »), entrée vocale (dictée du navigateur) en option.
- **Interface** : fil de discussion, saisie fixe en bas, flux mot à mot, pastilles de sources, boutons copier / régénérer / modifier / envoyer au panneau brouillon, suggestions de départ cliquables dans l'état vide, historique par conversation (D1), nouvelle conversation, indicateur du plafond restant.
- **Sûreté** : tout § 8 et § 9 s'applique (lint serveur, brouillons jamais validés, aucune source inventée, plafonds). Les actions passent par une liste blanche d'outils (`set_status`, `add_reserve`, `open_in_editor`, `open_source`) avec confirmation de l'utilisateur ; aucune action n'écrit un script ou un fait validé.

### 15.5 Ajustements aux sections précédentes
- § 6 : les onglets Copilote et Analytics deviennent : **l'assistant (global)** et **Analytics** (page dédiée).
- § 12 : l'étape 1 « Fondation » ajoute l'identité visuelle (symbole, palette, icônes Lucide, photos sélectionnées et créditées) ; l'étape 3 devient « Assistant IA ».
- § 14.3 : « police arabe dédiée » et « icônes SVG » s'appliquent ; les emojis sont retirés de toute l'interface.

## 16. Maquettes validées (16 déc. 2026)
Maquettes jetables envoyées à l'utilisateur et validées (« continue ») : ordinateur clair et sombre (barre latérale Lucide, en-tête photo, cartes sobres, assistant « Chef Copilote » en panneau latéral avec contexte, brouillon IA, pastilles de source, suggestions, budget), téléphone en mode Jaouad (Aujourd'hui, Copilote au centre de la barre du bas, feuille d'assistant avec grosses suggestions et dictée, téléprompteur avec darija en RTL). Symbole de marque : étiquette alimentaire avec loupe (remplace le « J »). Réserve : la photo d'épices de supermarché marocain montre des étiquettes de prix génériques ; à remplacer par une photo sans texte lisible si l'utilisateur le demande.
