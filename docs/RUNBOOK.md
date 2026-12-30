# Weekly runbook (about 45 minutes of human time)

> **Session mode (default, `llm.provider: session`)**: you launch the idea in Claude Code ("fais une vidéo sur le safran"); Claude writes the script,
> fact-checks it with web search, writes the post copy and subtitle translations on your Claude subscription, and the `saga` CLI only imports, validates and renders
> (`import-script`, `import-package`, `import-subtitles`, `lint`). No text API credit is spent. The skill that drives this is `.claude/skills/saga-session/SKILL.md`.
> The commands below that say "writes scripts" (`saga batch`, `saga script`, `saga bank`) need an API LLM: use them only after switching `llm.provider` to `openrouter` or `gemini`.

## One-time setup (20 min)
1. `cp .env.example .env`, paste `OPENROUTER_API_KEY` (add ~$20 credit at openrouter.ai). `pip install -e .` then `saga doctor`.
2. Drop 3-6 royalty-free background tracks into `assets/music/` (optional but lifts perceived quality).
3. (Legacy, only if you ever bring the talking avatar back) stills of Jaouad in `assets/avatar/`. **The default format has no avatar** (`docs/FORMAT_REFLEXE.md`).
4. Decide the engine (`SAGA_PROFILE`). **Default workflow: `draft`** = cheap draft voice (ElevenLabs Flash, ~$0.01), Kling b-roll, no lip-sync, no generated music; Jaouad then re-records the voice and picks the music (`human`). Others, see README:
   - **openrouter** (default, fully automatic): real lip-sync (HeyGen) + AI b-roll, about **$1-2 per video**.
   - **kling**: uses your Kling subscription via Claude Code, about **340 credits per video**; avatar is a "presenter" (no lip-sync, the voice narrates).

## Every Sunday (and Monday) 
| Step | Command | Time |
|---|---|---|
| 1. Plan the week | `saga plan` | 1 min |
| 2. Write + fact-check all scripts | `saga batch` | 5 min (runs alone) |
| 3. Read the queue, fix odd wording in `output/<id>/script.json` | `saga review` | 10 min |
| 4. Approve | `saga approve --all` | 10 s |
| 5. Teleprompter pages are generated for every approved script | `saga batch` (stops with "waiting for Jaouad's recording") | automatic |
| **6. Jaouad records the week's voice-overs** (phone, teleprompter page, one take per video, ~1 min each, 48 words max) and **picks his music** (added in the editor over `livraison/video.mp4`) | | **~10 min for 5 videos** |
| 7. Import each recording | `saga voice-import <video> file.m4a` | 1 min |
| 8. Produce the videos (b-roll, captions, render, subtitles, post pack). **No lip-sync, no avatar.** | `saga batch`, then the Claude Code fulfil skill for Kling jobs | 20-40 min, runs alone |
| 9. Look at each `livraison/video.mp4` and `miniature.jpg` once: you are the last quality gate | | 10 min |
| 10. Add the title (`titres-ecran.srt`) and music to `livraison/video.mp4`, then schedule from `post.md` | | 15 min |

**Before posting**, check the MP4 you will really upload (your edit of `livraison/video.mp4`): `saga precheck <video.mp4> --caption legende.txt` (errors exit 1; answer the six questions on the contact sheet).
**After posting:** `saga published <video> --url <link> --ai-label oui|non --caption-file legende.txt --music "<title>"`; `saga status` flags a missing AI label or a caption that differs from the pack.
**Caption rules** (`saga import-package` refuses a breach): at most 5 hashtags, the series tag, at most 300 characters before the hashtags (aim for 220), no "comment this word" or "tag friends" bait. Aim for one call to action (warning only).

## Every day (10 minutes per post)
- Reply to the first 10 comments with a question back. Pin one comment.
- Paste follower questions/doubts into `data/inbox.txt`, one per line. The idea engine prioritises them.

## Every 2 weeks
- Export analytics (TikTok Studio -> Analytics -> Download data, or Instagram Insights) and run `saga learn export.csv`. It prints sends/reach, likes/reach and watch time/duration per reel against the account median (8 posts minimum) and the posts without AI label. In session mode, ask Claude for the written analysis.
- When the Darija wording has needed no corrections for ~10 videos, set `workflow.review: risky` in `config/settings.yaml` to auto-approve low-risk series (never `vrai_faux`).

## If something fails
- Any stage can be re-run; results are cached (`data/cache`), so retries do not pay twice. `saga status` shows every video's state.
- "Clips still missing": `saga clips <video>` (automatic engines) or run the Kling skill.
- A clip looks wrong (hands, text, logo): delete `output/<id>/clips/<file>.mp4` and re-run `saga make <id>`; only that clip is regenerated.
