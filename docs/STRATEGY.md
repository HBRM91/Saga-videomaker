# Strategy: from 761 followers to a known name in Moroccan food

Written 2 Dec 2026 from the TikTok profile screenshot and the three videos you sent. Where something is a
**hypothesis**, it says so; confirm it in TikTok Studio -> Analytics before betting a month on it.

## 1. What the account looks like today (evidence)

| Observation (from your files) | Why it probably holds growth back |
|---|---|
| 9 visible videos, 6 of them at **22-251 views**; 761 followers, 272 likes | TikTok shows a new video to a small test audience first. If that audience watches to the end and saves/shares, it widens. These numbers say the test audiences are not reacting. |
| Topics are scattered: chocolate, orange juice, honey, soup container, saffron, "my 6 jobs", personal talking-head | No repeatable promise. Nobody can answer "why should I follow this account?" |
| "6 métiers" video is narrated in **Modern Standard Arabic (fusha)**, 56 s, slow cinematic montage ("L'ATHLÈTE 2/6") | Fusha sounds like a news bulletin to a Moroccan ear. Slow intro + long runtime = weak retention (hypothesis: check the retention graph). |
| The chocolate video is **French voice + Arabic subtitles**; the saffron outro is French | The language of the audio, the subtitles and the target audience do not line up, so the algorithm cannot tell whom to show it to. |
| Arabic subtitles are small and sit on the bottom edge, under TikTok's own username/description overlay | Often unreadable on a phone. Captions drive retention on muted viewing. |
| Bio: "Chef & Expert Agro-Industrie Ma Valorisation du Terroir" | Unclear promise, broken phrase. Jargon the viewer does not search for. |
| Following **1,141** vs followers **761** | Follow-for-follow tactics fill the account with people who never watch; hypothesis: this lowers the "completion" signal TikTok sees. Stop it. |
| Your best hook is in the chocolate video: "70 % de cacao, je ne le regarde même plus" | **This is the formula to scale**: a pro's contrarian rule of thumb + one concrete gesture + a signature line ("c'est mes réflexes courses"). |

The good news: the *raw material is strong*. A real chef with agro-industry/food-safety expertise is exactly what
Moroccan audiences lack on short video, where food content is mostly recipes or unverified "health tips".

## 2. The one idea: own "the chef who tells you what to check before you buy / eat"

**الشيف اللي كيقرا ليك الإتيكيت / Le chef qui lit l'étiquette à ta place.**

Why this niche wins for Jaouad specifically:
- **Credibility moat.** Normal creators cannot credibly explain labels, HACCP, shelf-life, food cost. He can; an AI avatar makes that knowledge *presentable* without him being on camera.
- **Built-in demand in Morocco.** Fear of fraud (saffron, honey, olive oil, argan), rising prices, and food-safety habits (e.g. washing raw chicken) are things people discuss, share in family WhatsApp groups and *search*.
- **Naturally serial.** Each product/habit is a new episode of the same promise, so every video recruits followers for the next one.
- **Ethical edge.** Honest tests ("this is an indicator, not a lab analysis") build trust that sensationalist "fake food" channels burn. This is hard-coded into the script prompts and the fact-check step.

## 3. Content system: 6 series, 1 promise

| Series (FR / Darija) | Share | Promise | Risk |
|---|---|---|---|
| **Le Test du Chef** / اختبار الشيف | 3 of 7 | A 10-second home test to choose better (saffron, honey, oil, chocolate...), with its honest limit. | medium |
| **Mes réflexes courses** / ريفلاكس السوق | 2 | Read a label in 5 seconds. | low |
| **Vrai ou Faux** / صحيح ولا غلط؟ | 2 | Verdict on a widespread kitchen belief. | **high** (human review mandatory) |
| **Dans la cuisine d'un chef** / كواليس المطبخ | 1 | What customers never see (hygiene, food cost 30%, brigade). Your "6 métiers" idea, shortened. | low |
| **Terroir du Maroc** / خيرات بلادنا | 1 | Origin and how to buy a regional product well. Fits his "valorisation du terroir" positioning. | medium |
| **Recette express + secret de chef** | 1 | Everyday recipe + ONE pro gesture. Recipes are what the algorithm already understands, so it widens the audience. | low |

