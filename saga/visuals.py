"""Visual clips: every scene becomes a JOB (prompt + inputs + output path). Engines fulfil jobs:

  avatar.provider
    openrouter  talking head, LIP-SYNCED to our voice (HeyGen Avatar IV: photo + audio)  ~$0.05/s   [autonomous]
    presenter   Jaouad on screen, mouth closed, reacting while the voice narrates (cheap; one clip is sliced across scenes)
    external    jobs are written to jobs.json and fulfilled by Claude Code through your Kling subscription
    mock        free placeholder clips (tests / dry runs)
  broll.provider
    openrouter  AI b-roll (Veo 3.1 Lite by default)  ~$0.03/s                                              [autonomous]
    external    jobs fulfilled by Claude Code through Kling (see .claude/skills/kling-fulfil)
    local       your own footage in assets/broll (photos get a slow zoom)
    mock        free placeholder clips

All results are cached by content hash in data/cache/clips, so re-renders and translated versions reuse them.
"""
from __future__ import annotations

import math
import base64
import hashlib
import random
import shutil
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import api, config, credits, media, script as scr, shots, stills, store


# ------------------------------------------------------------------------------------------ job planning
def _avatar_reference(i: int) -> Path:
    refs = config.settings()["visuals"]["avatar"]["references"]
    p = config.ROOT / refs[i % len(refs)]
    if not p.exists():
        raise SystemExit(f"Avatar reference image missing: {p}")
    return p


def _hash(*parts) -> str:
    h = hashlib.sha1()
    for p in parts:
        h.update(p if isinstance(p, bytes) else str(p).encode())
        h.update(b"|")
    return h.hexdigest()[:16]


PRESENTER_PROMPT = ("The man from the photo stays in the same place and keeps his mouth CLOSED, not speaking. "
                    "He listens attentively with a calm confident expression, small natural movements: slow nod, "
                    "glances at the camera, slight smile, relaxed hand gestures. Keep his face, glasses, grey hair, "
                    "clothes and background exactly as in the photo. Static camera, vertical, no text, no subtitles.")


