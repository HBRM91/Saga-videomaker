"""One-shot orchestration: approved script -> voice -> clips -> captions -> render -> post pack."""
from __future__ import annotations

from . import api, captions, config, llm, package, render, script as scr, store, visuals, voice


def make(proj: store.Project, force: bool = False, redo: bool = False, log=print) -> str:
    """Returns 'done' or 'waiting' (clips pending on an external engine such as Kling via Claude Code)."""
    s = proj.script
    if s.get("approval") != "approved":
        raise SystemExit(f"{proj.id} is '{s.get('approval')}'. Read review.md then `saga approve {proj.id}`.")
    ledger = api.Ledger()

    if redo or not proj.path("voice", "timeline.json").exists():
        log("1/5 voice-over"); voice.build(proj, ledger)
    jobs = visuals.plan_jobs(proj)
    est = visuals.estimate(proj, jobs)
    budget = config.settings()["budget"]["max_usd_per_video"]
    log(f"    estimate for generated clips + voice: ~${est['total_usd']}  (limit ${budget})")
    if est["total_usd"] > budget and not force:
        raise SystemExit(f"Estimated ${est['total_usd']} exceeds budget ${budget}. Shorten the script or use --force.")

    log("2/5 clips")
    pending = visuals.fulfil(proj, jobs, ledger, log=log)
    if pending:
        log(f"    {len(pending)} clip(s) waiting for an external engine: {', '.join(j['id'] for j in pending)}")
        log("    -> in Claude Code run the 'kling-fulfil' skill for this project, then `saga make` again.")
        return "waiting"

    log("3/5 captions"); captions.build(proj, ledger)
    log("4/5 render"); render.render(proj)
    log("5/5 post pack"); package.build(proj)
    proj.add_cost(llm.ledger().items); llm.ledger().items.clear()
    log(f"done: {proj.path('final.mp4')}   (spent ${proj.state['cost_usd']})")
    return "done"