Weekly rhythm (editable in `config/series.yaml`): Mon Test, Tue Réflexes, Wed Vrai/Faux, Thu Terroir, Fri Recette, Sat Test, Sun Coulisses.

## 4. Language, voice and subtitles

1. **Primary: spoken Darija**, captions in Arabic script, 1-3 French keywords on screen (as in your best videos). Not fusha.
2. **Voice: Jaouad's own.** Synthetic voices were tested (ElevenLabs v3, Gemini TTS) and judged not good enough; Kling's native voice cannot speak Darija (it answers in English) and is never the same person. A real voice carries credibility, accent and humour, and it is the one thing that cannot be copied. He does not need to be on camera: ~2 minutes per script with the teleprompter page; the avatar is lip-synced to his audio.
3. **French for the diaspora:** best is Jaouad recording the French version too (he already speaks it in your videos). Otherwise ship the Darija video with French subtitles (see below). AI dubbing of his voice into other languages is a later option and needs his written consent.
4. **Subtitles: one clean master, languages on top.** Burned-in captions are right for TikTok/Reels (muted viewing, styling controls retention) but a burned-in language locks the file to one audience. So the pipeline keeps the caption data language-neutral: `final.mp4` (burned, speech language), `final_clean.mp4` + `subtitles/<lang>.srt` for **YouTube**, which has native multi-language subtitle tracks and title/description translation (best place for "one video, many languages"), and `final_<lang>.mp4` when you want a burned-in version for a language-specific account. My view on TikTok/Instagram: do not depend on their auto-captions for Darija (quality is unreliable and styling is not controllable) and keep each language on its own account so the algorithm learns one audience per account. Verify current in-app caption/translation features before relying on them; they change often.
5. Keep **one signature voice** forever (consistency is brand).

## 5. Format rules baked into the pipeline (retention)

- **Hook in the first 2 s**, readable with the sound off (title card + first caption). Scene 1 is always the avatar speaking it.
- **25-40 s**. One promise, one demonstration, payoff before 70 % of the runtime, ends on a **question** (comments are the strongest growth signal you control).
- **A visual change every 3-5 s** (avatar <= 40 % of the video, the rest b-roll that literally illustrates the sentence).
- **Captions**: 2-3 words at a time, the spoken word highlighted, at ~60 % of the frame height, outside the platform UI zones.
- **Honest limits**: every home test states what it cannot prove, and gives the reliable signal (label, origin, lot, official label, price logic).
- **Clean file**: 1080x1920, H.264, -14 LUFS, no watermark. (Re-uploading a TikTok-watermarked video to Reels/Shorts gets down-ranked: your three sample files had the TikTok watermark baked in.)

## 6. Posting cadence and the first 30 days

- **Weeks 1-4: 7 videos/week** (1/day) to give the algorithm enough samples; then settle at 5/week.
- **Times (Africa/Casablanca)**: start with 12:30, 19:30, 21:30 and let `saga learn` tell you which wins. Treat these as hypotheses.
- Cross-post the *same* file to TikTok, Reels and Shorts (cover + caption differ; the pack does it).
- **Engagement routine, 10 min per post**: answer the first 10 comments within the hour with a question back; pin a comment; copy follower questions into `data/inbox.txt`, which the idea engine prioritises (this is the cheapest way to make people feel heard, and it feeds the next videos).
- **Profile fix list (do once):**
  - Bio (FR): `Chef pro & expert normes agro-alimentaires. Je lis l'étiquette à ta place 👨‍🍳` / (Darija): `شيف محترف · كنقرا ليك الإتيكيت قبل ما تشري`.
  - Pin 3 videos: best Test du Chef, best Réflexes courses, best Vrai/Faux.
  - Profile picture = the same burgundy-jacket avatar as in every video (today it is a black jacket).
  - Stop follow-for-follow; slowly unfollow accounts that never engage. No follower/engagement purchases.

## 7. Seasonal plan (food-safety expert = evergreen + calendar)

