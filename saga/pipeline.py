"""One-shot orchestration: approved script -> voice -> clips -> captions -> render -> post pack."""
from __future__ import annotations

from . import api, captions, config, deliver, llm, package, render, shots, stills, store, visuals, voice


def make(proj: store.Project, force: bool = False, redo: bool = False, log=print, over_cap: bool = False) -> str:
    """Returns 'done', 'waiting-voice' (Jaouad's recording not imported yet), 'waiting' (clips pending on an external engine), 'waiting-shots' (paid b-roll without a shot spec), 'waiting-stills' (stills to make, check or approve), 'waiting-qa' (clips to check) or 'waiting-text' (session mode: Claude still has to write subtitles/post copy)."""
    s = proj.script
    if s.get("approval") != "approved":
        raise SystemExit(f"{proj.id} is '{s.get('approval')}'. Read review.md then `saga approve {proj.id}`.")
    ledger = api.Ledger()
    st = config.settings()
    warning = deliver.language_warning(s)
    if warning:
        log(warning)
    bad = shots.lint_script(s)
    if bad:
        raise SystemExit("shot linter:\n  - " + "\n  - ".join(bad))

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

    if stills.shot_scenes(s):
        plan = stills.check_cap(proj, jobs, over_cap)
        log(f"    Kling credits for this video: {plan['total']} (cap {plan['cap']}, already spent {plan['spent']})")

    log("2/6 clips")
    pending = visuals.fulfil(proj, jobs, ledger, log=log)
    if pending:
        for j in visuals.public(pending):
            log(f"    {j['id']}: {j.get('why', 'waiting')}")
        if any(j.get("needs_shot_spec") for j in pending):
            log(f"    -> write one shot spec per b-roll scene, then: saga shots {proj.id} file.json")
            return "waiting-shots"
        if any(j.get("blocked") == "still not approved" or j.get("why", "").startswith("awaiting human") for j in pending):
            log(f"    -> saga stills {proj.id} ; saga attach ; saga qa ; saga import-qa ; then a HUMAN approves (saga approve-stills)")
            return "waiting-stills"
        if any(j.get("why", "").startswith(("awaiting check", "check failed")) for j in pending):
            log(f"    -> saga qa {proj.id}")
            return "waiting-qa"
        log("    -> in Claude Code run the 'kling-fulfil' skill for this project, then `saga make` again.")
        return "waiting"

    log("3/6 captions"); captions.build(proj, ledger)
    stamp = render.fingerprint(proj, jobs)
    old = proj.state["stages"].get("render", {}).get("inputs")
    if redo or not proj.path("final.mp4").exists() or (old != stamp if old else render.newer_inputs(proj, jobs)):
        log("4/6 render"); render.render(proj)
    else:
        log("4/6 render (already done)")
    missing: list[str] = []
    langs = st.get("subtitles", {}).get("langs", [])
    log("5/6 subtitles (SRT/VTT per language)")
    try:
        captions.export_subtitles(proj, langs, ledger)
        for lang in st.get("subtitles", {}).get("burn", []):
            render.variant(proj, lang)
    except llm.NeedsSession:
        missing.append(f"subtitle translations for {langs}  ->  write subtitles JSON, then: saga import-subtitles {proj.id} file.json")
    reason = deliver.blocked(proj)
    if reason:
        deliver.discard(proj)
        log(f"    {reason}")
    else:
        log(f"    raw video + subtitle files + thumbnail: {deliver.build(proj)}")
    log("6/6 post pack")
    try:
        package.build(proj)
    except llm.NeedsSession:
        missing.append(f"post copy (TikTok/Instagram/YouTube)  ->  write copy JSON, then: saga import-package {proj.id} file.json")
    proj.add_cost(llm.ledger().items); llm.ledger().items.clear()
    if missing:
        log("    text still to be written by Claude in the session:")
        for m in missing:
            log("      - " + m)
        return "waiting-text"
    log(f"done: {proj.path('final.mp4') if reason else proj.path(deliver.FOLDER)}   (spent ${proj.state['cost_usd']})")
    return "done"
