"""Stills-first gate: attach a still or clip, answer the checklist, then a human approves.

Files per project: stills/sNN.png + stills.json ; clips/sNN.mp4 + clips/sNN.json (sidecar) ; credits.json (spend).
Everything fails closed: a changed spec, a replaced file, a missing answer or a single 'no' blocks the video.
The approval is a procedure, not a lock: nothing technical stops someone from running approve-stills unseen. The
sheet code ties an approval to exactly the images that were on the contact sheet, and records who gave it.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import shutil
from pathlib import Path

from . import config, credits, media, products, shots, store

IMAGES = (".png", ".jpg", ".jpeg", ".webp")


def sha(data: bytes | str) -> str:
    return hashlib.sha1(data.encode() if isinstance(data, str) else data).hexdigest()[:16]


def sid(n: int) -> str:
    return f"s{n:02d}"


def shot_scenes(script: dict) -> list[tuple[int, dict]]:
    return [(i, sc["shot"]) for i, sc in enumerate(script.get("scenes", []), 1) if sc.get("shot")]


def gate(proj: store.Project) -> None:
    """Checked before anything that costs credits or records an approval."""
    s = proj.script
    if s.get("approval") != "approved":
        raise SystemExit(f"{proj.id} is '{s.get('approval')}': the script is approved (saga approve) before any credit is spent.")
    bad = shots.lint_script(s)
    if bad:
        raise SystemExit("shot linter:\n  - " + "\n  - ".join(bad))


def spec_hash(shot: dict) -> str:
    """Everything that was looked at when the still was approved (the camera move is free and may change)."""
    spec = {k: v for k, v in shot.items() if k != "camera"}
    prompt = shots.still_prompt(shot) if shot.get("mode") != "real" else shot.get("film_note_fr", "")
    refs = [*shots.formats_of(shot), *(o["ref"] for o in shot.get("objects", []) if o.get("ref"))] if shot.get("mode") != "real" else []
    sizes = [{k: f.get(k) for k in ("pack", "size_basis", "size_mm")} for f in (products.get(r)[1] for r in refs)]     # shown to the approver
    return sha(f"{credits.kling()['image_model']}|{prompt}|{json.dumps([spec, sizes], sort_keys=True, ensure_ascii=False)}")


def ledger(proj: store.Project) -> dict:
    return store.read_json(proj.path("stills.json"), {})


def save_ledger(proj: store.Project, data: dict) -> None:
    store.write_json(proj.path("stills.json"), data)


def current(proj: store.Project, n: int, shot: dict) -> dict | None:
    """The ledger entry of scene n if its still exists and still matches the shot spec."""
    e = ledger(proj).get(sid(n))
    p = proj.path("stills", f"{sid(n)}.png")
    if not e or not p.exists() or e["spec_hash"] != spec_hash(shot) or e["sha1"] != sha(p.read_bytes()):
        return None
    return e


def approved_still(proj: store.Project, n: int, shot: dict) -> Path | None:
    e = current(proj, n, shot)
    return proj.path("stills", f"{sid(n)}.png") if e and e.get("verdict") == "pass" and e.get("approved") else None


def sidecar(path: Path) -> dict | None:
    return store.read_json(path.with_suffix(".json"))


def registered(path: Path, key: str) -> dict | None:
    """The sidecar, only if it was written for exactly this file and this job."""
    side = sidecar(path)
    if not side or not path.exists() or side.get("key") != key or side.get("sha") != sha(path.read_bytes()):
        return None
    return side


# ------------------------------------------------------------------------------------------ credits
def spending(proj: store.Project) -> list[dict]:
    return store.read_json(proj.path("credits.json"), [])


def record_spend(proj: store.Project, job: str, kind: str, digest: str, cost: int) -> None:
    log = spending(proj)
    if not any(x["job"] == job and x["kind"] == kind and x["sha"] == digest for x in log):
        log.append({"job": job, "kind": kind, "sha": digest, "credits": cost, "at": dt.datetime.now().isoformat(timespec="seconds")})
        store.write_json(proj.path("credits.json"), log)


def credit_plan(proj: store.Project, jobs: list[dict]) -> dict:
    """Credits already recorded (every attached generation, re-rolls included) plus what is still to generate.
    Generations that were never attached are not known here: attach or note every one of them."""
    spent = sum(x["credits"] for x in spending(proj))
    rows = [{"job": "already spent", "credits": spent}] if spent else []
    todo = [sid(n) for n, s in shot_scenes(proj.script) if s["mode"] != "real" and not current(proj, n, s)]
    if todo:
        rows.append({"job": "stills", "count": len(todo), "credits": len(todo) * credits.image_args()["credits"]})
    for j in jobs:
        if j.get("mode") == "i2v" and _to_buy(proj, j):
            rows.append({"job": j["id"], "seconds": j["planned_seconds"], "credits": j["planned_credits"]})
    return {"total": sum(r["credits"] for r in rows), "spent": spent, "rows": rows, "cap": int(credits.kling()["max_credits_per_video"])}


def _to_buy(proj: store.Project, job: dict) -> bool:
    """A motion clip is still to be paid for: none yet, stale, too short, or its check failed (a re-roll)."""
    clip = proj.path(job["out"])
    side = registered(clip, job["key"])
    return not side or side.get("verdict") == "fail" or too_short(clip, job)


def check_cap(proj: store.Project, jobs: list[dict], over_cap: bool = False) -> dict:
    """Refuses a purchase that would pass the cap. A video with nothing left to buy is never blocked."""
    plan = credit_plan(proj, jobs)
    if plan["total"] > plan["spent"]:
        credits.check_cap(plan["total"], over_cap)
    return plan


# ------------------------------------------------------------------------------------------ stills
def still_jobs(proj: store.Project, over_cap: bool = False) -> list[dict]:
    """Stills still to be generated (no spec-matching file yet)."""
    from . import visuals
    gate(proj)
    check_cap(proj, visuals.plan_jobs(proj), over_cap)
    out = []
    for n, shot in shot_scenes(proj.script):
        if shot["mode"] != "real" and not current(proj, n, shot):
            out.append({"id": sid(n), "scene": n, "prompt": shots.still_prompt(shot), "engine_args": credits.image_args(),
                        "out": f"stills/{sid(n)}.png", "checklist": shots.checklist(shot, "still", first=n == 1)})
    return out


def attach(proj: store.Project, job: str, src: Path, jobs: list[dict] | None = None) -> str:
    """png/jpg -> the still of that scene. mp4 -> the clip of that job (also copied to the shared cache).
    The credits are recorded even when the file is then refused: they are spent."""
    src = Path(src)
    if not src.exists():
        raise SystemExit(f"no such file: {src}")
    gate(proj)
    by_scene = {sid(n): (n, s) for n, s in shot_scenes(proj.script)}
    if src.suffix.lower() in IMAGES:
        if job not in by_scene or by_scene[job][1]["mode"] == "real":
            raise SystemExit(f"{job} has no still (it is not a still or i2v shot)")
        out = proj.path("stills", f"{job}.png")
        out.parent.mkdir(exist_ok=True)
        data = src.read_bytes()
        again = src.resolve() == out.resolve() and any(x["job"] == job and x["kind"] == "still" for x in spending(proj))
        if src.resolve() != out.resolve():
            media.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-frames:v", "1", str(out)])
        if not again:        # re-attaching the picture already in place (after a spec change) costs nothing
            record_spend(proj, job, "still", sha(data), credits.image_args()["credits"])
        entries = ledger(proj)
        entries[job] = {"spec_hash": spec_hash(by_scene[job][1]), "sha1": sha(out.read_bytes()), "verdict": None, "approved": False}
        save_ledger(proj, entries)
        return str(out)
    from . import visuals
    jobs = jobs or visuals.plan_jobs(proj)
    j = next((x for x in jobs if x["id"] == job), None)
    if not j:
        raise SystemExit(f"no job '{job}' (jobs: {', '.join(x['id'] for x in jobs)})")
    if j["mode"] == "still":
        raise SystemExit(f"{job} is a still shot: its clip is made by ffmpeg from the approved still, not attached")
    if j["mode"] == "i2v":
        if j.get("blocked"):
            raise SystemExit(f"{job}: {j['blocked']}")
        record_spend(proj, job, "clip", sha(src.read_bytes()), j["planned_credits"])
    out = proj.path(j["out"])
    out.parent.mkdir(parents=True, exist_ok=True)
    if src.resolve() != out.resolve():
        shutil.copy(src, out)
    args = j.get("engine_args") or {}
    store.write_json(out.with_suffix(".json"), {"key": j["key"], "sha": sha(out.read_bytes()), "model": args.get("model"),
                                                "credits": args.get("credits"), "verdict": None})
    if too_short(out, j):
        raise SystemExit(f"{job}: the clip is {media.duration(out):.1f} s but the line needs {j['need']:.1f} s (credits recorded)")
    if j["mode"] == "i2v":       # real footage stays in its project
        cp = config.CACHE_DIR / "clips" / f"{j['key']}.mp4"
        cp.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(out, cp)
    return str(out)


def too_short(clip: Path, job: dict) -> bool:
    return media.duration(clip) * 1.25 < job["need"] - 0.3        # the renderer may slow a clip by 1.25x


# ------------------------------------------------------------------------------------------ checks and approval
def qa(proj: store.Project) -> list[dict]:
    """What has a file waiting for its checklist. A file dropped by hand is not listed: use attach."""
    from . import visuals
    jobs = {j["scene"]: j for j in visuals.plan_jobs(proj) if "scene" in j}
    items = []
    for n, shot in shot_scenes(proj.script):
        e = current(proj, n, shot)
        if e and e["verdict"] != "pass":
            items.append({"id": sid(n), "stage": "still", "file": str(proj.path("stills", f"{sid(n)}.png")),
                          "checklist": shots.checklist(shot, "still", first=n == 1)})
        if shot["mode"] in ("i2v", "real"):
            clip = proj.path(jobs[n]["out"])
            side = registered(clip, jobs[n]["key"])
            if side and side.get("verdict") != "pass":
                items.append({"id": sid(n), "stage": "clip", "file": str(clip), "frames": str(_frames(proj, clip)),
                              "checklist": shots.checklist(shot, "clip")})
    return items


def _frames(proj: store.Project, clip: Path) -> Path:
    """4 frames (start, 40 %, 80 %, end) side by side for the clip check."""
    d = media.duration(clip)
    out = proj.path("qa", f"{clip.stem}.png")
    out.parent.mkdir(exist_ok=True)
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for t in (0.05, d * 0.4, d * 0.8, max(d - 0.15, 0.05)):
        cmd += ["-ss", f"{t:.2f}", "-i", str(clip)]
    fc = "".join(f"[{i}:v]scale=360:-2,trim=end_frame=1[v{i}];" for i in range(4)) + "[v0][v1][v2][v3]hstack=inputs=4"
    media.run(cmd + ["-filter_complex", fc, "-frames:v", "1", str(out)])
    return out


def import_qa(proj: store.Project, data: dict) -> dict[str, str]:
    """data = {"s01": {"stage": "still"|"clip", "answers": {"q1": true, ...}}}. Returns a verdict per item."""
    gate(proj)
    todo = {(x["id"], x["stage"]): x for x in qa(proj)}
    result: dict[str, str] = {}
    for job, v in data.items():
        item = todo.get((job, v.get("stage")))
        if not item:
            raise SystemExit(f"nothing to check for {job} ({v.get('stage')})")
        answers = v.get("answers", {})
        failed = [q["question"] for q in item["checklist"] if answers.get(q["id"]) is not True]
        verdict = "fail" if failed else "pass"
        result[job] = "fail: " + " | ".join(failed) if failed else "pass"
        if item["stage"] == "still":
            entries = ledger(proj)
            entries[job].update(verdict=verdict, failed=failed, approved=False)
            save_ledger(proj, entries)
        else:
            clip = Path(item["file"])
            side = sidecar(clip)
            side.update(verdict=verdict, failed=failed, approved=False)
            store.write_json(clip.with_suffix(".json"), side)
    return result


def _approvable(proj: store.Project) -> list[tuple[str, str, Path, str]]:
    """(id, kind, file, state) of everything a human looks at: stills, and Jaouad's real footage."""
    from . import visuals
    jobs = {j["scene"]: j for j in visuals.plan_jobs(proj) if "scene" in j}
    out = []
    for n, shot in shot_scenes(proj.script):
        if shot["mode"] == "real":
            clip = proj.path(jobs[n]["out"])
            side = registered(clip, jobs[n]["key"])
            if side:
                out.append((sid(n), "real", clip, side.get("verdict") or "not answered"))
        else:
            e = current(proj, n, shot)
            out.append((sid(n), "still", proj.path("stills", f"{sid(n)}.png"), (e["verdict"] or "not answered") if e else "missing"))
    return out


