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
| 2 | **Fiche produit**: search the real product, write what is physically true | Claude | `docs/fiches/<slug>.json` | web search only |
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
- A size is `verified` (source URL), `derived` (say from what), or `unverified`.

## What the linter refuses
1. A brand name, a surface with writing (label, ingredient list, logo, dial, screen, sign, menu...), French wording.
2. Free motion text. The video prompt is built from `action` (`camera`, `steam`, `flame`, `bubbles`, `pour`,
   `slow_hand`) and a `subject` of a few words, so nothing is inserted, opened, cut or squeezed on screen. Show a change
   of state as a before still and an after still.
3. Containment: wording such as "inside" or "in a drawer" needs a `containment` entry; both sizes need a basis and a
   source; the item must pass the opening and fit the depth, or stick out of an open container.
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
