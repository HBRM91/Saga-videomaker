# Saga Videomaker: guide for Claude Code

Purpose: fully automated short-video studio for **Chef Jaouad** (AI avatar, Morocco-first, Darija + French) for TikTok /
Instagram Reels / YouTube Shorts. Strategy lives in `docs/STRATEGY.md`; weekly routine in `docs/RUNBOOK.md`.

## Pipeline (each stage is resumable and cached)
`ideas` -> `plan` -> `script` (write + lint + fact-check + revise) -> **human approval** -> `make`
(voice -> clips -> word-timed captions -> ffmpeg render -> post pack with cover, copy, AI-disclosure checklist).

## Rules that must not be broken
- Never publish or approve a script that the fact-checker marked `block`. High-risk series (`vrai_faux`) always need a human.
- The avatar is AI-generated: every post pack must keep the AI-disclosure checklist.
- Captions: Arabic needs libass + RTL handling. `captions.chunk_markup` emits RTL words in REVERSE block order on purpose
  (libass lays override blocks out left-to-right). `tests/test_captions_render.py` verifies it pixel-wise. Don't "simplify" it.
- Kling cannot lip-sync external audio. Lip-sync = `visuals.avatar.provider: openrouter` (HeyGen). With Kling use `mode: presenter`.
- Do not spend generation credits without telling the user the estimate (`saga cost <project>`).
- No secrets in the repo; keys live in `.env` (gitignored).

## Commands
`saga doctor | ideas | plan | script | review | approve | make | clips | jobs | cost | batch | localize | learn | status`
Free dry run of everything: `SAGA_MOCK=1 saga ...`. Tests: `pytest -q`.

## Kling subscription
`visuals.*.provider: external` + the `kling-fulfil` skill (`.claude/skills/kling-fulfil/SKILL.md`).