def sheet_code(items: list[tuple[str, str, Path, str]]) -> str:
    return sha("|".join(f"{i}:{sha(p.read_bytes()) if s != 'missing' else '-'}:{s}" for i, _k, p, s in items))[:6]


def _font(size: int):
    """The studio's own font: Pillow's built-in one draws French accents and Ø as empty boxes."""
    from PIL import ImageFont
    path = config.ROOT / "assets" / "fonts" / "NotoSans-Bold.ttf"
    return ImageFont.truetype(str(path), size) if path.exists() else ImageFont.load_default(size=size)


def contact_sheet(proj: store.Project) -> tuple[Path, str]:
    """One labelled picture of all stills and real footage: what the human approves."""
    from PIL import Image, ImageDraw
    items = _approvable(proj)
    if not items:
        raise SystemExit("nothing to show yet: attach stills first")
    code, w, h, bar, cols = sheet_code(items), 360, 640, 40, 4
    rows = (len(items) + cols - 1) // cols
    legend = [f"{sid(n)}  {products.size_fr(ref)}" for n, shot in shot_scenes(proj.script) for ref in shots.formats_of(shot)]
    sheet = Image.new("RGB", (w * cols, (h + bar) * rows + bar + (30 * len(legend) + 10 if legend else 0)), "black")
    draw, font = ImageDraw.Draw(sheet), _font(24)
    draw.text((10, 6), f"{proj.id}   sheet code {code}", fill="white", font=font)
    for k, (ident, kind, path, state) in enumerate(items):
        x, y = (k % cols) * w, bar + (k // cols) * (h + bar)
        draw.text((x + 10, y + 6), f"{ident} {kind}: {state}", fill="white", font=font)
        if state == "missing":
            continue
        if kind == "real":
            thumb = proj.path("qa", f"{ident}_first.png")
            thumb.parent.mkdir(exist_ok=True)
            media.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-frames:v", "1", str(thumb)])
            path = thumb
        with Image.open(path) as im:
            im = im.convert("RGB")
            im.thumbnail((w, h))
            sheet.paste(im, (x + (w - im.width) // 2, y + bar + (h - im.height) // 2))
    for k, line in enumerate(legend):
        draw.text((10, bar + rows * (h + bar) + 6 + 30 * k), line, fill="white", font=_font(20))
    out = proj.path("qa", "contact_sheet.png")
    out.parent.mkdir(exist_ok=True)
    sheet.save(out)
    return out, code


def approve(proj: store.Project, code: str, by: str) -> int:
    """HUMAN step. `code` comes from the contact sheet the person looked at; `by` records who said yes."""
    gate(proj)
    if not str(by).strip():
        raise SystemExit("--by: who approved?")
    items = _approvable(proj)
    bad = [f"{i}: {'no still for the current spec' if s == 'missing' else 'checklist ' + s}" for i, _k, _p, s in items if s != "pass"]
    if bad:
        raise SystemExit("cannot approve:\n  - " + "\n  - ".join(bad))
    if code != sheet_code(items):
        raise SystemExit("this sheet code is not the current one: run `saga qa`, show the new contact sheet, then approve that")
    entries, stamp = ledger(proj), {"approved": True, "approved_by": by, "approved_at": dt.datetime.now().isoformat(timespec="seconds"), "sheet": code}
    for ident, kind, path, _state in items:
        if kind == "still":
            entries[ident].update(stamp)
        else:
            side = sidecar(path)
            side.update(stamp)
            store.write_json(path.with_suffix(".json"), side)
    save_ledger(proj, entries)
    return len(items)
