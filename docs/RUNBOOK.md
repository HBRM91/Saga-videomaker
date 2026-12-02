# Weekly runbook (about 45 minutes of human time)

## One-time setup (20 min)
1. `cp .env.example .env`, paste `OPENROUTER_API_KEY` (add ~$20 credit at openrouter.ai). `pip install -e .` then `saga doctor`.
2. Drop 3-6 royalty-free background tracks into `assets/music/` (optional but lifts perceived quality).
3. Add 2-4 more stills of Jaouad (different pose/set) to `assets/avatar/` and list them in `config/settings.yaml` (`visuals.avatar.references`); they rotate so videos do not all look identical.
4. Decide the engine (`SAGA_PROFILE`):
   - **openrouter** (default, fully automatic): real lip-sync (HeyGen) + AI b-roll, about **$1-2 per video**.
   - **kling**: uses your Kling subscription via Claude Code, about **340 credits per video**; avatar is a "presenter" (no lip-sync, the voice narrates).

## Every Sunday
| Step | Command | Time |
|---|---|---|
| 1. Plan the week (picks series, ideas, times) | `saga plan` | 1 min |
| 2. Write + fact-check all scripts | `saga batch` | 5 min (runs alone) |
| 3. Read the review queue: fix any odd Darija word in `output/<id>/script.json` | `saga review` | 10 min |
| 4. Approve | `saga approve --all` | 10 s |
| 5. Produce the videos | `saga batch` (or, with Kling: ask Claude Code "fulfil the Kling jobs for this week") | 10-30 min, runs alone |
| 6. Look at each `final.mp4` once (skip nothing: you are the last quality gate) | | 10 min |
| 7. Schedule posts using the pack in `output/<id>/post.md` (see below) | | 15 min |

**Scheduling without any API approval:** TikTok (web upload -> "Schedule", up to 30 days ahead), Instagram/Facebook (Meta Business Suite -> Schedule), YouTube Studio (Schedule). Upload `final.mp4` + paste caption/hashtags from `post.md`. **Switch the AI-label toggle on each platform** (listed at the top of every post pack).

Direct auto-posting through the platform APIs is possible but impractical for a new account: TikTok's Content Posting API only publishes privately until your app passes an audit, YouTube locks uploads from unverified API projects to private, and Instagram needs a Business account + a public URL. Native schedulers do the same job with zero setup.

## Every day (10 minutes per post)
- Reply to the first 10 comments with a question back. Pin one comment.
- Paste follower questions/doubts into `data/inbox.txt`, one per line. The idea engine prioritises them.

## Every 2 weeks
- Export analytics (TikTok Studio -> Analytics -> Download data) and run `saga learn export.csv`; read `double_down`, `stop_or_fix` and run the proposed experiments.
- When the Darija wording has needed no corrections for ~10 videos, set `workflow.review: risky` in `config/settings.yaml` to auto-approve low-risk series (never `vrai_faux`).

## If something fails
- Any stage can be re-run; results are cached (`data/cache`), so retries do not pay twice. `saga status` shows every video's state.
- "Clips still missing": `saga clips <video>` (automatic engines) or run the Kling skill.
- A clip looks wrong (hands, text, logo): delete `output/<id>/clips/<file>.mp4` and re-run `saga make <id>`; only that clip is regenerated.
