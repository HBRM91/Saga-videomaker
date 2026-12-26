# Playbook: b-roll shots that work first time

> **New videos follow `docs/PIPELINE_V2.md`** (fiche produit, shot spec, still first). This playbook still applies to writing the still and motion prompts.

Goal: a good short with the fewest paid retries. A Kling v3.0 clip costs 8 credits per second (a 6 s clip = 48), so a wasted
clip costs more than the whole prompt-writing effort. Spend thinking, and cheap stills, before spending clips.

## 0. Order of work (this is what removes retries)
1. Script and **voice first**. The timeline gives the exact seconds each scene needs (`saga jobs` -> `need`, `gen_seconds`).
   In v1 of the olive-oil video two clips were shorter than their scenes, so the renderer had to slow them down and freeze them.
2. Write a **shot sheet** (below) for the whole video before generating anything.
3. Generate. Check frames. Re-roll only with a diagnosed change (section 6), and ask the user before every re-spend.

## 1. Shot sheet (one per video)
- **Style bible**, one line reused by every shot so the cuts feel like one kitchen: surfaces, light, vessels.
  Example: `clean light-wood counter, cream tiles, soft daylight from a window on the left, terracotta tajine base, steel pan, wooden spoon`.
- One row per b-roll scene: `spoken line` | `the ONE thing that must be visible` | `prompt`.
  If you cannot say in one phrase what must be visible, the shot is too vague.
- Reuse before generating: look in `assets/broll/` (`visuals.broll.provider: local` picks the best match) and in older projects' `clips/`.

