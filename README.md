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

## Engines and cost
| Need | Default (one OpenRouter key) | Alternatives |
|---|---|---|
| Ideas, scripts, fact-check (web search), post copy | `anthropic/claude-sonnet-5.5` | any OpenRouter model, or Gemini direct (`llm.provider: gemini`) |
| Voice (Darija/FR) | `elevenlabs/eleven-v3` (stock voice `eric`) | your own ElevenLabs key + **cloned/designed voice** (`voice.provider: elevenlabs`), Gemini TTS |
| Word timing for captions | `elevenlabs/scribe-v2` | ElevenLabs direct, or none (even spacing) |
| Talking avatar **lip-synced to the voice** | `heygen/avatar-iv` (photo + audio, ~$0.05/s) | `presenter` mode (below) |
| B-roll | `google/veo-3.1-lite` (~$0.03/s) | **Kling subscription** (`SAGA_PROFILE=kling`), your own footage (`local`) |

A typical 35 s video: **~$1-2** on the default engines (`saga cost <video>` prints the estimate; `budget.max_usd_per_video` blocks overspend).
**With Kling** it costs ~340 credits (8 credits per second at 720p, turbo) and no OpenRouter media spend.

### Kling and lip-sync (tested, important)
Kling's Omni-Ref accepts an audio file but **ignores it as lip-sync source** (we tested: it invented English speech
instead of speaking our Darija). So with Kling the avatar is a **presenter**: Jaouad on screen with his mouth closed
reacting while the voice narrates, mixed with b-roll. For a true talking head use `visuals.avatar.provider: openrouter` (HeyGen).
Use Kling through Claude Code: `SAGA_PROFILE=kling saga make <video>` stops with the list of clip jobs, then ask Claude Code to run the
**`kling-fulfil`** skill (`.claude/skills/kling-fulfil/SKILL.md`), then `saga make <video>` again.

## Commands
`doctor` · `ideas [-n --series --theme --list]` · `plan` · `script <idea>|--topic` · `review` · `approve [--all]` · `make <video>` ·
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
- 20 automated tests (offline, mock media, fake LLM): `pytest -q`.

**Not verified live** (implemented from OpenRouter's published OpenAPI spec and covered by mocked tests only, because the OpenRouter
account connected during the build had < $0.50 credit): OpenRouter chat/TTS/STT calls, **HeyGen lip-sync** and **Veo b-roll** jobs,
including passing the photo/audio as `data:` URIs (if OpenRouter requires public URLs, host the files and adjust `_run_openrouter`). Run one
test video after topping up and check `saga doctor` first. The default Claude model vs Gemini quality for Darija was not compared;
switch models in `config/settings.yaml` if wording needs more corrections than you want.
