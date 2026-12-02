# Saga Videomaker

An automated short-video studio for **Chef Jaouad** (AI avatar): it finds ideas, writes and fact-checks Darija/French
scripts, produces the video (voice, avatar, b-roll, word-timed captions) and hands you a **post-ready pack** for
TikTok, Instagram Reels and YouTube Shorts. Your job shrinks to: read the scripts, approve, look at the videos, schedule.

```
 ideas ──▶ plan ──▶ script ──▶ fact-check ──▶ [you approve] ──▶ voice ──▶ clips ──▶ captions ──▶ render ──▶ post pack
 (season,   (series,  (Darija,    (every scene,                  (ElevenLabs  (avatar +   (word-pop,    (ffmpeg,     (cover, copy,
 inbox,     times)    FR, EN)     sources)                        v3)          b-roll)     RTL-safe)     -14 LUFS)    AI-label list)
 learnings)                                                                                                               ▲
 ◀──────────────────────────── saga learn  (paste analytics -> what to repeat / drop) ───────────────────────────────────┘
```

Read **`docs/STRATEGY.md`** first (why the account is stuck and the plan), then **`docs/RUNBOOK.md`** (your weekly 45 minutes).

## Quick start
```bash
pip install -e .                 # Python 3.10+, ffmpeg with libass/fribidi/harfbuzz
cp .env.example .env             # add OPENROUTER_API_KEY  (one key runs everything)
saga doctor                      # checks ffmpeg, fonts, key, credit
SAGA_MOCK=1 saga make <video>    # rehearse voice/clips/render for free with placeholder media (scripts still need the LLM key)

saga ideas                       # ranked idea bank (seasonal, on-niche)
saga plan                        # next week: series + idea + time slot
saga batch                       # scripts for the week (fact-checked) -> then stops for your review
saga review                      # read them; fix wording in output/<id>/script.json if needed
saga approve --all
saga batch                       # voice + clips + captions + render + post packs
```
Each video ends up in `output/<date>_<slug>/` with `final.mp4`, `cover.jpg`, `post.md` (copy, hashtags, AI-label steps), `review.md`.

## Session mode: you give the idea, Claude makes it
By default (`llm.provider: session` in `config/settings.yaml`) no text model is called through an API. You run Claude Code in this repository, say
*"fais une vidéo sur …"*, and **Claude writes the script, fact-checks it with web search, and writes the post copy and subtitle translations itself**,
using your Claude subscription. The CLI validates and renders:
`saga lint`, `saga import-script`, `saga import-ideas`, `saga import-package`, `saga import-subtitles`. A command that needs text from Claude exits with code 3
(`SESSION MODE: ...`) instead of spending credit. The workflow Claude follows is `.claude/skills/saga-session/SKILL.md`.
To use API models instead (unattended batches), set `llm.provider: openrouter` or `gemini`.

## Engines and cost
| Need | Default (one OpenRouter key) | Alternatives |
|---|---|---|
| Ideas, scripts, fact-check (web search), post copy | **Claude in the Claude Code session** (your subscription, no API) or, with `llm.provider: openrouter`, `anthropic/claude-sonnet-5.5` | any OpenRouter model, or Gemini direct (`llm.provider: gemini`) |
| Voice | **Jaouad's own recording** (`voice.provider: human`, the default): `saga record` -> phone -> `saga voice-import` | synthetic: `elevenlabs/eleven-v3` stock voices, your own ElevenLabs key (cloned voice), Gemini TTS. They were judged not good enough for the main audience |
| Word timing for captions | `elevenlabs/scribe-v2` | ElevenLabs direct, or none (even spacing) |
| Talking avatar **lip-synced to his recording** | `heygen/avatar-iv` via OpenRouter (~$0.05/s, automatic) **or** ElevenLabs connector via Claude Code (`heygen-avatar6-turbo`, ~$0.06/s, priced at $0.39 for 6 s; not yet run, needs your OK) | `presenter` mode (below) |
| B-roll | `google/veo-3.1-lite` (~$0.03/s) | **Kling subscription** (`SAGA_PROFILE=kling`), your own footage (`local`) |

A typical 35 s video: **~$1-2** on the default engines (`saga cost <video>` prints the estimate; `budget.max_usd_per_video` blocks overspend).
**With Kling** it costs ~340 credits (8 credits per second at 720p, turbo) and no OpenRouter media spend.

