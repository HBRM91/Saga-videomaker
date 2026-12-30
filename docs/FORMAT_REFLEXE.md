# Format « Réflexe » : vidéo sans avatar (voix off + b-roll + mots-clés)

Décidé le 5 déc. 2026 à partir de la vidéo exemple « Saumon fumé » envoyée par Hamza et de ses statistiques YouTube
(`docs/reference/`). Série `reflexe` dans `config/series.yaml` (`avatar: none`). **Aucun avatar, aucun lip-sync.**

## 1. Anatomie de la vidéo exemple (21,5 s, 9:16)

| t (s) | Plan | Mot-clé à l'écran (français, gros, surligné rouge) | Voix off (français) |
|---|---|---|---|
| 0-2,5 | Chaîne d'usine, aiguilles injectent le saumon | EAU INJECTÉE + FUMÉE LIQUIDE | « Regarde une usine, ils piquent le saumon pour injecter de l'eau salée, puis le pulvérisent à la fumée liquide. » |
| 2,5-5 | Pinces qui soulèvent une tranche molle | CHAIR MOLLE & GRASSE | (suite de la phrase) |
| 5-7,9 | Idem | CHAIR MOLLE & GRASSE | « Résultat : une chair molle, grasse et sans goût. » |
| 7,9-10,8 | Mains qui retournent un paquet | RÉFLEXE : RETOURNE LE PAQUET | « Réflexe : retourne le paquet… » |
| 10,8-13,4 | Étiquette en gros plan | 3 INGRÉDIENTS : SAUMON. SEL SEC. HÊTRE | « …vérifie qu'il y a que trois ingrédients et exige ces trois mentions : » |
| 13,4-16,5 | Macro sur le texte de l'étiquette | 3 INGRÉDIENTS (puis les mentions) | « salé au sel sec, fumé au bois de hêtre et jamais congelé. » |
| 16,7-18,3 | Pince sur une tranche rose pâle | VRAIE TENUE · ROSE PÂLE | « C'est ça qui donne une vraie tenue. » |
| 18,3-21,2 | Le chef apparaît (à supprimer chez nous) | NE TE FAIS PLUS AVOIR | « Ne te fais plus avoir, abonne-toi pour d'autres réflexes. » |

Horaires de la voix : mesurés sur la transcription (`docs/reference/saumon_fume_transcription.md`) ; les plans, relevés toutes les 2,5 s sur `docs/reference/saumon_fume_planche.jpg`, sont donc approximatifs (± 1,5 s).

Techniques à garder : **un plan toutes les ~3 s**, **un mot-clé géant par plan** (lisible sans le son), accroche « exposé »
dès la 1re seconde (l'industrie fait X → résultat → ton réflexe), **une seule règle à retenir** (3 mentions), signature
de série (« réflexe »), sous-titres darija en bas (variante de rendu), voix off française.

À changer chez nous : **pas d'avatar** (même en fin de vidéo), **moins de mots** (l'exemple a 74 mots en 21 s = 3,4 mots/s,
très dense ; plafond ici : 48 mots, phrases ≤ 11 mots, les mots-clés portent le reste).

## 2. Règles du format (appliquées par `saga lint`)

