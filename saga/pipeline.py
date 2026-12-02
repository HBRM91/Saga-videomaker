"""One-shot orchestration: approved script -> voice -> clips -> captions -> render -> post pack."""
from __future__ import annotations

from . import api, captions, config, llm, package, render, store, visuals, voice


def make(proj: store.Project, force: bool = False, redo: bool = False, log=print) -> str:
    """Returns 'done', 'waiting-voice' (Jaouad's recording not imported yet) or 'waiting' (clips pending on an external engine)."""
    s = proj.script
    if s.get("approval") != "approved":
        raise SystemExit(f"{proj.id} is '{s.get('approval')}'. Read review.md then `saga approve {proj.id}`.")
    ledger = api.Ledger()
    st = config.settings()

    tlp = proj.path("voice", "timeline.json")
    if st["voice"]["provider"] == "human":
        if not tlp.exists() or not str(store.read_json(tlp).get("source", "")).startswith(("human", "native")):
            sheet = voice.teleprompter(proj)
            log("1/6 voice: waiting for Jaouad's recording")
            log(f"    teleprompter for his phone: {sheet}")
            log(f"    when you have the audio:  saga voice-import {proj.id} <audio file(s)>   then   saga make {proj.id}")
            return "waiting-voice"
        log("1/6 voice: Jaouad's recording")
    elif redo or not tlp.exists():
        log("1/6 voice-over (synthetic)"); voice.build(proj, ledger)
    jobs = visuals.plan_jobs(proj)
    est = visuals.estimate(proj, jobs)
    budget = st["budget"]["max_usd_per_video"]
    log(f"    estimate for generated clips + voice: ~${est['total_usd']}  (limit ${budget})")
    if est["total_usd"] > budget and not force:
        raise SystemExit(f"Estimated ${est['total_usd']} exceeds budget ${budget}. Shorten the script or use --force.")

    log("2/6 clips")
    pending = visuals.fulfil(proj, jobs, ledger, log=log)
    if pending:
        log(f"    {len(pending)} clip(s) waiting for an external engine: {', '.join(j['id'] for j in pending)}")
        log("    -> in Claude Code run the 'kling-fulfil' skill for this project, then `saga make` again.")
        return "waiting"

    log("3/6 captions"); captions.build(proj, ledger)
    log("4/6 render"); render.render(proj)
    log("5/6 subtitles (SRT/VTT per language)")
    langs = st.get("subtitles", {}).get("langs", [])
    captions.export_subtitles(proj, langs, ledger)
    for lang in st.get("subtitles", {}).get("burn", []):
        render.variant(proj, lang)
    log("6/6 post pack"); package.build(proj)
    proj.add_cost(llm.ledger().items); llm.ledger().items.clear()
    log(f"done: {proj.path('final.mp4')}   (spent ${proj.state['cost_usd']})")
    return "done"