def plan_jobs(proj: store.Project) -> list[dict]:
    """Deterministic job list for a project (needs voice/timeline.json for durations; a shot-spec project can be
    planned before the voice, but its paid motion stays blocked until the voice exists)."""
    cfg = config.settings()["visuals"]
    s = proj.script
    tl = store.read_json(proj.path("voice", "timeline.json"))
    # the clip length is bought against the real voice: with a human voice, a draft timeline does not count
    recorded = bool(tl) and (config.settings()["voice"]["provider"] != "human" or str(tl.get("source", "")).startswith(("human", "native")))
    if not tl:
        if not all(sc.get("shot") for sc in s["scenes"]):
            raise SystemExit(f"{proj.id} has no voice yet: run `saga make` (or import the recording) first")
        tl = _estimated_timeline(s)
    gap = tl.get("gap", 0.12)
    jobs: list[dict] = []
    av_cfg, br_cfg = cfg["avatar"], cfg["broll"]
    av_i = 0
    pool_len = 0.0
    pool_scenes = []
    for sc, tsc in zip(s["scenes"], tl["scenes"]):
        need = round(tsc["dur"] + gap + 0.25, 2)  # 0.25 s of safety so cuts never starve
        jid = f"s{tsc['n']:02d}"
        if sc.get("shot"):
            jobs.append(_shot_job(proj, tsc["n"], sc["shot"], need, recorded))
        elif sc["visual"] == "avatar":
            ref = _avatar_reference(av_i)
            av_i += 1
            if av_cfg.get("mode") == "native":      # cut from the engine's own talking clips by `voice.import_native`
                jobs.append({"id": jid, "scene": tsc["n"], "kind": "avatar", "mode": "native", "need": need, "prompt": "",
                             "out": f"clips/{jid}.mp4", "key": _hash("native", proj.id, jid)})
            elif av_cfg.get("mode", "lipsync") == "lipsync":
                audio = proj.path("voice", tsc["file"])
                jobs.append({"id": jid, "scene": tsc["n"], "kind": "avatar", "mode": "lipsync", "need": need,
                             "prompt": f"{av_cfg['passthrough'].get('motion_prompt', '')}", "reference": str(ref),
                             "audio": str(audio), "out": f"clips/{jid}.mp4",
                             "key": _hash("lipsync", av_cfg["provider"], av_cfg["model"], ref.name, ref.stat().st_size, audio.read_bytes())})
            else:  # presenter pool: one generated clip, sliced across the avatar scenes
                pool_scenes.append((tsc["n"], need, str(ref)))
                pool_len += need
        else:
            jobs.append({"id": jid, "scene": tsc["n"], "kind": "broll", "mode": "broll", "need": need,
                         "prompt": f"{sc.get('broll_prompt', '')}. {br_cfg['style']}", "out": f"clips/{jid}.mp4",
                         "gen_seconds": max(3, math.ceil(need + 0.75)),  # ask the engine for this many seconds: margin, so a clip is never slowed or frozen
                         "key": _hash("broll", br_cfg["provider"], br_cfg["model"], br_cfg["resolution"], sc.get("broll_prompt", ""), br_cfg["style"])})
    # presenter pools: group consecutive avatar scenes into clips no longer than the engine allows
    pool_max = float(av_cfg.get("pool_max_s", 8))
    groups, cur, tot = [], [], 0.0
    for n, need, ref in pool_scenes:
        if cur and tot + need > pool_max:
            groups.append(cur); cur, tot = [], 0.0
        cur.append((n, need, ref)); tot += need
    if cur:
        groups.append(cur)
    for gi, g in enumerate(groups, 1):
        off, slices = 0.0, []
        for n, need, _ in g:
            slices.append({"scene": n, "off": round(off, 2), "len": need}); off += need
        ref = g[0][2]
        jid = f"avatar_pool_{gi}"
        jobs.append({"id": jid, "kind": "avatar", "mode": "presenter", "need": round(off, 2), "slices": slices,
                     "prompt": PRESENTER_PROMPT, "reference": ref, "out": f"clips/{jid}.mp4",
                     "key": _hash("presenter", av_cfg["provider"], Path(ref).name, round(off, 1), len(slices))})
    if br_cfg["provider"] in PAID and not s.get("legacy_broll"):
        for j in jobs:       # new paid b-roll is stills-first: files already there still count, nothing new is bought
            if j["mode"] == "broll":
                j["needs_shot_spec"] = True
    return jobs


def _estimated_timeline(s: dict) -> dict:
    """Before the voice exists (cost planning, still-first work): durations from the word count."""
    return {"gap": 0.12, "scenes": [{"n": i, "dur": round(len(scr.words(sc["text"])) / scr.WPS, 2)} for i, sc in enumerate(s["scenes"], 1)]}


def _shot_job(proj: store.Project, n: int, shot: dict, need: float, recorded: bool) -> dict:
    jid = stills.sid(n)
    job = {"id": jid, "scene": n, "kind": "broll", "mode": shot["mode"], "need": need, "prompt": "", "out": f"clips/{jid}.mp4"}
    if shot["mode"] == "real":
        job.update(prompt=shot["film_note_fr"], key=_hash("real", jid, shot["film_note_fr"]))
        return job
    still = stills.approved_still(proj, n, shot)
    frame = still.read_bytes() if still else stills.spec_hash(shot)
    if shot["mode"] == "still":
        camera = shot.get("camera", "push_in")
        job.update(camera=camera, still=f"stills/{jid}.png", key=_hash("motion", frame, camera, need))
        if not still:
            job["blocked"] = "still not approved"
        return job
    secs = max(credits.MIN_S, min(credits.MAX_S, math.ceil(need)))   # the renderer may slow a clip by 1.25x
    args = credits.video_args(secs)
    motion = shots.motion_for(shot)
    job.update(planned_seconds=secs, planned_credits=args["credits"], first_image=f"stills/{jid}.png",
               key=_hash("i2v", args["model"], args["arguments"]["resolution"], frame, motion))
    if not still:
        job["blocked"] = "still not approved"
    elif not recorded:
        job["blocked"] = "record the voice first: the length of the paid clip depends on it"
    elif need > credits.MAX_S * 1.25:
        job["blocked"] = f"a {need:.1f} s line is too long for one motion shot (max {credits.MAX_S} s): shorten it or use a still"
    else:
        job.update(prompt=motion, gen_seconds=secs, engine_args=args)
    return job