- **Now to January:** new-harvest olive oil, oranges/clementines, winter honey and thyme, saffron (Taliouine harvest Oct-Nov), soups.
- **Ramadan ~8 Feb to ~9 Mar 2027** (moon-sighting dependent): the biggest food-attention window in Morocco. **Start the queue in mid-January**: dates, honey, chebakia/sellou, stocking up, fridge/freezer rules, food waste, iftar safety. Aim for 20 videos ready before it starts.
- **Aïd al-Adha ~16 May 2027:** meat hygiene, storage, thawing, the fridge (high-impact food-safety content only a pro can credibly do).
- **Summer:** food safety in heat, weddings, picnics, cold chain. **August:** MRE (diaspora) bringing products home: authenticity.

## 8. How to know it works: decision rules

These are **starting heuristics**, not official TikTok thresholds. Export analytics weekly -> `saga learn export.csv`.

| After... | Look at | Rule |
|---|---|---|
| 10 videos | median views per series | Keep a series if its median is >= 2x the account's previous average (~120 views); otherwise change the *hook*, not the topic, first. |
| every video | completion rate, saves + shares per view | Saves/shares are the best predictor of reach in this niche; copy the hook pattern of the top 20 %. |
| 4 weeks | followers gained per 1,000 views | Low = people like the video but not the promise: fix bio/pins/series naming. |
| 8-12 weeks | share of views from "For You" vs "Search" | Rising Search share = the keyword-first captions work. |

Change **one variable per week** (hook style, length, language, posting time). `saga learn` proposes the next experiments.

## 9. Honest expectations

Short-video growth is nonlinear and platform-controlled; nobody can promise a number. What is controllable: volume (solved by this pipeline), consistency of promise (the series), quality of the first 2 seconds (hooks + captions), and trust (accuracy). Plan a **90-day** run before judging; expect the first breakout to be a single video, after which the series pays it forward.

## 10. Risks to manage

- **AI-avatar disclosure** is mandatory on all three platforms and also protects the brand (see `COMPLIANCE.md`). Mitigation for audience trust: keep the avatar short, put the *real chef's expertise* in the bio, and occasionally show his real hands/kitchen footage (`assets/broll/`).
- **Accuracy.** One wrong health claim can end the channel's credibility. The pipeline runs an independent fact-check of *every* scene and `vrai_faux` always needs human sign-off. See the poultry example in the README.
- **Platform dependency.** Collect an email/WhatsApp channel from day 30 (link in bio) so the audience is not only rented.

## 11. Mise à jour du 5 déc. 2026 : premières données YouTube Shorts -> passage au format sans avatar

**Source** : export « Statistiques sur les vidéos » de YouTube Studio (PDF envoyé par Hamza, 5 pages, vidéo non nommée ; je pars de
l'hypothèse que c'est la vidéo exemple « Saumon fumé » de 21,5 s publiée le 4 déc. vers 15 h 30). **1 seule vidéo, ~9 h de recul** : ce sont
des indices, pas des preuves.

### 11.1 Ce que disent les chiffres