- Série `reflexe`, `avatar: none` : **toutes les scènes sont `visual: broll`** ; sinon erreur.
- 6 à 8 scènes, 18-26 s, **≤ 48 mots parlés**, phrases courtes (avertissement au-delà de 11 mots).
- `hook_title.fr` obligatoire (≤ 6 mots, MAJUSCULES) : c'est le mot-clé géant du plan 1 ; chaque scène suivante a un `on_screen` (2-5 mots, MAJUSCULES) affiché **pendant tout le plan**.
- Scène 1 `role: hook`, dernière scène `role: cta` (signature en voix off : « Ne te fais plus avoir, abonne-toi pour d'autres réflexes » ou une question).
- Ordre type : EXPOSÉ -> RÉSULTAT -> RÉFLEXE (le geste) -> LES 3 CRITÈRES -> LE SIGNE DU VRAI -> SIGNATURE.
- Visuels : usine/chaîne (gros plan), mains + pinces, paquets SANS marque lisible, macro d'étiquette sans texte réel, produit nu sur ardoise (voir `docs/PROMPTS.md`).

## 3. Garde-fous (ce format est « accusateur », donc plus risqué)

- **Fact-check obligatoire de chaque affirmation sur l'industrie** (`claim_risk: medium`). Formulation prudente : « souvent », « certains industriels », jamais « tous » ni une marque. Une affirmation non sourcée devient une question ou disparaît.
- **Les plans d'usine sont des illustrations générées par IA**, pas des images d'une vraie usine : ne jamais les présenter comme preuve d'une marque ou d'un site précis. La checklist de divulgation IA du pack de publication reste obligatoire (contenu réaliste généré par IA).
- Aucun nom de marque, aucune étiquette lisible réelle, aucune allégation santé (le linter les signale déjà).
- Les critères donnés (ex. « 3 mentions ») doivent être vérifiables sur une étiquette réelle ; mentionner la réglementation seulement si elle est sourcée.

## 4. Audio : minimal et provisoire (Jaouad refait tout)

**Principe (6 déc. 2026) : Jaouad enregistre lui-même la voix ET choisit la musique.** Notre vidéo n'est qu'un **brouillon** pour montrer l'idée, les plans et le rythme.
On n'investit donc rien dans l'audio : pas de voix premium, pas de lip-sync, pas de musique générée, pas de transcription payante.

| Élément | Brouillon (profil `SAGA_PROFILE=draft`) | Version finale |
|---|---|---|
| Voix | **1 prise** IA française, ElevenLabs **Flash** (voix Sebastian), ~0,01 $ la vidéo | **Voix de Jaouad** (`saga record` -> `saga voice-import`) |
| Musique | aucune musique générée ; le lit sonore gratuit de `assets/music/` à très bas volume (ou rien) | **Musique choisie par Jaouad** : il dépose son mp3 dans `assets/music/` (mixé sous la voix, baisse auto) |
| Timing des mots | espacement régulier (aucune transcription payante) | transcription de sa voix par `voice-import` |
| Son des plans Kling | **coupé** par défaut (gain de crédits) ; l'audio natif Kling reste possible plan par plan si on veut des bruitages « pour l'idée » (à tester avec l'estimation de crédits avant) | le son de Jaouad + sa musique |
| Bandeau | « BROUILLON · voix et son provisoires, ne pas publier » sur `final.mp4` ; `final_clean.mp4` sans bandeau | aucun |

- Aucun lip-sync dans ce format (pas d'avatar) : **plus de dépense HeyGen/ElevenLabs vidéo**.
- Les **sous-titres** restent des données séparées : `final_clean.mp4` (sans texte de sous-titre) + `subtitles/*.srt` pour YouTube ; les sous-titres darija brûlés sont une **variante de rendu**.
- **Livraison (depuis le 30 déc. 2026)** : dossier `livraison/` = vidéo brute en voix française (aucun texte, aucune musique), `sous-titres_fr.srt`, `titres-ecran.srt` (titre et mots-clés minutés), `miniature.jpg`.
- **Kling** : ≈ durée x 8 crédits (~200 crédits pour 21 s, plans d'environ 3 s). Réutiliser les plans génériques (mains qui retournent un paquet, macro d'étiquette, pinces) depuis `assets/broll/`.
- Export 1080x1920 (le pipeline) puis version 720p si le poids compte (`ffmpeg -vf scale=720:1280`).

**Toutes les séries** sont maintenant sans avatar (`avatar: none` dans `config/series.yaml`). La série `reflexes_courses` est fusionnée dans `reflexe` (gardée à poids 0 pour les anciennes idées).
**Les 50 scripts de la banque** (`docs/bank/`) ont été réécrits à ce format le 6 déc. 2026 : mêmes affirmations déjà vérifiées, moins de mots, un mot-clé par plan.
