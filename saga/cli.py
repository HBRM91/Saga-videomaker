"""`saga` command line. Typical week:  saga plan  ->  saga batch  ->  saga review  ->  saga approve --all  ->  saga batch"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import sys
from pathlib import Path

from . import __version__, bank, captions, config, db, deliver, ideas, learn, llm, pipeline, plan as planner, products, render as rnd, script as scr, shots as sh, stills, store, studio, visuals, voice


def _p(ref: str) -> store.Project:
    return store.Project.find(ref)


# ----------------------------------------------------------------------------------------------- commands
def cmd_doctor(a) -> None:
    ok = True

    def line(good: bool, msg: str, fix: str = "") -> None:
        nonlocal ok
        ok &= good
        print(("  OK   " if good else "  FIX  ") + msg + (f"   -> {fix}" if not good and fix else ""))

    line(bool(shutil.which("ffmpeg")), "ffmpeg", "install ffmpeg (needs libass + libfribidi + libharfbuzz for Arabic captions)")
    import subprocess
    cfgtxt = subprocess.run(["ffmpeg", "-hide_banner", "-buildconf"], capture_output=True, text=True).stdout if shutil.which("ffmpeg") else ""
    for lib in ("libass", "libfribidi", "libharfbuzz"):
        line(lib in cfgtxt, f"ffmpeg built with {lib}", "use a full ffmpeg build (apt install ffmpeg / brew install ffmpeg)")
    for f in ("NotoSansArabic-Bold.ttf", "NotoSans-Bold.ttf"):
        line((config.ROOT / "assets" / "fonts" / f).exists(), f"font {f}")
    st = config.settings()
    line(bool(config.env("OPENROUTER_API_KEY")) or st["llm"]["provider"] != "openrouter", "OPENROUTER_API_KEY set", "copy .env.example to .env")
    refs = [config.ROOT / r for r in st["visuals"]["avatar"]["references"]]
    line(all(r.exists() for r in refs), f"avatar reference image(s): {', '.join(r.name for r in refs)}", "put Jaouad's photo in assets/avatar/")
    music = list((config.ROOT / st["render"]["music_dir"]).glob("*.mp3")) if (config.ROOT / st["render"]["music_dir"]).exists() else []
    print(f"  info {len(music)} music track(s) in {st['render']['music_dir']} (optional; add royalty-free tracks for a background bed)")
    if config.env("OPENROUTER_API_KEY") and st["llm"]["provider"] == "openrouter":
        try:
            import requests
            r = requests.get("https://openrouter.ai/api/v1/credits", headers={"Authorization": f"Bearer {config.env('OPENROUTER_API_KEY')}"}, timeout=20)
            d = r.json()["data"]
            left = d["total_credits"] - d["total_usage"]
            line(left >= 1.0, f"OpenRouter credit left: ${left:.2f}", "top up at openrouter.ai/settings/credits (audio calls need >= $0.50)")
        except Exception as e:
            print(f"  info could not read OpenRouter credit ({e})")
    print("\nAll good." if ok else "\nSome items need attention (see FIX lines).")


def cmd_ideas(a) -> None:
    if a.list:
        print(ideas.format_list(ideas.load_all(), a.limit))
        return
    new = ideas.generate(n=a.n, theme=a.theme, series_key=a.series)
    print(f"{len(new)} new ideas (best first):\n")
    print(ideas.format_list(new, a.limit))


def cmd_plan(a) -> None:
    start = dt.date.fromisoformat(a.start) if a.start else None
    print(planner.format_plan(planner.make_plan(start, ensure_ideas=not a.no_ideas)))


def cmd_script(a) -> None:
    if a.idea:
        idea = ideas.pick(a.idea)
    else:
        if not a.topic:
            raise SystemExit("give an idea id or --topic")
        idea = {"series": a.series or "test_du_chef", "working_title": a.topic, "angle": a.topic, "claim_risk": "medium", "id": None}
    proj = scr.write(idea, a.lang, skip_factcheck=a.skip_factcheck)
    if idea.get("id"):
        ideas.set_status(idea["id"], "scripted", proj.id)
    print(f"Script ready: {proj.id}\n  read:    {proj.path('review.md')}\n  approve: saga approve {proj.id}")


def _queue() -> list[store.Project]:
    return [p for p in store.Project.all() if p.script.get("approval") == "pending"]


def cmd_review(a) -> None:
    q = _queue()
    if not q:
        print("Nothing waiting for review.")
        return
    md = ["# Review queue", ""]
    for p in q:
        s = p.script
        fc = (s.get("factcheck") or {}).get("verdict", "n/a")
        md += [f"## {p.id}", f"series {s['series']} | fact-check: {fc} | risk: {(s.get('idea') or {}).get('claim_risk')}", ""]
        md += [f"{i}. [{sc['visual']}] {sc['text']}" for i, sc in enumerate(s["scenes"], 1)] + ["", f"-> `saga approve {p.id}`", ""]
    out = config.DATA_DIR / "review_queue.md"
    config.ensure_dirs()
    out.write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))
    print(f"(also saved to {out})")


def cmd_approve(a) -> None:
    targets = _queue() if a.all else [_p(a.project)]
    for p in targets:
        scr.approve(p, force=a.force, legacy_broll=a.legacy_broll)
        print(f"approved {p.id}")


def cmd_make(a) -> None:
    pipeline.make(_p(a.project), force=a.force, redo=a.redo, over_cap=a.over_cap)


def _load_json(path: str):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def cmd_import_script(a) -> None:
    idea = ideas.pick(a.idea) if a.idea else None
    proj = scr.import_script(_load_json(a.file), idea)
    if idea:
        ideas.set_status(idea["id"], "scripted", proj.id)
    s = proj.script
    print(f"Script imported: {proj.id}  ({scr.est_seconds(s)} s, status {s['approval']})")
    for w in s["lint"]["warnings"]:
        print("  warning:", w)
    print(f"  review: {proj.path('review.md')}\n  approve: saga approve {proj.id}")


def cmd_import_ideas(a) -> None:
    raw = _load_json(a.file)
    added = ideas.register(raw if isinstance(raw, list) else raw.get("ideas", []))
    print(f"{len(added)} ideas added\n" + ideas.format_list(added))


def cmd_import_package(a) -> None:
    from . import package
    p = _p(a.project)
    copy = _load_json(a.file)
    errors, warnings = package.lint_copy(copy, p.script["series"])
    if errors:
        raise SystemExit("Texte de publication refusé :\n  - " + "\n  - ".join(errors))
    store.write_json(p.path("post_copy.json"), copy)
    if p.path("final.mp4").exists():
        package.build(p)                                  # prints the warnings
        print(f"post pack written: {p.path('post.md')}")
    else:
        for w in warnings:
            print("  attention :", w)
        print("copy saved; the pack is built when the video is rendered (saga make)")


def cmd_published(a) -> None:
    from . import package
    p = _p(a.project)
    e = package.publish(p, a.url, a.ai_label == "oui", Path(a.caption_file).read_text(encoding="utf-8-sig"), a.music)
    print(f"publication notée : {p.path('publish.json')}")
    if e["ai_label_required"] and not e["ai_label"]:
        print("  ! étiquette IA manquante : l'activer maintenant sur la publication")
    if e["caption_differs"]:
        print("  ! la légende publiée diffère du pack")


def cmd_precheck(a) -> None:
    from . import package
    res = package.precheck(Path(a.video), Path(a.caption) if a.caption else None)
    for e in res["errors"]:
        print("ERREUR    ", e)
    for w in res["warnings"]:
        print("attention ", w)
    print(f"Planche contact : {res['sheet']}\nÀ vérifier par une personne (oui / non) :")
    for q in package.QUESTIONS:
        print("  -", q)
    if res["errors"]:
        sys.exit(1)


def cmd_import_subtitles(a) -> None:
    p = _p(a.project)
    sub = p.path("subtitles")
    sub.mkdir(exist_ok=True)
    cache = store.read_json(sub / "translations.json", {})
    cache.update(_load_json(a.file))
    store.write_json(sub / "translations.json", cache)
    done = captions.export_subtitles(p, list(cache))
    print("subtitles written for:", ", ".join(done), f"-> {sub}")
    deliver.refresh(p)


def cmd_lint(a) -> None:
    target = Path(a.target)
    data = _load_json(a.target) if target.suffix == ".json" and target.exists() else _p(a.target).script
    err, warn = scr.lint(data)
    print(f"{scr.est_seconds(data)} s estimated")
    for e in err:
        print("ERROR  ", e)
    for w in warn:
        print("warning", w)
    if not err and not warn:
        print("OK")
    sys.exit(1 if err else 0)


def cmd_record(a) -> None:
    p = _p(a.project)
    sheet = voice.teleprompter(p)
    print(f"Teleprompter page (open it on the phone): {sheet}\nPlain text: {p.path('recording', 'script.txt')}")


def cmd_voice_import(a) -> None:
    p = _p(a.project)
    if a.native:
        tl = voice.import_native(p, [Path(f) for f in a.native])
    elif not a.audio:
        raise SystemExit("give the audio file(s), or --native <talking clips> for a guide cut")
    else:
        tl = voice.import_recording(p, [Path(f) for f in a.audio])
    print(f"Imported {tl['total']}s of recording ({tl['source']}); scene cuts at "
          + ", ".join(f"{sc['start']:.1f}s" for sc in tl["scenes"]) + (f"; {tl['match_ratio']:.0%} of the script words matched" if "match_ratio" in tl else ""))
    print(f"Next: saga make {p.id}")


def cmd_subtitles(a) -> None:
    p = _p(a.project)
    langs = [x for x in a.langs.split(",") if x]
    done = captions.export_subtitles(p, langs)
    print("subtitles written for:", ", ".join(done), f"-> {p.path('subtitles')}")
    for lang in [x for x in (a.burn or "").split(",") if x]:
        print("burned:", rnd.variant(p, lang))
    deliver.refresh(p)


def cmd_render(a) -> None:
    p = _p(a.project)
    captions.build(p)
    print(rnd.render(p))
    deliver.refresh(p)


def cmd_deliver(a) -> None:
    print(deliver.build(_p(a.project)))


def cmd_clips(a) -> None:
    p = _p(a.project)
    pend = visuals.fulfil(p)
    print("all clips ready" if not pend else f"waiting on external engine: {[j['id'] for j in pend]}")


def cmd_jobs(a) -> None:
    p = _p(a.project)
    jobs = visuals.plan_jobs(p)
    if stills.shot_scenes(p.script):
        stills.gate(p)
        stills.check_cap(p, jobs, a.over_cap)
    _done, pend = visuals.status(p, jobs)
    print(json.dumps({"project": p.id, "dir": str(p.dir), "pending": visuals.public(pend)}, ensure_ascii=False, indent=2))


def cmd_cost(a) -> None:
    p = _p(a.project)
    jobs = visuals.plan_jobs(p)
    est = visuals.estimate(p, jobs)
    if stills.shot_scenes(p.script):
        est["kling_credits"] = stills.credit_plan(p, jobs)
    print(json.dumps(est, indent=2))


def cmd_fiche(a) -> None:
    bad = 0
    for f in a.files:
        err = sh.validate_fiche(_load_json(f))
        bad += bool(err)
        print(f"{f}: " + ("OK" if not err else "\n  - " + "\n  - ".join(err)))
    if bad:
        sys.exit(1)


def cmd_product(a) -> None:
    if a.action == "search":
        if not a.words:
            raise SystemExit('saga product search "lait UHT" [--save slug]')
        result = products.search_formats(" ".join(a.words))
        if a.save:
            print("saved:", products.save_search(a.save, result))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print("Net contents only: find each size on a manufacturer or shop page and write it, with the quoted line, "
              "in docs/products/<category>.json")
        return
    slugs = a.words or products.categories()
    bad = 0
    for slug in slugs:
        path = products.folder() / f"{slug}.json"
        c = _load_json(str(path))
        err = products.validate_category(c)
        bad += bool(err)
        print(f"{slug}: " + ("OK" if not err else "\n  - " + "\n  - ".join(err)))
        for f in c.get("formats", []) if not err else []:
            print("    " + products.size_fr(f"{slug}/{f['id']}"))
        if a.online:
            print("\n".join("    " + line for line in products.check_online(c)))
    if bad:
        sys.exit(1)


def cmd_shots(a) -> None:
    p = _p(a.project)
    for w in scr.apply_shots(p, _load_json(a.file)["scenes"]):
        print("  warning:", w)
    plan = stills.credit_plan(p, visuals.plan_jobs(p))
    print(f"shot specs attached to {p.id}: {plan['total']} Kling credits (cap {plan['cap']})")


def cmd_stills(a) -> None:
    p = _p(a.project)
    print(json.dumps({"project": p.id, "dir": str(p.dir), "pending": stills.still_jobs(p, a.over_cap)}, ensure_ascii=False, indent=2))


def cmd_attach(a) -> None:
    print(stills.attach(_p(a.project), a.job, Path(a.file)))


def cmd_qa(a) -> None:
    p = _p(a.project)
    todo = stills.qa(p)
    out = {"project": p.id, "to_check": todo}
    if stills.shot_scenes(p.script) and (p.path("stills.json").exists() or p.path("clips").is_dir()):
        sheet, code = stills.contact_sheet(p)
        out.update(contact_sheet=str(sheet), sheet_code=code)
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_import_qa(a) -> None:
    for job, verdict in stills.import_qa(_p(a.project), _load_json(a.file)).items():
        print(f"{job}: {verdict}")


def cmd_approve_stills(a) -> None:
    print(f"{stills.approve(_p(a.project), a.sheet, a.by)} approved by {a.by}")


def cmd_batch(a) -> None:
    plan = planner.load()
    if not plan:
        raise SystemExit("No plan. Run `saga plan` first.")
    policy = a.auto_approve or config.settings().get("workflow", {}).get("review", "always")
    for e in plan:
        if e["status"] in ("done", "needs-idea"):
            continue
        if not e.get("project"):
            idea = ideas.pick(e["idea_id"])
            proj = scr.write(idea)
            ideas.set_status(idea["id"], "scripted", proj.id)
            e["project"], e["status"] = proj.id, "scripted"
            planner.save(plan)
        proj = _p(e["project"])
        s = proj.script
        fc = (s.get("factcheck") or {}).get("verdict")
        lint_ok = not (s.get("lint") or {}).get("errors")
        risk = (s.get("idea") or {}).get("claim_risk", "high")
        if s.get("approval") == "pending":
            if (policy == "all" and fc == "pass" and lint_ok) or (policy == "risky" and fc == "pass" and lint_ok and risk == "low"):
                scr.approve(proj)
        if proj.script.get("approval") != "approved":
            print(f"  [{e['date']}] {proj.id}: waiting for your review (saga review)")
            continue
        print(f"  [{e['date']}] making {proj.id}")
        res = pipeline.make(proj)
        e["status"] = {"done": "done", "waiting": "waiting-clips"}.get(res, res)
        planner.save(plan)


def cmd_localize(a) -> None:
    out = scr.localize(_p(a.project), a.to)
    print(f"Localized script: {out.id}  (review, approve, make)")


def cmd_learn(a) -> None:
    res = learn.ingest(Path(a.csv))
    print(res["note"])
    for r in res["reels"]:
        figures = [f"{name} {r[k] * 100:.3g} %" + (f" ({r['vs_median'][k]})" if k in r["vs_median"] else "")
                   for k, name in (("sends_per_reach", "envois/portée"), ("likes_per_reach", "j'aime/portée"),
                                   ("watch_ratio", "visionnage/durée")) if r[k] is not None]
        if figures:
            print(f"  - {r['title'][:50]} : " + ", ".join(figures))
    if res["no_ai_label"]:
        print("Sans étiquette IA : " + " ; ".join(t[:60] for t in res["no_ai_label"]))
    print(json.dumps(res["analysis"], ensure_ascii=False, indent=2))


MUSIC_MOODS = [
    "warm light acoustic guitar with soft percussion, gentle groove",
    "calm kitchen-table lo-fi with soft keys and brushed drums, relaxed",
    "upbeat but discreet pizzicato strings and light claps, curious, investigative",
    "soft oud and light hand percussion, warm Mediterranean feel, subtle",
]


def cmd_music(a) -> None:
    from . import api
    out = config.ROOT / config.settings()["render"]["music_dir"]
    out.mkdir(parents=True, exist_ok=True)
    g = api.Gemini()
    for i in range(a.n):
        mood = MUSIC_MOODS[i % len(MUSIC_MOODS)]
        data = g.music(f"Instrumental background music for a 35-second food-expert short video: {mood}; no vocals, "
                       "unobtrusive under a speaking voice, no sharp transients, clean ending.")
        f = out / f"bed_{dt.date.today():%Y%m%d}_{i + 1}.mp3"
        f.write_bytes(data)
        print("created", f)


def cmd_bank(a) -> None:
    picked = bank.build_ideas(a.n, reuse=a.reuse)
    print(f"{len(picked)} ideas selected")
    items = bank.build_scripts(picked, workers=a.workers) if not a.skip_scripts else [{"idea": i, "project": None} for i in picked]
    res = bank.export(items, Path(a.out))
    print(res)


def cmd_studio(a) -> None:
    print(studio.export(Path(a.out)))


def cmd_db(a) -> None:
    if a.query:
        for sid, title in db.search(" ".join(a.query)):
            print(f"{sid:<8} {title}")
    else:
        print(db.build())


def cmd_load_bank(a) -> None:
    lang = a.lang or deliver.voice_lang()
    print(f"{bank.load_bank(Path(a.bundle), lang, a.rank)} scripts loaded as projects (pending approval), voice: {lang}")


def cmd_status(a) -> None:
    from . import package
    for p in store.Project.all():
        s, st = p.script, p.state
        stages = ",".join(k for k, v in st["stages"].items() if v.get("status") == "done")
        print(f"{p.id:<52} {s['series']:<16} {s['language']:<4} {s.get('approval'):<9} ${st['cost_usd']:<6} [{stages}]")
        for flag in package.publish_flags(p):
            print(f"    ! {flag}")


# ----------------------------------------------------------------------------------------------- parser
def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="saga", description="Chef Jaouad video studio")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_):
        sp = sub.add_parser(name, help=help_)
        sp.set_defaults(fn=fn)
        return sp

    add("doctor", cmd_doctor, "check ffmpeg, fonts, keys, credit")
    sp = add("ideas", cmd_ideas, "generate / list ranked video ideas")
    sp.add_argument("-n", type=int, default=12); sp.add_argument("--theme"); sp.add_argument("--series")
    sp.add_argument("--list", action="store_true"); sp.add_argument("--limit", type=int, default=30)
    sp = add("plan", cmd_plan, "plan next week (series, idea, time)")
    sp.add_argument("--start"); sp.add_argument("--no-ideas", action="store_true")
    sp = add("script", cmd_script, "write + fact-check a script")
    sp.add_argument("idea", nargs="?"); sp.add_argument("--topic"); sp.add_argument("--series"); sp.add_argument("--lang")
    sp.add_argument("--skip-factcheck", action="store_true")
    add("review", cmd_review, "show scripts waiting for approval")
    sp = add("approve", cmd_approve, "approve a script (or --all)")
    sp.add_argument("project", nargs="?"); sp.add_argument("--all", action="store_true"); sp.add_argument("--force", action="store_true")
    sp.add_argument("--legacy-broll", action="store_true", help="allow paid b-roll without shot specs for this video (human decision)")
    sp = add("make", cmd_make, "voice -> clips -> captions -> render -> post pack")
    sp.add_argument("project"); sp.add_argument("--force", action="store_true"); sp.add_argument("--redo", action="store_true")
    sp.add_argument("--over-cap", action="store_true", help="exceed the Kling credit cap of this video")
    sp = add("import-script", cmd_import_script, "session mode: import a script JSON written by Claude (lint + review file)")
    sp.add_argument("file"); sp.add_argument("--idea", help="idea id this script fulfils")
    sp = add("import-ideas", cmd_import_ideas, "session mode: import ideas written by Claude (dedupe + score)"); sp.add_argument("file")
    sp = add("import-package", cmd_import_package, "session mode: import post copy written by Claude"); sp.add_argument("project"); sp.add_argument("file")
    sp = add("import-subtitles", cmd_import_subtitles, "session mode: import subtitle translations written by Claude")
    sp.add_argument("project"); sp.add_argument("file")
    sp = add("lint", cmd_lint, "lint a script (project or .json file)"); sp.add_argument("target")
    sp = add("record", cmd_record, "teleprompter page for Jaouad's voice-over"); sp.add_argument("project")
    sp = add("voice-import", cmd_voice_import, "import Jaouad's recording (1 file = whole script, or 1 file per scene)")
    sp.add_argument("project"); sp.add_argument("audio", nargs="*")
    sp.add_argument("--native", nargs="+", help="guide cut: talking clips generated with their own speech (e.g. Kling), in script order")
    sp = add("subtitles", cmd_subtitles, "write SRT/VTT/ASS per language (+ optional burned-in versions)")
    sp.add_argument("project"); sp.add_argument("--langs", default="fr,en"); sp.add_argument("--burn", help="comma list, e.g. fr,en")
    sp = add("render", cmd_render, "re-render final.mp4 / final_clean.mp4"); sp.add_argument("project")
    sp = add("deliver", cmd_deliver, "rebuild livraison/: raw video, subtitle files, thumbnail (free)"); sp.add_argument("project")
    sp = add("clips", cmd_clips, "generate pending clips only"); sp.add_argument("project")
    sp = add("jobs", cmd_jobs, "list pending clip jobs (for the Kling fulfil skill)"); sp.add_argument("project")
    sp.add_argument("--over-cap", action="store_true", help="exceed the Kling credit cap of this video")
    sp = add("cost", cmd_cost, "estimate the generation cost"); sp.add_argument("project")
    sp = add("fiche", cmd_fiche, "validate product fiche(s)"); sp.add_argument("files", nargs="+")
    sp = add("product", cmd_product, "real pack formats: search them, check the catalogue")
    sp.add_argument("action", choices=["search", "check"]); sp.add_argument("words", nargs="*")
    sp.add_argument("--save", help="keep the search result as evidence under this category slug")
    sp.add_argument("--online", action="store_true", help="open each cited page and look for the quote")
    sp = add("shots", cmd_shots, "attach shot specs to a project and lint them"); sp.add_argument("project"); sp.add_argument("file")
    sp = add("stills", cmd_stills, "stills to generate: prompt, pinned engine args, checklist"); sp.add_argument("project")
    sp.add_argument("--over-cap", action="store_true", help="exceed the Kling credit cap of this video")
    sp = add("attach", cmd_attach, "attach a generated still (png/jpg) or clip (mp4) to a job")
    sp.add_argument("project"); sp.add_argument("job"); sp.add_argument("file")
    sp = add("qa", cmd_qa, "checklist for attached stills and clips"); sp.add_argument("project")
    sp = add("import-qa", cmd_import_qa, "record checklist answers"); sp.add_argument("project"); sp.add_argument("file")
    sp = add("approve-stills", cmd_approve_stills, "HUMAN step: approve the checked stills and real footage"); sp.add_argument("project")
    sp.add_argument("--sheet", required=True, help="code printed on the contact sheet the person looked at")
    sp.add_argument("--by", required=True, help="who approved")
    sp = add("batch", cmd_batch, "run the whole weekly plan")
    sp.add_argument("--auto-approve", choices=["always", "risky", "all"], help="approval policy for this run")
    sp = add("localize", cmd_localize, "adapt a script to another language")
    sp.add_argument("project"); sp.add_argument("--to", required=True, choices=["fr", "en", "ary", "ar"])
    sp = add("learn", cmd_learn, "ingest analytics CSV and update learnings"); sp.add_argument("csv")
    sp = add("music", cmd_music, "generate original background music beds (needs GEMINI_API_KEY)"); sp.add_argument("-n", type=int, default=4)
    sp = add("bank", cmd_bank, "generate N ranked ideas + full fact-checked scripts + a French document for Jaouad")
    sp.add_argument("-n", type=int, default=50); sp.add_argument("--workers", type=int, default=5)
    sp.add_argument("--out", default="docs/bank"); sp.add_argument("--skip-scripts", action="store_true")
    sp.add_argument("--reuse", action="store_true", help="curate from the candidates already in the bank (no new idea generation)")
    sp = add("load-bank", cmd_load_bank, "recreate projects from a banque.json bundle (French voice by default, --lang ary for Darija; --rank N: only those)")
    sp.add_argument("bundle"); sp.add_argument("--lang", choices=["fr", "ary"], default=None); sp.add_argument("--rank", type=int, nargs="*", default=None)
    sp = add("studio", cmd_studio, "validate docs/studio/studio.json and write the web studio data (docs/bank/site/studio.json)")
    sp.add_argument("--out", default="docs/bank/site")
    sp = add("db", cmd_db, "rebuild the database of every script in the website (`saga db <words>` searches it)")
    sp.add_argument("query", nargs="*")
    sp = add("published", cmd_published, "record what was really published (publish.json)"); sp.add_argument("project")
    sp.add_argument("--url", required=True); sp.add_argument("--ai-label", required=True, choices=["oui", "non"])
    sp.add_argument("--caption-file", required=True, help="text file with the caption as published"); sp.add_argument("--music")
    sp = add("precheck", cmd_precheck, "check any final MP4 (+ caption) and write a contact sheet"); sp.add_argument("video")
    sp.add_argument("--caption", help="text file with the caption to publish")
    add("status", cmd_status, "list all videos and their state")

    a = ap.parse_args(argv)
    if a.cmd == "approve" and not (a.all or a.project):
        ap.error("approve needs a project or --all")
    try:
        a.fn(a)
    except llm.NeedsSession as e:
        print(f"\nSESSION MODE: {e}\n(In a Claude Code session, Claude writes this text and imports it with the saga import-* commands.)")
        sys.exit(3)
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    main()