### Voice-over workflow (Jaouad records, we do the rest)
```bash
saga approve <video>                    # script approved (read review.md first)
saga record <video>                     # -> output/<video>/recording/teleprompter.html: open it on the phone, read, record (m4a/wav/WhatsApp voice note)
saga voice-import <video> jaouad.m4a    # ONE file with the whole script (the app finds the scenes) or one file per scene
saga make <video>                       # clips -> lip-sync -> captions -> render -> subtitles -> post pack
```
- He may **say it in his own words**: cuts and captions follow what he actually said (approved spelling is used where it matches). If less than 70 % of the
  script is matched the importer warns you, because the fact-check covers the script, not improvisation.
- A recording that misses a whole scene is rejected with the scene number, so you re-record only that line.
- Audio is cleaned (rumble filter, light denoise, silence trimmed) and mixed to -14 LUFS with optional ducked music.

### Guide cut (a video to show Jaouad before he records)
`SAGA_PROFILE=guide`: Kling generates talking clips WITH its own French speech, `saga voice-import <video> --native A.mp4 B.mp4 C.mp4` uses their audio as a
scratch voice, locates the scenes with speech-to-text and cuts the avatar scenes from those clips (lips match). Captions always show the **approved script**, and a
permanent banner marks the file "VIDÉO GUIDE · voix IA provisoire, ne pas publier". Measured limits: Kling paraphrased/garbled several lines and said "60-80 degrés" for 74 °C,
and its pitch differed between clips (128 / 129 / 172 Hz), so it is a scratch track only. Cost of the 35 s example: 306 Kling credits (+ reused b-roll).
Everything addressed to Jaouad (`docs/FOR_JAOUAD.md`, the teleprompter page) is in **French only**.

### Lip-sync options (tested)
| Engine | Result |
|---|---|
| **Kling** (Omni-Ref with audio) | Ignores our audio as lip-sync source and invents its own speech (tested). |
| **Kling native speech** (`enable_audio`, speaking a given line) | **French: faithful** (near word-for-word, lip-synced). **Darija: it translated the line into English and spoke English** (tested). Voice is Kling's, not Jaouad's, and not guaranteed identical between clips. Fine for quick French drafts, not for the brand. |
| **HeyGen Avatar** (OpenRouter `heygen/avatar-iv`, or ElevenLabs connector `heygen-avatar6-turbo`) | Purpose-built: photo + audio -> talking head. ElevenLabs connector price: ~$0.39 for 6 s. **Not run yet** (needs a go-ahead to spend ElevenLabs credits / OpenRouter top-up). Other models on the connector: OmniHuman 1.5, Aurora, MiniMax lip-sync, Sync/Veed lip-sync (re-sync an existing Kling video to new audio). |
| **Presenter mode** | Kling shows Jaouad reacting (mouth closed) while his voice narrates, mixed with b-roll. Works today with zero lip-sync risk. |

Kling for b-roll stays excellent: `SAGA_PROFILE=kling` (Kling does b-roll + presenter) or `SAGA_PROFILE=human` (his voice + external lip-sync + Kling b-roll).
Use it through Claude Code: `saga make` stops with the list of clip jobs, then ask Claude Code to run the **`kling-fulfil`** skill
(`.claude/skills/kling-fulfil/SKILL.md`), then `saga make` again.

### Subtitles: one clean master, many languages
The caption data is language-neutral. Every video produces:

| File | Use |
|---|---|
| `final.mp4` | captions burned in (speech language): **TikTok / Reels**, where most people watch muted and burned-in styling drives retention |
| `final_clean.mp4` + `subtitles/<lang>.srt` | **YouTube Shorts**: upload the clean video and one SRT per language; viewers pick their language and you can translate title/description natively |
| `subtitles/<lang>.vtt`, `.ass` | other players / re-burning |
| `final_<lang>.mp4` (`saga subtitles <video> --burn fr`) | same footage and voice with burned captions in another language (~40 s, no re-render of the footage), ideally for a language-specific account |

`saga subtitles <video> --langs fr,en,ar,es` translates with the same timing (translation is subtitle-style and keeps numbers and safety wording).