def _why_pending(proj: store.Project, job: dict) -> str | None:
    """None when the file on disk is the clip this job asks for, else what is missing."""
    out = proj.path(job["out"])
    if job["mode"] in ("broll", "lipsync", "presenter", "native"):
        return None if out.exists() else "no clip yet"
    if job.get("blocked"):
        return job["blocked"]
    if not out.exists():
        return "no clip yet"
    side = stills.sidecar(out)
    if not side or side.get("sha") != stills.sha(out.read_bytes()):
        return "file not registered: attach it with `saga attach`"
    if side.get("key") != job["key"]:
        return "stale: the still, the spec or the settings changed, generate it again"
    if job["mode"] == "still":
        return None
    if stills.too_short(out, job):
        return "too short for the recorded line: generate it again"
    if side.get("verdict") != "pass":
        return "check failed" if side.get("verdict") == "fail" else "awaiting check (saga qa)"
    if job["mode"] == "real" and not side.get("approved"):
        return "awaiting human approval (saga approve-stills)"
    return None


def status(proj: store.Project, jobs: list[dict]) -> tuple[list[dict], list[dict]]:
    done, pending = [], []
    for j in jobs:
        out = proj.path(j["out"])
        cp = config.CACHE_DIR / "clips" / f"{j['key']}.mp4"
        shot_clip = j["mode"] in ("still", "i2v")
        if cp.exists() and not j.get("blocked"):
            if not shot_clip and j["mode"] != "real" and not out.exists():
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(cp, out)
            elif shot_clip and not stills.registered(out, j["key"]):
                # a clip coming from the cache must pass its check again (fail closed)
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(cp, out)
                _register(out, j["key"])
        why = _why_pending(proj, j)
        j.pop("why", None)
        if why:
            j["why"] = why
        (pending if why else done).append(j)
    return done, pending


def _register(out: Path, key: str) -> None:
    store.write_json(out.with_suffix(".json"), {"key": key, "sha": stills.sha(out.read_bytes()), "verdict": None})


def public(pending: list[dict]) -> list[dict]:
    """The job list handed to whoever generates: nothing to buy unless it can really be bought now."""
    out = []
    for j in pending:
        j = dict(j)
        if j.get("needs_shot_spec"):
            j["why"] = "new paid b-roll needs a shot spec (docs/PIPELINE_V2.md, `saga shots`)"
        if j.get("needs_shot_spec") or j.get("blocked") or j.get("why", "").startswith(("awaiting", "file not registered")):
            for k in ("prompt", "gen_seconds", "engine_args"):
                j.pop(k, None)
        out.append(j)
    return out


# ------------------------------------------------------------------------------------------ engines
def _data_uri(path: Path, mime: str) -> str:
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def _pick_len(need: float, allowed: list[int]) -> int:
    for a in sorted(allowed):
        if a >= need:
            return a
    return max(allowed)


def _run_openrouter(job: dict, proj: store.Project, ledger: api.Ledger) -> bytes:
    cfg = config.settings()["visuals"]
    orr = api.OpenRouter(ledger=ledger)
    kw = dict(poll_every=cfg["poll_every_s"], timeout=cfg["timeout_s"])
    if job["mode"] == "lipsync":
        a = cfg["avatar"]
        refs = [{"type": "image_url", "image_url": {"url": _data_uri(Path(job["reference"]), "image/jpeg")}},
                {"type": "audio_url", "audio_url": {"url": _data_uri(Path(job["audio"]), "audio/wav")}}]
        opts = {"heygen": a.get("passthrough", {})}
        return orr.video(a["model"], job["prompt"] or "talking head", resolution=a["resolution"], aspect_ratio="9:16",
                         input_references=refs, options=opts, **kw)
    if job["mode"] == "presenter":
        b = cfg["broll"]
        frame = [{"type": "image_url", "image_url": {"url": _data_uri(Path(job["reference"]), "image/jpeg")}, "frame_type": "first_frame"}]
        return orr.video(b["model"], job["prompt"], duration=_pick_len(job["need"], [4, 6, 8]), resolution=b["resolution"],
                         aspect_ratio="9:16", frame_images=frame, generate_audio=False, **kw)
    b = cfg["broll"]
    return orr.video(b["model"], job["prompt"], duration=_pick_len(job["need"], [4, 6, 8]), resolution=b["resolution"],
                     aspect_ratio="9:16", generate_audio=b.get("generate_audio", False), **kw)


