---
name: kling-fulfil
description: Generate the pending video clips of a Saga video project with the user's Kling subscription (Kling MCP), download them into the project, and finish the video. Use when `saga make` reports clips waiting for an external engine, or when the user says "make this week's videos with Kling".
---

# Fulfil Saga clip jobs with Kling

The pipeline (`saga make`) stops with "clip(s) waiting for an external engine" when `visuals.*.provider: external`.
Your job: turn each pending job into an mp4 using the Kling MCP tools, then resume the pipeline.

## Procedure
1. `saga jobs <project>` -> JSON with `dir` and `pending[]` (id, kind, mode, need = seconds required, prompt, reference, out).
2. Call `who_am_i` once (model list). Call `query_membership_and_credits` and tell the user the credits before spending.
   Roughly: 720p costs ~10 credits per second of video. A typical video = 5 b-roll clips + 1-2 presenter pools = ~300-450 credits.
3. Submit ALL jobs first (they run in parallel), then poll `query_tasks` (every ~30 s) until each is COMPLETED.
   Do not resubmit a failed/moderated job without asking the user (every job is charged).
4. Per job type:
   - **broll** (`mode: broll`): `text_to_video`, model `kling-video-v3_0_turbo` (or `kling-video-v4_0_flash` for cheaper drafts),
     arguments: prompt = job.prompt, duration = ceil(job.need) (min 3), aspect_ratio `9:16`, resolution `720p`.
   - **presenter** (`mode: presenter`, kind avatar): the chef on screen with mouth closed while the voice-over narrates.
     Upload `job.reference` (see below), then `image_to_video`, model `kling-video-v3_0_turbo`, first_image = uploaded url,
     prompt = job.prompt, duration = ceil(job.need), resolution `720p`.
     Kling cannot lip-sync to our audio (verified: it ignores supplied audio and invents its own speech), so NEVER use it
     for `mode: lipsync` jobs; those need provider `openrouter` (HeyGen). If you meet one, stop and tell the user.
5. Local files -> Kling: `file_upload` (filename, contentType, exact size) returns a ticket; then
   `curl -s -X POST <upload_url> --form-string "ticket=<ticket>" -F "file=@<path>;type=<mime>"` -> `data.url`. Reuse URLs.
6. Download the result (`urlWithoutWatermark` when present) to `<dir>/<job.out>` (create `clips/`). URLs expire in 24 h.
   The clip's own audio is ignored by the renderer; no need to mute.
7. When every job file exists: `saga make <project>` (renders, captions, post pack). Show the user `final.mp4` frames and the post pack.

## Quality gates before you hand over
- Look at 3-4 extracted frames of every clip (ffmpeg -ss ... -frames:v 1). Reject only obvious failures
  (distorted hands/faces, text or logos in the shot, wrong subject) and ask before re-spending credits.
- Captions must sit above the bottom 480 px and left of the right 150 px (the renderer already does this).