| Mesure (depuis la publication) | Valeur | Lecture |
|---|---|---|
| Visionnements | **892** (YouTube l'étiquette « performances habituelles » pour la chaîne) | Bon signe d'être distribué, mais pas une vidéo virale. |
| Visionnements volontaires | 463 (≈ 52 %) | La moitié des vues sont des gens qui choisissent de rester. |
| Interactions des spectateurs (flux Shorts) | **57,4 % restent, 42,6 % passent** | Presque 4 personnes sur 10 partent dans les premières secondes : **le levier n° 1 est l'accroche** (plan 1 + mot-clé géant). |
| Durée moyenne de visionnement | **0:13** sur 21,5 s (≈ 61 %) | Ceux qui restent regardent l'essentiel : un format court tient bien. Rester ≤ 25 s. |
| J'aime / partages / abonnés | 14 (1,6 %) / 4 (0,45 %) / **+3** (0,34 %) | Faible conversion en abonnés : la signature « abonne-toi pour d'autres réflexes » + une promesse de série claire doivent travailler. |
| Source du trafic | **95,2 % flux Shorts**, 1,7 % recherche, 1,8 % pages de chaîne | Tout vient de l'algorithme : titre/mots-clés pèsent peu pour l'instant, **l'accroche et la rétention décident**. |
| Abonnés vs non-abonnés (durée de visionnement) | 0 % / **100 %** | On ne touche que des nouveaux : bon pour croître, aucun noyau fidèle encore. |
| Appareils (durée de visionnement) | téléphone 74,2 %, **téléviseur 14,3 %**, tablette 7,8 %, ordinateur 3,7 % | Un quart du temps est sur grand écran : texte **gros** et au centre de l'image (zone de sécurité). |
| Sous-titres | « aucun sous-titre » 100 % | Les sous-titres sont brûlés : YouTube n'a aucune piste de texte. **Téléverser `subtitles/fr.srt` (+ darija)** à chaque vidéo. |
| Fidélisation de l'auditoire, démographie, pays, âge, termes de recherche | données insuffisantes / en cours de traitement (jusqu'à 2 jours) | **Ré-exporter dans 48 h** : la courbe de rétention dira *où* les gens partent. |

### 11.2 Décisions

1. **Nouveau format par défaut : « Réflexe » sans avatar** (voix off + b-roll + gros mots-clés, plan toutes les ~3 s), fiche complète dans
   `docs/FORMAT_REFLEXE.md`, série `reflexe` (`avatar: none`) dans `config/series.yaml`. `saga lint` refuse tout avatar dans cette série. Le rythme hebdo passe à
   **4 vidéos Réflexe/semaine** (lun, mar, jeu, sam) + Vrai/Faux (mer) + Test du Chef (ven) + Terroir (dim).
