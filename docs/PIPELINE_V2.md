# Pipeline v2: stills first, real-product facts, physics checks (26 Dec 2026)

## Why
Audit of 36 delivered b-roll clips: 10 had a blocking defect (see-through juice carton, milk pouring with the cap closed,
pseudo-text on an ingredient list, a gold pouch that did not read as spices). 9 of the 10 were already visible on the
first frame. A still costs about 1 Kling credit; 3 s of video costs 24. So: **check a still before paying for motion,
and only pay for motion when something has to move.**

## Stages
| # | Stage | Who | Output | Cost |
|---|---|---|---|---|
| 1 | Script + fact-check + approval | Claude, then human | `script.json` | 0 |
| 2a | **Real formats and sizes**: search them, keep the quoted line | `saga product search` + Claude | `docs/products/<category>.json` | web search only |
| 2b | **Fiche produit**: what the product looks like, what is physically true | Claude | `docs/fiches/<slug>.json` | web search only |
| 3 | **Shot spec** per scene + linter | Claude, `saga shots` | `scene.shot` | 0 |
| 4 | **Stills** + checklist + contact sheet + **human approval** | Kling image, Claude, user | `stills/sNN.png` | ~1 credit each |
| 5 | Voice (Jaouad records, or draft voice) | Jaouad | `voice/` | voice only |
| 6 | **Motion**: ffmpeg on the still (default), Kling video for one allowed move, or real footage | ffmpeg / Kling | `clips/sNN.mp4` | 0 or 8 cr/s |
| 7 | **Clip checklist** (4 frames from first to last) | Claude | `clips/sNN.json` | 0 |
| 8 | Captions, render, post pack | `saga make` | `final.mp4` | 0 |

The voice comes before paid motion: the clip length depends on the recorded line.

Projects made before this change keep working: clips already on disk are used as they are. **Buying new b-roll**
(Kling or a paid API) for a script without shot specs is refused until the specs are written, unless a human runs
`saga approve <project> --legacy-broll`.

## Real products, never a brand
- Real product pages, Open Food Facts and spec sheets are read to fill the **fiche**: format, material, size, what the
  content looks like, how it opens, what must not be copied, and the brand names met (`brands_seen`, then refused in
  every prompt).
- **No photo of a commercial product is ever sent to an image or video model.** Only the fiche's words are.
  This keeps the 6 December rule and meets the new one. Morocco's trademark law also protects packaging shapes and colours.
- `prompt_block` holds only what is true in every shot (size, material). Open or closed, full or empty, colour of one
  variety: that goes in the shot.

## Real formats and sizes (the catalogue)
One file per category in `docs/products/`. It is a library: search once, reuse in every video.

1. `saga product search "lait UHT" --save lait-uht` reads Open Food Facts and lists the net contents actually sold,
   Moroccan barcodes (611) first, with the brand names to ban. That database has **no dimensions**.
2. Each size is then looked up on a manufacturer, packaging-supplier or shop page. The record keeps the URL and the line
   copied from it.
3. `saga product check [category] [--online]` refuses a `verified` size whose numbers are not in the quote, an outer size
   smaller than what the pack holds, and numbers on an `unverified` entry. `--online` reopens each page and reports
   whether the quote is still there (many shops cannot be read this way).

| Basis | Meaning |
|---|---|
| `verified` | the page states these numbers |
| `derived` | computed or borrowed from a comparable pack; `size_method` says how |
| `unverified` | nobody found it: no number is written, and the person judges the picture by eye |

A shot with a product names `format: "category/id"` (one or two). From it the pipeline:
- adds the size to the image prompt **in words** ("a little longer than an adult hand"), never digits, which image
  models tend to paint into the picture;
- asks "is the pack the real format and size?" in the checklist, with the sourced centimetres;
- prints those sizes under the contact sheet you approve;
- uses them for every "fits inside" check. A shot cannot type a size of its own.

A size in words guides an image model; it does not control it. The checklist and your eyes still decide.

## What the linter refuses
1. A brand name, a surface with writing (label, ingredient list, logo, dial, screen, sign, menu...), French wording.
2. Free motion text. The video prompt is built from `action` (`camera`, `steam`, `flame`, `bubbles`, `pour`,
   `slow_hand`) and a `subject` of a few words, so nothing is inserted, opened, cut or squeezed on screen. Show a change
   of state as a before still and an after still.