## Idea bank (50 ideas + full scripts in one command)
```bash
saga bank -n 50 --workers 5 --out docs/bank      # ideas -> scripts -> fact-check -> French document
saga load-bank docs/bank/banque.json             # recreate the scripts as projects (pending approval) in a fresh checkout
```
Ideas are quota'd by series weight plus calendar slots (Ramadan 2027, Aïd al-Adha), over-generated and ranked, each with a complete script, a
French reference line per scene and an independent fact-check with sources. Output: `banque.md` (for Jaouad, French), `banque.csv` (overview), `banque.json` (import).
**Cost warning:** a full 50-script run on the Pro model with web-search fact-checks costs real money (it used up a Google AI Studio credit during the build). Use `--skip-scripts` first to review the ideas, and a cheaper model for ideas in `config/settings.yaml`.
What the Moroccan audience cares about is written down in `config/market_morocco.md` and injected into every idea/script prompt.

## Commands
`doctor` · `ideas [-n --series --theme --list]` · `plan` · `script <idea>|--topic` · `review` · `approve [--all]` · `record` · `voice-import` · `make <video>` · `subtitles` · `render` ·
`clips` · `jobs` · `cost` · `music` (original background beds via Google Lyria, optional `GEMINI_API_KEY`) · `batch` · `localize <video> --to fr|en|ary|ar` · `learn <analytics.csv>` · `status`.
Everything is cached (`data/cache`), so re-runs and translations never pay twice for the same clip, voice line or transcription.

## Where to change things (no code)
| File | What |
|---|---|
| `config/brand.yaml` | persona, languages, guardrails (never/always rules) |
| `config/series.yaml` | the 6 series, weekly rhythm, time slots |
| `config/seasonal.yaml` | Moroccan food calendar (Ramadan, olives, saffron...) |
| `config/settings.yaml`, `profile_*.yaml` | engines, models, caption look, budget, review policy |
| `saga/prompts/*.md` | the editorial brain: hooks, script rules, fact-check, copy |
| `config/voice_samples.md` | Jaouad's real lines used as tone anchors |
| `config/market_morocco.md` | what Moroccan viewers care about (prices, fraud fear, hygiene habits, Ramadan/Aïd, terroir) |
| `data/inbox.txt` | follower questions -> next ideas (highest priority) |

## Safety by design
- The **fact-checker audits every spoken line itself** (not only the claims the writer lists) and checks internal consistency.
  Real example from the build: the first poultry script said rinsing with salt/lemon is "no problem" and to wash chicken in a basin; the
  initial checker passed it, the strengthened one flags it as *risky* and returns a fix. High-risk series always need your approval.
- A linter rejects structure errors (no hook/CTA, too many avatar scenes, wrong length) and flags health-claim wording and fusha in Darija.
- `COMPLIANCE.md`: AI-label steps for each platform are printed at the top of every post pack.

## Status: what was verified and what was not
Verified in this repository's build session (real services, real media):
- Idea engine, script writer, fact-check, revise and post-copy prompts on **Gemini** (live); script/fact-check tested on a real topic.
- **Darija voice** through ElevenLabs v3 and word timestamps through Scribe (live); alignment against the approved spelling.
- **Arabic RTL captions**: libass quirk found and fixed; proven with a pixel test (`tests/test_captions_render.py`).
- 1080x1920 H.264 render with mix/loudness, cover with Arabic title, post pack.
- **Kling**: file upload, image edit (neutral avatar still), image-to-video, text-to-video via the skill flow; the lip-sync limitation above.
- Human-voice import (single file and per scene), scene finding, subtitle export and caption-language variants: tested offline and on the real poultry video (French/English subtitles from Gemini, French burned variant).
- 31 automated tests (offline, mock media, fake LLM): `pytest -q`.

**Not verified live:** Jaouad's recording on the real lip-sync engines (no real recording yet; the ElevenLabs lip-sync run was blocked pending your approval to spend its credits); and (implemented from OpenRouter's published OpenAPI spec and covered by mocked tests only, because the OpenRouter
account connected during the build had < $0.50 credit): OpenRouter chat/TTS/STT calls, **HeyGen lip-sync** and **Veo b-roll** jobs,
including passing the photo/audio as `data:` URIs (if OpenRouter requires public URLs, host the files and adjust `_run_openrouter`). Run one
test video after topping up and check `saga doctor` first. The default Claude model vs Gemini quality for Darija was not compared;
switch models in `config/settings.yaml` if wording needs more corrections than you want.
