# Example: first video produced by the pipeline

Series `vrai_faux`, language Darija, 37.6 s, 1080x1920. Built with `SAGA_PROFILE=kling` (Kling for presenter + b-roll, ElevenLabs v3 voice).

- `final_preview.mp4`  compressed copy of the final render (the real `final.mp4` is 28 MB and is not committed)
- `script.json` / `review.md`  what the review step shows you (scenes, claims, fact-check verdict, sources, linter)
- `post.md` / `post.json` / `cover.jpg`  the post-ready pack (copy, hashtags, AI-label steps, cover)
- `captions.ass`  the word-timed subtitle file
- `subtitles/`  SRT + VTT in Darija (`ary`), French and English (Gemini translation, same timing): upload to YouTube next to a caption-free video
- `final_fr_preview.mp4`  the same video with FRENCH captions burned in (same footage and Darija voice; ~40 s to produce)
- `recording/teleprompter.html`  what Jaouad would open on his phone to record the voice-over (voice here is a synthetic stand-in)

Production notes
- Cost: 336 Kling credits (6 clips, 42 s of footage at 720p turbo, 8 credits/s) + a few cents of voice/LLM.
- The first draft script told viewers rinsing with salt/lemon/vinegar "is fine" and to wash chicken in a basin. The first fact-check
  pass missed it; the strengthened checker flags it (status `risky`) and the lines were rewritten before approval.
- Presenter mode: Kling cannot lip-sync our voice, so Jaouad is shown reacting (mouth closed) while the voice narrates.

## `pour_jaouad/` (tout en français)
- `video_guide.mp4`  version guide en français avec une voix IA provisoire de Kling (bandeau rouge, ne pas publier ; la voix se trompe, p. ex. « 60-80 degrés »)
- `teleprompter.html`  page téléprompteur (darija + repère français) pour enregistrer la voix
- `script.txt`, `LISEZ_MOI.md`  le script et les consignes
