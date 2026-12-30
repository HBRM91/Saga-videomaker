---
name: kling-fulfil
description: Generate the pending video clips of a Saga video project with the user's Kling subscription (Kling MCP), download them into the project, and finish the video. Use when `saga make` reports clips waiting for an external engine, or when the user says "make this week's videos with Kling".
---

# Fulfil Saga clip jobs with Kling

The pipeline (`saga make`) stops with "clip(s) waiting for an external engine" when `visuals.*.provider: external`.
Your job: turn each pending job into an mp4 using the Kling MCP tools, then resume the pipeline.

## Shot-spec projects (pipeline v2, `docs/PIPELINE_V2.md`): use this when the script has `scene.shot`
Every product shot names a `format` from `docs/products/`. A missing one is searched first (saga-session skill).
The script must be approved first. Never call a model without `model` and, for video, `duration`, `resolution` and
`enable_audio`: the MCP default video is 30 s.
1. `saga cost <project>` -> `kling_credits`. Query the balance, tell the user both numbers, wait for an explicit OK.
2. `saga stills <project>` -> for each job call `text_to_image` with **exactly** `engine_args` (model + arguments) and `prompt`.
   Download the image and `saga attach <project> <job> <file.png>`. Attach every generation, also the bad ones: that is how credits are counted.
3. `saga qa <project>`: open every file, answer every question honestly (`false` when unsure), write
   `{"s01": {"stage": "still", "answers": {"q1": true, ...}}}` and `saga import-qa <project> verdicts.json`.
   A failed still: change ONE thing in the shot spec, tell the user, regenerate (about 1 credit).
4. `saga qa` again -> **send the user the `contact_sheet` picture** and wait. Only after their explicit yes:
   `saga approve-stills <project> --sheet <sheet_code> --by <their name>`.
5. Voice must exist first: Jaouad's recording (in the draft profile, the draft voice; a clip timed on a draft may
   have to be bought again after the real recording, so say so). Paid motion stays blocked without it.
6. `saga jobs <project>`: only jobs that show `engine_args` are to be bought (`mode: i2v`). Upload the approved still,
   call `image_to_video` with it as `first_image`, `prompt` = job.prompt, and **exactly** `engine_args`. Then
   `saga attach <project> <job> <clip.mp4>`, `saga qa`, `saga import-qa` (stage `clip`). A job with a `why` and no
   `engine_args` is not to be generated. One re-roll at most, with the user's OK; otherwise turn the shot into a still:
   set `mode: still`, drop `action`/`subject`/`move`, `saga shots`, re-attach the existing `stills/sNN.png` (free),
   check it and get the contact sheet approved again.
7. `saga make <project>`. Still shots are animated by ffmpeg for free. `mode: real` = Jaouad's footage: attach, check,
   then the same human approval as step 4.

## Legacy projects (no `scene.shot`)
## Procedure
1. `saga jobs <project>` -> JSON with `dir` and `pending[]` (id, kind, mode, need = seconds required, prompt, reference, out).
2. Read `docs/PROMPTS.md` first (shot sheet, prompt formula, frame check). Call `who_am_i` once (model list). Call `query_membership_and_credits` and tell the user the credits before spending.
   Measured: `kling-video-v3_0` at 1080p without audio = 8 credits per second (6 s = 48). Chef minimal (intro + outro only) + 3-4 b-roll clips of ~5-6 s = ~150-210 credits per video (8 credits x seconds incl. margin).
3. Submit ALL jobs first (they run in parallel), then poll `query_tasks` (every ~30 s) until each is COMPLETED.
   Do not resubmit a failed/moderated job without asking the user (every job is charged).
4. Per job type:
   - **broll** (`mode: broll`): `text_to_video`, model `kling-video-v3_0`, arguments: prompt = job.prompt, duration = `job.gen_seconds`
     (= ceil(need + 0.75), min 3, so the renderer never slows or freezes the clip), aspect_ratio `9:16`, resolution `1080p`, enable_audio `false`.
     For hands + liquid or a specific vessel, make a still first (Kling image model, ~1-4 credits), check it, then `image_to_video` from it.
   - **presenter** (`mode: presenter`, kind avatar): the chef on screen with mouth closed while the voice-over narrates.
     Upload `job.reference` (see below), then `image_to_video`, model `kling-video-v3_0_turbo`, first_image = uploaded url,
     prompt = job.prompt, duration = ceil(job.need), resolution `720p`.
     Kling cannot lip-sync to our audio (verified: it ignores supplied audio and invents its own speech), so NEVER use it
     for `mode: lipsync` jobs; those need provider `openrouter` (HeyGen). If you meet one, stop and tell the user.
5. Local files -> Kling: `file_upload` (filename, contentType, exact size) returns a ticket; then
   `curl -s -X POST <upload_url> --form-string "ticket=<ticket>" -F "file=@<path>;type=<mime>"` -> `data.url`. Reuse URLs.
6. Download the result (`urlWithoutWatermark` when present) to `<dir>/<job.out>` (create `clips/`). URLs expire in 24 h.
   The clip's own audio is ignored by the renderer; no need to mute.
7. When every job file exists: `saga make <project>` (renders, captions, post pack). Send the user the files of `livraison/` (raw video, subtitle files, thumbnail) and the post pack.

## Quality gates before you hand over
- **Format du produit reconnaissable, jamais un produit réel** (règle du 6 déc. 2026): avant de soumettre, relis chaque prompt: pas d'emballage générique sans indice (« plain unbranded sachet »), pas de marque. Décris la forme et le contenu de la catégorie (pot de cumin moulu + graines, bouteille d'huile neutre…). Après génération, rejette un plan où la catégorie n'est pas identifiable ou où une marque / un texte lisible apparaît.
- Look at 3-4 extracted frames of every clip (ffmpeg -ss ... -frames:v 1). Reject only obvious failures
  (distorted hands/faces, text or logos in the shot, wrong subject) and ask before re-spending credits.
- Captions must sit above the bottom 480 px and left of the right 150 px (the renderer already does this).

## Lip-sync jobs (`mode: lipsync`, Jaouad's real recording)
Kling cannot do these (it ignores supplied audio, and its own speech turns Darija into English).
**Never use ElevenLabs for them: ElevenLabs is voice only** (CLAUDE.md). The only lip-sync engine is
`visuals.avatar.provider: openrouter` (HeyGen Avatar IV), after quoting the estimate and getting the user's OK.
The default format has no avatar, so a `lipsync` job in a new project is a mistake: stop and say so.