def _run_mock(job: dict, proj: store.Project, ledger: api.Ledger) -> bytes:
    colors = ["0x1b2a41", "0x324a5f", "0x0c7c59", "0x7b2d26", "0x5c4033", "0x2d3142"]
    c = random.Random(job["key"]).choice(colors)
    tmp = config.CACHE_DIR / "clips" / f"{job['key']}.{uuid.uuid4().hex[:6]}.mock.mp4"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    label = "AVATAR" if job["kind"] == "avatar" else "B-ROLL"
    media.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={c}:s=720x1280:r=24:d={job['need'] + 0.5:.2f}",
               "-vf", f"drawtext=text='{label}':fontcolor=white@0.35:fontsize=90:x=(w-text_w)/2:y=(h-text_h)/2:font=DejaVu Sans",
               "-pix_fmt", "yuv420p", "-c:v", "libx264", str(tmp)])
    data = tmp.read_bytes()
    tmp.unlink()
    return data


def _run_local(job: dict, proj: store.Project, ledger: api.Ledger) -> bytes:
    """Pick the best-matching clip/photo from assets/broll by filename keywords, else round-robin."""
    lib = [p for p in sorted((config.ROOT / "assets" / "broll").glob("*")) if p.suffix.lower() in (".mp4", ".mov", ".jpg", ".jpeg", ".png")]
    if not lib:
        raise SystemExit("assets/broll is empty: add your own clips/photos or switch visuals.broll.provider")
    words = {w.lower().strip(".,") for w in job["prompt"].split() if len(w) > 3}
    best = max(lib, key=lambda p: (len(words & set(p.stem.lower().replace("-", " ").replace("_", " ").split())), int(_hash(p.name, job["key"]), 16) % 97))
    if best.suffix.lower() in (".jpg", ".jpeg", ".png"):
        tmp = config.CACHE_DIR / "clips" / f"{job['key']}.{uuid.uuid4().hex[:6]}.local.mp4"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        animate_still(best, "push_in", job["need"] + 0.5, tmp)
        data = tmp.read_bytes()
        tmp.unlink()
        return data
    return best.read_bytes()


def animate_still(still: Path, camera: str, seconds: float, out: Path, fps: int = 30) -> None:
    """A camera move on one still (no credit, and objects cannot morph). Crops to 9:16 first, exact frame count."""
    n = int(round(seconds * fps))
    t = f"on/{n}"
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    z, x = {"push_in": (f"1+0.10*{t}", cx), "pull_out": (f"1.10-0.10*{t}", cx), "pan_left": ("1.10", f"(iw-iw/zoom)*(1-{t})"),
            "pan_right": ("1.10", f"(iw-iw/zoom)*{t}"), "static": ("1", cx)}[camera]
    media.run(["ffmpeg", "-y", "-v", "error", "-i", str(still), "-vf",
               f"scale=2160:3840:force_original_aspect_ratio=increase:flags=lanczos,crop=2160:3840,"
               f"zoompan=z='{z}':x='{x}':y='{cy}':d={n}:s=1080x1920:fps={fps},format=yuv420p",
               "-frames:v", str(n), "-c:v", "libx264", "-crf", "18", str(out)])


def _run_motion(job: dict, proj: store.Project, ledger: api.Ledger) -> bytes:
    tmp = config.CACHE_DIR / "clips" / f"{job['key']}.{uuid.uuid4().hex[:6]}.motion.mp4"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    animate_still(proj.path(job["still"]), job["camera"], job["need"] + 0.2, tmp)
    data = tmp.read_bytes()
    tmp.unlink()
    return data


PAID = ("external", "openrouter")


def provider_for(job: dict) -> str:
    fixed = {"still": "motion", "i2v": "external", "real": "real"}.get(job.get("mode"))
    if fixed:
        return fixed
    cfg = config.settings()["visuals"]
    return cfg["avatar" if job["kind"] == "avatar" else "broll"]["provider"]