### 1b. Format et forme du produit, jamais un produit réel (règle, 6 déc. 2026)
Colonne de la shot sheet : `format du produit` visible dans le plan. Le plan est un **exemple de la catégorie** (forme, matière, contenu visible), pas un produit réel ni de marque.
- Interdit : marque, logo, texte lisible, vraie photo de référence d'un produit commercial, prompt qui nomme une marque.
- Interdit aussi : l'emballage générique sans indice (cas réel : vidéo n°10, « mélange d'épices » montré par un sachet doré qui n'évoquait pas des épices).
- Épices : pot en verre ou sachet kraft transparent, poudre visible, graines entières à côté, cuillère en bois, étal de souk avec cônes d'épices.
- Autres catégories : huile = bouteille verte ou bidon neutre ; miel = pot en verre avec cuillère ; lait = brique blanche neutre ; etc.
- Emballage « lu » (étiquette, liste d'ingrédients) : le texte reste illisible dans l'illustration IA ; la preuve lisible est le plan filmé par Jaouad (`preuve_reelle`).
- Contrôle d'image : la catégorie est reconnaissable sans sous-titre ET aucune marque ou texte lisible n'apparaît.

## 2. Prompt formula (30 to 45 words)
`[shot size, camera]` + `[subject with exact vessel / material / count]` + `[ONE slow action, present tense]` + `[style bible detail]` + `[light]`.
- Subject first, camera second. The model weights the start of the prompt most.
- **One action per shot.** "Pouring water into the tajine", not "pouring water, stirring and covering".
- **Name the object exactly.** "terracotta tajine base on a metal heat diffuser over a low blue gas flame", not "a pot on a stove".
  Generic words give generic (and wrong) objects: the first olive-oil b-roll produced a tall narrow clay pot instead of a tajine base.
- **Show the cause, not an invisible attribute.** "Oil sizzling" is not filmable when no oil is in frame.
  Say what the eye sees: "oil shimmering in a hot pan, a thin wisp of smoke".
- **Camera**: prefer `static locked-off`, `slow push-in`, `top-down`. Avoid `handheld macro` as a default (it makes objects warp and was in our old style string).
- **Hands**: at most one or two, simple slow motion (pour, drizzle, stir). Fast chopping, kneading, or hands crossing each other warp fingers.
- **Liquids**: one stream, short fall, into a wide opening. No splashes, no multiple pours.
- **Text and brands**: turn labels away or choose unlabeled containers; always end with `no text, no logos, no brand names`.
- **No faces** (hands only). The chef appears only in the intro and outro, lip-synced.
- Physics must be ordinary: no floating food, no steam from cold food, no flames under a closed oven.

## 3. Settings that are worth the credits
Budget: a 28 s video with the chef only in the intro and outro needs about 22 s of b-roll = 4 clips = ~190-210 credits (8 per second, margin included). Reusing one clip from `assets/broll/` saves ~45.
| Setting | Value | Why |
|---|---|---|
| model | `kling-video-v3_0` | best realism; 1080p costs the same 8 credits/s as the 720p turbo |
| resolution | `1080p` | the final is 1080x1920; 720p clips needed an upscale and looked soft |
| aspect_ratio | `9:16` | |
| enable_audio | `false` | the renderer ignores clip audio |
| duration | `ceil(need) + 1`, min 3 | margin so the renderer never slows or freezes a clip (`gen_seconds` in `saga jobs`) |

## 4. Keyframe first (validated 2026-12-04: 2 credits of stills avoided one bad 48-credit clip)
For shots with hands + liquid or a specific vessel: generate one still with the Kling image model (about 1 to 4 credits), check it,
then animate that still with `image_to_video`. A wrong vessel or warped hand is visible in the still, so you find it for the price of a still.
Plain objects (a dish, a pan, a flame) can go straight to `text_to_video`.
Tool: `text_to_image` model `kling-image-v3_0`, `1k`, `9:16`, 1 credit; then `image_to_video` (`kling-video-v3_0`, 1080p, audio off, `prefer_multi_shots=false`), animation prompt = one short sentence of motion, camera static.
First still of the hand-flattening shot had the meat half outside the bag and two hands: one diagnosed change (sealed bag, meat fully inside, ONE hand) fixed it.
Always pass `prefer_multi_shots=false` to v3.0 text_to_video (its default is true and cuts the shot).

## 5. Frame check before accepting (4 frames: 0.5 s, 40 %, 80 %, last - 0.3 s)
- Hands: five fingers, natural joints, no merging with objects.
- The key object from the shot sheet is visible and is the right object.
- Liquids fall and pool plausibly; no text, labels, logos; no face.
- First and last frame are clean (no flicker, no morph at the end).
- It illustrates the spoken line literally.
Reject only on a real defect. Tell the user and ask before spending again.

## 6. Re-roll: diagnose, change ONE thing
| What went wrong | Change |
|---|---|
| Wrong object / vessel | Name the object exactly, add one material word; consider a keyframe |
| Warped hands | Fewer hands, slower action, closer crop that hides the fingers |
| Motion too busy | Add `slow`, `static locked-off`, shorten the action |
| Looks fake / plastic | Add one concrete real-life detail (flour dust, uneven browning), keep light soft |
| Text appears | Turn labels away, add the constraints line, swap the container |
| Subject not in frame | Make the subject the first noun and the camera `close-up` |

## 7. Validated shots (reuse as-is)
- Worked first try (Kling v3.0, 1080p): `A Moroccan clay tajine base on a metal heat diffuser over a low gas flame, chopped onions and pieces of chicken with turmeric and paprika inside, a small splash of water being poured in, gentle steam rising`.
- Worked first try: `Pieces of meat searing in a hot pan with clear neutral oil, a gentle sizzle and no smoke, a wooden spoon turning the meat`.
- Worked (720p, v1): `Top-down view of a cooked Moroccan chicken tajine, hands drizzling golden olive oil over the top`.
- Worked first try (v3.0, 1080p, 2026-12-04, all kept in `assets/broll/`): `Static close-up of thick golden honey falling in one slow stream from a wooden dipper into a small ornate glass of steaming dark Moroccan mint tea with a mint sprig, hammered silver tray, soft daylight from the left`; `Static close-up of a thick round ball of raw minced meat inside a clear zip freezer bag with no label ... light-wood counter`; `Slow push-in on a white freezer drawer where thin flat clear bags of frozen minced meat stand upright side by side like files`; keyframe-first: honey thread on a spoon, one hand flattening meat in a zip bag.
- Known defect: a jar of honey in the background came out with a pseudo-label even with `unlabeled` in the prompt. Prefer NOT to put a jar in frame (use a dipper or a bowl), or blur the label region in post (static camera makes this easy).
- Timing: a 6 to 8 s clip at 1080p took 1.5 to 3 min.
- Not generated yet: oil shimmering and smoking in a hot steel pan (blocked by the permission check; ask the user).

## 8. Keep the good clips
Copy accepted clips to `assets/broll/` with a descriptive name (`tajine-low-flame-water.mp4`). The next video on the same theme costs 0 credits.

## 9. Voice and lip-sync (not part of the shot prompts)
Drafts: voice-over on b-roll, chef only in the intro and outro. Lip-sync only once, on Jaouad's final recording.