3. Containment: wording such as "inside" or "in a drawer" needs a `containment` entry whose two objects point to the
   catalogue (`ref`); the item must pass the opening and fit the depth, or stick out of an open container. In a drawer it
   is taken as standing (`pose: upright`) unless the entry says `pose: lying` and the prompt says so (lying, laid,
   on its side). The still checklist then asks where the thing is and how it sits. What goes in must
   be one of the shot's own formats. A thing whose catalogue entry lacks three outer dimensions cannot be declared inside
   anything: add the sourced figure or show it outside.
   A product shot without a `format`, or with one that is not in the catalogue, is refused.
4. A pour needs an open source and a receiver that can hold the amount.
5. More than one hand in a video shot, two in a still; an opaque closed pack with visible contents.

**Limits, so nobody trusts it too much:** it reads the spec and the words, not the picture. It cannot tell whether a
declared container size is real, and an unusual phrasing can get past it. The checklist and the human approval of the
contact sheet are the real check.

## Approval
`saga qa` builds `qa/contact_sheet.png` with a sheet code. Show it to the person. Only after their explicit yes:
`saga approve-stills <project> --sheet <code> --by <name>`. The code ties the approval to those exact images; a changed
file or spec voids it. It is a rule, not a lock: Claude never runs it without that yes. Real footage (`mode: real`)
goes through the same checklist and approval.

The still of scene 1 has one more question, in French: sound off and without captions, one large subject shows the problem
itself, with a cross or "NON" planned if the gesture shown is wrong or unsafe. This is a hypothesis under test, not a proven rule.

## Engines and costs (checked 26 Dec 2026)
| Model | Use | Credits | Status |
|---|---|---|---|
| `kling-image-v3_0` 1k | stills | about 1 per image | repo measurement |
| `kling-video-v3_0` 1080p, no audio | motion shots | 8/s | measured and official |
| `kling-video-v3_0` 720p, no audio | not used (soft once upscaled) | 6/s | official |
| Kling 4.0 / 4.0 Flash | not used yet | 10-15/s / 6/s | third-party figures only |
| Kling 4.5 Preview 480p draft + 1080p | not used | about 4 + 15/s | third-party figures only |

**Always pass model, duration, resolution and audio.** The MCP default is Kling 4.5 Preview, 30 s, 1080p, which could
spend most of the balance in one call. `saga` puts the pinned arguments in every job (`engine_args`) and refuses a model
whose price is not in `saga/credits.py`.

Each video has a cap (`visuals.kling.max_credits_per_video`, 90). It counts what was already attached (re-rolls
included) plus what is left, before jobs are listed. It cannot count a generation that was never attached.

Typical video: 7 stills (7) + 1 or 2 motion shots of 3-4 s (24-64) = **about 30-75 credits instead of about 180**.

ElevenLabs is voice only and is not part of any visual stage.

## Commands
```
saga product search "<words>" --save <category>   # net contents sold + brands to ban
saga product check [<category>] [--online]      # sizes must match their quote and be physically possible
saga fiche docs/fiches/<slug>.json
saga shots <project> docs/shots/<file>.json     # attach shot specs, lint, check the cap
saga cost <project>                             # credits spent + left
saga stills <project>                           # still jobs: prompt, engine_args, checklist
saga attach <project> <job> <file>              # png/jpg = still, mp4 = clip
saga qa <project>                               # checklist + contact sheet + sheet code
saga import-qa <project> verdicts.json          # every answer must be true
saga approve-stills <project> --sheet CODE --by NAME     # after the person said yes
saga jobs <project>                             # motion still to buy
saga make <project>
```

## Not done yet (needs your decision or a paid test)
- Nothing has been generated with this flow: the shot specs in `docs/shots/` are untested against Kling.
- No A/B test of Kling 4.0 against 3.0 on containment and scale shots (costs credits).
- No automatic text detector: brand and text checks on pictures are in the checklist.
- Kling Image 4.0 has a promotion until 31 Dec 2026; whether it applies to this account through the connector is unknown.