RUNNERS = {"openrouter": _run_openrouter, "mock": _run_mock, "local": _run_local, "motion": _run_motion}


def fulfil(proj: store.Project, jobs: list[dict] | None = None, ledger: api.Ledger | None = None,
           log=print) -> list[dict]:
    """Runs every pending job the configured engines can do themselves. Returns the jobs still pending
    (those whose provider is 'external' and need Claude Code + Kling)."""
    media.need_ffmpeg()
    ledger = ledger or api.Ledger()
    jobs = jobs or plan_jobs(proj)
    _done, pending = status(proj, jobs)
    auto = [j for j in pending if provider_for(j) in RUNNERS and not j.get("blocked")
            and not (j.get("needs_shot_spec") and provider_for(j) in PAID)]
    # identical jobs (same cache key, e.g. two scenes with the same b-roll prompt) are generated ONCE
    unique: dict[str, list[dict]] = {}
    for j in auto:
        unique.setdefault(j["key"], []).append(j)

    def work(group: list[dict]) -> None:
        j = group[0]
        log(f"  -> {j['id']} ({j['kind']}/{j['mode']}, {j['need']:.1f}s) via {provider_for(j)}" + (f" (+{len(group) - 1} reuse)" if len(group) > 1 else ""))
        data = RUNNERS[provider_for(j)](j, proj, ledger)
        cp = config.CACHE_DIR / "clips" / f"{j['key']}.mp4"
        cp.parent.mkdir(parents=True, exist_ok=True)
        cp.write_bytes(data)
        for g in group:
            out = proj.path(g["out"])
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(cp, out)
            if g["mode"] == "still":
                _register(out, g["key"])

    if unique:
        with ThreadPoolExecutor(max_workers=int(config.settings()["visuals"].get("parallel", 4))) as ex:
            list(ex.map(work, unique.values()))
    proj.add_cost(ledger.items)
    _done, pending = status(proj, jobs)
    store.write_json(proj.path("jobs.json"), {"project": proj.id, "pending": public(pending), "done": [j["id"] for j in _done]})
    proj.mark("visuals", status="done" if not pending else "waiting", pending=[j["id"] for j in pending])
    return pending


# ------------------------------------------------------------------------------------------ cost estimate
FALLBACK_PRICES = {"avatar_per_s": 0.05, "broll_per_s": 0.03, "tts_per_1k_chars": 0.15, "llm_per_video": 0.15}


def estimate(proj: store.Project, jobs: list[dict]) -> dict:
    """Rough USD estimate BEFORE spending anything. Uses OpenRouter's public price list when reachable."""
    cfg = config.settings()["visuals"]
    price = dict(FALLBACK_PRICES)
    try:
        if not any(provider_for(j) == "openrouter" for j in jobs):
            raise RuntimeError("no paid jobs")      # nothing to price: skip the network call
        pl = api.OpenRouter(key="x").video_prices()
        def per_s(model: str, res_key: str) -> float | None:
            sk = (pl.get(model) or {}).get("pricing_skus") or {}
            for k in (f"duration_seconds_without_audio_{res_key}", f"duration_seconds_{res_key}", "duration_seconds"):
                if k in sk:
                    return float(sk[k])
            return None
        price["avatar_per_s"] = per_s(cfg["avatar"]["model"], cfg["avatar"]["resolution"]) or price["avatar_per_s"]
        price["broll_per_s"] = per_s(cfg["broll"]["model"], cfg["broll"]["resolution"]) or price["broll_per_s"]
    except Exception:
        pass
    total, rows = 0.0, []
    for j in jobs:
        if provider_for(j) in ("openrouter",):
            secs = _pick_len(j["need"], [4, 6, 8]) if j["mode"] != "lipsync" else j["need"]
            usd = secs * (price["avatar_per_s"] if j["mode"] == "lipsync" else price["broll_per_s"])
        else:
            usd = 0.0
        rows.append({"job": j["id"], "provider": provider_for(j), "usd": round(usd, 3)})
        total += usd
    chars = sum(len(s["text"]) for s in proj.script["scenes"])
    total += chars / 1000 * price["tts_per_1k_chars"] + 0.04  # speech + word timing
    return {"total_usd": round(total, 2), "jobs": rows, "prices": price}