2. **Moins de mots** : ≤ 48 mots, phrases ≤ 11 mots (l'exemple en a 74 en 21 s). Les mots-clés à l'écran portent le message.
3. **Accroche = les 2 premières secondes** (mot-clé géant + plan d'« exposé »). Mesure à suivre en priorité : le **% qui restent** (cible : dépasser 57 %), puis la durée moyenne.
4. **Voix** : voix off de Jaouad ; **français + sous-titres darija en variante** (comme l'exemple). Cela remplace la règle « darija parlé d'abord » du § 4 *pour ce format* ; c'est une
   expérience (aucune donnée d'audience ne permet de trancher). Tester plus tard la même vidéo en voix off darija et comparer.
5. **Audio minimal et provisoire** (décision du 6 déc.) : Jaouad refait la voix et choisit la musique ; le brouillon utilise une voix IA Flash à ~0,01 $, sans lip-sync ni musique générée (`SAGA_PROFILE=draft`). On ne dépense des crédits que sur les plans Kling. Objectif de la chaîne : **augmenter la notoriété et la visibilité de Jaouad** (sa voix et son expertise sont la marque, pas l'avatar).
6. **YouTube Shorts devient le canal de référence pour mesurer** : on y a des données de rétention que TikTok ne donne pas aussi finement ; garder TikTok/Reels en copie du même fichier propre.
7. **À chaque vidéo** : téléverser le `.srt`, titre + description avec le mot-clé produit (« saumon fumé étiquette »), question en commentaire épinglé.

### 11.3 Règle de décision (une variable à la fois)

Publier **6 vidéos Réflexe** puis comparer à cette vidéo de référence (892 vues, 57,4 % restent, 0:13) : on garde le format si **le % qui restent** et **les abonnés pour 1 000 vues** (cible > 3,4) s'améliorent ; sinon on change **l'accroche**, pas le sujet. Ré-exporter chaque semaine et lancer `saga learn`.

### 11.4 Risque propre à ce format

Il met en scène « ce que fait l'industrie » : chaque affirmation doit être **vérifiée et prudente** (« souvent », « certains industriels »), et les plans d'usine sont des **illustrations IA, pas des images réelles** (divulgation IA obligatoire, ne jamais désigner une marque). Voir `docs/FORMAT_REFLEXE.md` § 3.

## 12. Étude de marché du 6 déc. 2026 : ce qui attire le public marocain, français et maghrébin

Étude complète et sources : `docs/ETUDE_MARCHE.md`. Décisions retenues :

1. **Positionnement** : « le chef qui dit vrai : ni peur, ni marketing ». Trois postures, chacune avec une preuve : *décoder* (étiquette réelle en gros plan), *rassurer* (source officielle citée) quand la rumeur est fausse, *alerter* (signes pratiques) quand la fraude est réelle. Les données confirment la peur de l'artificiel au Maroc (61 % de méfiance envers l'info hors médias officiels, rumeurs virales chaque saison) **et** le risque de l'amplifier.
2. **Accroches** : affirmation ou objet inattendu, **jamais une question** ; voix de Jaouad dès 0 s ; mot-clé ≤ 3 mots. Bibliothèque d'accroches par peur et niveau de risque : `ETUDE_MARCHE.md` § 8.3.
3. **Confiance et IA** : garder l'étiquette IA ; images IA jamais utilisées comme preuve ; **un plan réel par vidéo** (étiquette) et **Jaouad identifiable** (nom, vraie voix, idéalement 1-3 s filmées).
4. **Plateformes** : YouTube Shorts = mesure ; TikTok = croissance Maroc ; Reels/Facebook = relais ; **WhatsApp = diffusion** (fin de vidéo : « envoie ça à ta famille »).
5. **Calendrier** : huile d'olive et miel maintenant → fév. ; Ramadan (vers le 8 fév. 2027, à confirmer) ; pastèque et conservation en été.
6. **Garde-fous** : aucune promesse de santé, aucun régime viral, aucune marque nommée sans fait prouvé, démentis uniquement sourcés, prudence pour l'Algérie.
7. **Tests** (une variable à la fois, ≥ 2 vidéos par variante, écart < 5 pts = bruit) : accroche affirmation vs question, voix FR vs darija, ≤ 48 vs ≤ 25 mots, étiquette réelle vs tout IA, plan réel de Jaouad vs bandeau, mots-clés géants vs sans.

## 13. Diagnostic Instagram du 26 déc. 2026 : pourquoi les reels portent peu

Données publiques : 59 abonnés, 12 reels en un mois, 59 à 1 415 vues (médiane 188). C'est trop peu pour prouver une cause ; seul le point 1 repose sur une règle officielle.

1. **Étiquette IA (à vérifier en premier).** Aucune déclaration d'IA dans les données pour 8 reels sur 12, dont 6 publiés depuis le 2 décembre. Depuis cette date, Instagram ne recommande plus aux non-abonnés le contenu IA réaliste non signalé qu’il détecte ([annonce du 2 déc. 2026](https://creators.instagram.com/blog/evolving-our-approach-to-labeling-ai-generated-content)) ; l'étiquette elle-même n'est pas pénalisée. Aucun avis d'Instagram n'a été vu, et un reel sans étiquette a fait 396 vues. À faire : « Statut du compte », puis « Add AI label ».
2. **Premières images (hypothèse).** Titre français visible dès la première image sur 4 reels sur 12. Les deux plus faibles récents ouvrent sur deux objets identiques ; le meilleur sur un sachet de viande hachée.
3. **Lecture sans le son (défauts observés).** Arabe classique au lieu de la darija, mots coupés, chiffres deux fois plus grands que le texte, erreurs d'image (lait qui sort d'un bouchon fermé).
4. **Peu de raisons de suivre (hypothèse).** La bio promet des recettes, les reels alertent sur des étiquettes. J'aime : 3 à 13.

**Test de deux semaines** : après l'étiquetage, 4 paires de reels sur des sujets comparables, une seule différence (première image « problème visible » contre plan neutre du produit), mêmes heure, gabarit et durée. Mesurer à 7 jours le taux de zapping, les partages pour 1 000 vues et les abonnés pour 1 000 vues. 4 paires sur 4 avec au moins 10 points d'écart : on garde ; 3 sur 4 : on continue ; sinon on abandonne. Même 4 sur 4 peut arriver par hasard (environ 1 fois sur 16).
