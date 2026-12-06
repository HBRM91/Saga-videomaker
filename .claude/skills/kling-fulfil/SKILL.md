---
name: kling-fulfil
description: Generate the pending video clips of a Saga video project with the user's Kling subscription (Kling MCP), download them into the project, and finish the video. Use when `saga make` reports clips waiting for an external engine, or when the user says "make this week's videos with Kling".
---

# Fulfil Saga clip jobs with Kling

The pipeline (`saga make`) stops with "clip(s) waiting for an external engine" when `visuals.*.provider: external`.
Your job: turn each pending job into an mp4 using the Kling MCP tools, then resume the pipeline.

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
7. When every job file exists: `saga make <project>` (renders, captions, post pack). Show the user `final.mp4` frames and the post pack.

## Quality gates before you hand over
- **Format du produit reconnaissable, jamais un produit réel** (règle du 6 déc. 2026): avant de soumettre, relis chaque prompt: pas d'emballage générique sans indice (« plain unbranded sachet »), pas de marque. Décris la forme et le contenu de la catégorie (pot de cumin moulu + graines, bouteille d'huile neutre…). Après génération, rejette un plan où la catégorie n'est pas identifiable ou où une marque / un texte lisible apparaît.
- Look at 3-4 extracted frames of every clip (ffmpeg -ss ... -frames:v 1). Reject only obvious failures
  (distorted hands/faces, text or logos in the shot, wrong subject) and ask before re-spending credits.
- Captions must sit above the bottom 480 px and left of the right 150 px (the renderer already does this).

## Lip-sync jobs (`mode: lipsync`, Jaouad's real recording)
Kling cannot do these (it ignores supplied audio, and its own speech turns Darija into English). Use the **ElevenLabs creative connector**
(not verified end to end yet; the first generation was blocked until the user approves spending ElevenLabs credits, so ASK FIRST and quote the estimate):
1. `creative_create_flow`; put `job.reference` (image) and `job.audio` (his scene audio) on the flow
   (`creative_attach_reference_file` for a URL, or the upload tools; read `creative_get_guide('use-a-local-file')`).
2. `creative_generate_video` with `model_id: heygen-avatar6-turbo` (or `bytedance-omnihuman-v1.5`), `connect_from: [image_node, audio_node]`,
   `estimate_only: true` first (about $0.06 per second of audio), prompt = short performance direction only (tone, nods, smile).
3. Poll `creative_get_flow_run_status`, download the video to `<dir>/<job.out>`, then `saga make <project>`.
Alternative without any connector: `visuals.avatar.provider: openrouter` (HeyGen Avatar IV) once OpenRouter has credit.
