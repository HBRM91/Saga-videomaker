"""Script writing: generate -> lint -> repair -> fact-check -> revise -> human review file."""
from __future__ import annotations

import functools
import json
import math
import re
import shutil
import unicodedata
from typing import Any

from PIL import ImageFont

from . import config, llm, shots, store

WPS = 2.0  # spoken words per second (measured: Darija with ElevenLabs v3 ≈ 1.9-2.1)
TAG_RE = re.compile(r"\[(?:excited|curious|serious|softly|whispers|laughs|sighs)\]\s*", re.I)

HEALTH_RE = re.compile(
    r"(détox|detox|guéri|soigne|traite la|anti-?cancer|cancer|diabète|cholestérol|immunité|"
    r"يعالج|كيعالج|كيشفي|يشفي|كيداوي|سرطان|السكري|الكولسترول|ديتوكس|كيقوي المناعة)", re.I)
UNITS_RE = re.compile(r"(°\s?F\b|fahrenheit|فهرنهايت|فارنهايت|\b\d+\s?(?:oz|lbs?|pounds?|ounces?|cups?)\b)", re.I)
LIMIT_RE = re.compile(r"(indice|limite|pas une analyse|laboratoire|ماشي تحليل|مؤشر|إشارة|مختبر|ماشي ضمانة|ماشي دليل|ماشي 100)", re.I)
# Modern Standard Arabic never belongs in a Darija script. Whole words only, matched without the vowel marks.
MSA_RE = re.compile(r"\b(?:هذه|ليس|ليست|سوف|لأن|الذي|التي|الذين|حيث\s+أن|يجب\s+أن|لن|أنه|لماذا|ماذا|هل)\b")
HARAKAT_RE = re.compile(r"[\u064B-\u0652\u0670]")
CAPTION_FONTS = ("NotoSans-Bold.ttf", "NotoSansArabic-Bold.ttf")      # the two faces captions are burned with


def strip_tags(text: str) -> str:
    return TAG_RE.sub("", text).strip()


def words(text: str) -> list[str]:
    return strip_tags(text).split()


def est_seconds(script: dict) -> float:
    return round(sum(len(words(s["text"])) for s in script["scenes"]) / WPS, 1)


def max_avatar(n_scenes: int = 8) -> int:
    share = config.settings()["visuals"]["avatar"]["max_share"]
    return max(2, math.floor(n_scenes * share + 0.5))


def avatar_free(series_key: str | None) -> bool:
    """Series declared `avatar: none` (voice-over + b-roll + on-screen keywords, no talking head, no lip-sync)."""
    return str(config.series()["series"].get(series_key, {}).get("avatar", "")).lower() == "none"


@functools.lru_cache(maxsize=None)
def _drawable(char: str) -> bool:
    """True when a bundled caption font has this character (BASIC layout: no shaping trick can stand in for it)."""
    for name in CAPTION_FONTS:
        font = ImageFont.truetype(str(config.ROOT / "assets" / "fonts" / name), 32, layout_engine=ImageFont.Layout.BASIC)
        got, missing = font.getmask(char), font.getmask("\U0010FFFF")
        if got.size != missing.size or bytes(got) != bytes(missing):
            return True
    return False


def undrawable(text: str) -> str:
    """Characters that would show as empty boxes (spaces and invisible direction marks are not looked at)."""
    return "".join(dict.fromkeys(c for c in text if unicodedata.category(c)[0] not in "CZ" and not _drawable(c)))


def lint(script: dict) -> tuple[list[str], list[str]]:
    """Returns (errors, warnings). Errors trigger an automatic rewrite; warnings go to the review file."""
    err, warn = [], []
    sc = script.get("scenes") or []
    ser = config.series()["series"].get(script.get("series"), {})
    if not 5 <= len(sc) <= 10:
        err.append(f"{len(sc)} scenes (need 6-9)")
    if not sc:
        return ["no scenes"], warn
    free = avatar_free(script.get("series"))
    if free:   # no talking head at all: the hook and the sign-off are b-roll + voice-over + big on-screen keywords
        if sc[0].get("role") != "hook":
            err.append("scene 1 must have role=hook")
        if sc[-1].get("role") != "cta":
            err.append("last scene must have role=cta (voice-over sign-off)")
        if any(s.get("visual") == "avatar" for s in sc):
            err.append("this series is avatar-free (avatar: none): every scene must be visual=broll")
        if not ((script.get("hook_title") or {}).get("fr") or "").strip():
            err.append("avatar-free series need hook_title.fr (the giant keyword shown on the first shot)")
        if len((script.get("hook_title") or {}).get("fr", "").split()) > 6:
            warn.append("hook_title.fr is longer than 6 words")
        missing = [i for i, s in enumerate(sc[1:], 2) if not (s.get("on_screen") or "").strip()]
        if len(missing) > 1:
            warn.append(f"scenes {missing} have no on_screen keyword: with no avatar, the keywords carry the message")
        if any(len((s.get("on_screen") or "").split()) > 6 for s in sc):
            warn.append("on_screen keyword longer than 6 words")
        cap = int(ser.get("max_words", 48))
        n_words = sum(len(words(s.get("text", ""))) for s in sc)
        if n_words > cap:
            err.append(f"{n_words} spoken words (max {cap} for this format): cut words, let the on-screen keywords speak")
        long_s = [i for i, s in enumerate(sc, 1) if len(words(s.get("text", ""))) > 11]
        if long_s:
            warn.append(f"scenes {long_s}: sentences over 11 words (format = short punchy lines)")
    else:
        if sc[0].get("visual") != "avatar" or sc[0].get("role") != "hook":
            err.append("scene 1 must be the HOOK shown on the avatar")
        if sc[-1].get("visual") != "avatar" or sc[-1].get("role") != "cta":
            err.append("last scene must be the CTA on the avatar")
        n_av = sum(1 for s in sc if s.get("visual") == "avatar")
        if n_av > max_avatar(len(sc)):
            err.append(f"{n_av} avatar scenes (max {max_avatar(len(sc))}); turn the others into b-roll")
    for i, s in enumerate(sc, 1):
        if not s.get("text", "").strip():
            err.append(f"scene {i} has no spoken text")
        if s.get("visual") == "broll":
            bp = s.get("broll_prompt", "")
            if not bp:
                err.append(f"scene {i} is b-roll without broll_prompt")
            elif len(bp.split()) > 70:
                warn.append(f"scene {i}: broll_prompt is long ({len(bp.split())} words)")
            elif len(bp.split()) < 12:
                warn.append(f"scene {i}: broll_prompt is vague ({len(bp.split())} words): name the exact vessel/object, one slow action, camera, light (docs/PROMPTS.md)")
            if re.search(r"\b(then|cut to|transitions? to|and then)\b", bp, re.I):
                warn.append(f"scene {i}: broll_prompt describes more than one shot/action; keep ONE action per shot")
        if shots.brands_in(s.get("broll_prompt", "")):
            err.append(f"scene {i}: brand named in broll_prompt ({', '.join(shots.brands_in(s['broll_prompt']))}): never prompt a brand")
        if shots.brands_in(s.get("on_screen", "")):
            warn.append(f"scene {i}: on_screen names a brand: only with a checked fact")
        if len(words(s.get("text", ""))) > 22:
            warn.append(f"scene {i}: {len(words(s['text']))} words (long for 1 scene)")
    err += shots.lint_script(script)
    if any(s.get("shot") for s in sc):
        bare = [i for i, s in enumerate(sc, 1) if s.get("visual") == "broll" and not s.get("shot")]
        if bare:
            err.append(f"scenes {bare} have no shot spec: in a shot-spec script every b-roll scene needs one")
    if len(words(sc[0].get("text", ""))) > 16:
        warn.append("hook is long; keep it under ~14 words")
    lo, hi = ser.get("length_s", [25, 45])
    dur = est_seconds(script)
    if not (lo - 6) <= dur <= (hi + 8):
        err.append(f"estimated {dur}s, target {lo}-{hi}s")
    spoken = " ".join(s.get("text", "") for s in sc)
    if UNITS_RE.search(spoken):
        err.append("non-metric unit (Fahrenheit/oz/lb/cups): use °C, g/kg, ml/L and dirhams for Morocco")
    if HEALTH_RE.search(spoken):
        warn.append("HEALTH-CLAIM wording detected: rewrite or get expert approval")
        script["needs_expert_review"] = True
    if script.get("series") == "test_du_chef" and not LIMIT_RE.search(spoken):
        warn.append("home test without an explicit limit ('indice, pas une analyse')")
    if script.get("language") == "ary":
        said = HARAKAT_RE.sub("", " | ".join([spoken, (script.get("hook_title") or {}).get("ary") or ""]))
        found = list(dict.fromkeys(MSA_RE.findall(said)))
        if found:
            err.append(f"fusha words in a Darija script ({', '.join(found)}): say it in Darija")
    shown = [(f"hook_title.{lang}", t) for lang, t in (script.get("hook_title") or {}).items()]
    shown += [(f"scene {i} on_screen", s.get("on_screen")) for i, s in enumerate(sc, 1)]
    for where, text in shown:
        bad = undrawable(str(text or ""))
        if bad:
            warn.append(f"{where}: no caption font can draw '{bad}' (empty box on screen)")
    return err, warn


def _build_user(idea: dict, language: str, extra: str = "") -> str:
    return json.dumps({"IDEA": idea, "LANGUAGE": language, "SEASON_NOW": None, "EXTRA_INSTRUCTIONS": extra},
                      ensure_ascii=False, indent=1)


def _format_rules(series_key: str, n_scenes: int) -> dict[str, str]:
    """Prompt fragments: talking-head series vs avatar-free series."""
    if avatar_free(series_key):
        return {
            "hook_rule": "Scene 1 is the HOOK (visual=broll, role=hook, <= 10 words). The giant on-screen keyword is `hook_title` (<= 5 words, ALL CAPS) and must create a curiosity gap or expose a trick (ex: 'EAU INJECTÉE + FUMÉE LIQUIDE').",
            "cta_rule": "Last scene is a voice-over SIGN-OFF (visual=broll, role=cta, <= 9 words): 'Ne te fais plus avoir, abonne-toi pour d'autres réflexes' or a question for the comments. NO avatar, NO talking head anywhere.",
            "avatar_rule": "AVATAR-FREE FORMAT: every scene is visual=broll (zero avatar scenes, no lip-sync). Fill `on_screen` on EVERY scene after the first: 2-5 ALL-CAPS words (the keyword the viewer reads with the sound off). Keep the whole script under the word limit: fewer words, bigger visuals.",
        }
    return {
        "hook_rule": "Scene 1 is the HOOK (visual=avatar, role=hook, <= 14 words): the spoken line must work with the sound OFF as on-screen text and create a curiosity gap resolved later.",
        "cta_rule": "Last scene is the CTA (visual=avatar, role=cta): a QUESTION the viewer wants to answer in comments, or \"enregistre pour tes courses\". At most one signature phrase.",
        "avatar_rule": f"At most {max_avatar(n_scenes)} avatar scenes in total; all others are visual=broll.",
    }


def generate(idea: dict, language: str | None = None) -> dict:
    language = language or config.brand()["language"]["default"]
    key = idea["series"]
    sdef = config.series()["series"][key]
    n_scenes = 8
    lo, hi = sdef["length_s"]
    system = llm.prompt(
        "script", brand=llm.brand_context(),
        voice_samples=(config.CONFIG_DIR / "voice_samples.md").read_text(encoding="utf-8"),
        hooks=(config.PROMPT_DIR / "hooks.md").read_text(encoding="utf-8"), market=(config.CONFIG_DIR / "market_morocco.md").read_text(encoding="utf-8"),
        series_def=json.dumps({key: sdef}, ensure_ascii=False, indent=1),
        **_format_rules(key, n_scenes), min_words=str(int(lo * WPS * 0.9)), max_words=str(int(hi * WPS)),
        series_key=key, language=language)
    user = _build_user(idea, language)
    script: dict = {}
    for attempt in range(3):
        script, _ = llm.ask_json("script", system, user, max_tokens=7000)
        while "scenes" not in script and isinstance(script.get("SCRIPT") or script.get("script"), dict):   # model echoed a wrapper
            script = script.get("SCRIPT") or script.get("script")
        if "scenes" not in script:
            user = _build_user(idea, language, "Your previous reply had no 'scenes' array. Return the script object itself.")
            continue
        script.setdefault("series", key)
        script["language"] = language
        err, _w = lint(script)
        if not err:
            break
        user = _build_user(idea, language, "Your previous draft had these STRUCTURAL ERRORS, fix them all: " + "; ".join(err))
    return script


def factcheck(script: dict) -> dict:
    cfg = config.settings()["llm"]
    system = llm.prompt("factcheck")
    user = json.dumps({"language": script["language"], "series": script["series"],
                       "scenes": [{"n": i + 1, "text": strip_tags(s["text"])} for i, s in enumerate(script["scenes"])],
                       "writer_claim_hints (incomplete, do not rely on)": script.get("claims", [])}, ensure_ascii=False, indent=1)
    try:
        res, cites = llm.ask_json("factcheck", system, user, web=cfg.get("web_search_factcheck", True), max_tokens=5000)
    except Exception as e:  # search plugin unavailable -> still check from model knowledge, flag it
        res, cites = llm.ask_json("factcheck", system, user, web=False, max_tokens=5000)
        res["note"] = f"web search unavailable ({e}); verified from model knowledge only"
    res["sources"] = [c.get("url") for c in cites if c.get("url")][:8]
    return res


def revise(script: dict, fixes: list[dict]) -> dict:
    """Apply the fact-checker's exact replacement lines (deterministic: no second model call that could return a broken script)."""
    import copy
    new = copy.deepcopy(script)
    applied = []
    for f in fixes:
        try:
            i = int(f.get("scene")) - 1
        except (TypeError, ValueError):
            continue
        txt = (f.get("replacement_text") or "").strip()
        if 0 <= i < len(new["scenes"]) and txt:
            tag = TAG_RE.match(new["scenes"][i]["text"])           # keep a leading delivery tag such as [serious]
            new["scenes"][i]["text"] = (tag.group(0) if tag and not TAG_RE.match(txt) else "") + txt
            applied.append({"scene": i + 1, "problem": f.get("problem", "")})
    new["revisions"] = (script.get("revisions") or []) + applied
    return new


def write(idea: dict, language: str | None = None, skip_factcheck: bool = False) -> store.Project:
    script = generate(idea, language)
    proj = store.Project.create(script.get("title") or idea["working_title"])
    script["idea_id"] = idea.get("id")
    script["idea"] = {k: idea.get(k) for k in ("working_title", "angle", "product", "claim_risk", "verify", "hooks")}
    err, warn = lint(script)
    script["lint"] = {"errors": err, "warnings": warn}
    script["approval"] = "pending"
    if not skip_factcheck:
        fc = factcheck(script)
        if fc.get("verdict") == "revise" and fc.get("fixes"):
            script = revise(script, fc["fixes"])
            script["idea_id"], script["idea"] = idea.get("id"), idea
            fc2 = factcheck(script)
            fc2["first_pass"] = {"verdict": fc["verdict"], "fixes_applied": fc["fixes"]}
            fc = fc2
        script["factcheck"] = fc
        if fc.get("verdict") == "block":
            script["approval"] = "blocked"
        proj.mark("factcheck", verdict=fc.get("verdict"))
    err, warn = lint(script)
    script["lint"] = {"errors": err, "warnings": warn}
    script.setdefault("approval", "pending")
    proj.save_script(script)
    proj.mark("script")
    review_file(proj)
    return proj


def review_file(proj: store.Project) -> None:
    s = proj.script
    fc = s.get("factcheck") or {}
    L = [f"# {s['title']}", "",
         f"- Series: **{s['series']}**  |  Language: **{s['language']}**  |  Est. length: **{est_seconds(s)} s**  |  Status: **{s.get('approval')}**",
         f"- Claim risk: **{(s.get('idea') or {}).get('claim_risk', '?')}**  |  Expert review needed: **{s.get('needs_expert_review')}**",
         f"- Fact-check verdict: **{fc.get('verdict', 'not run')}** {fc.get('note', '')}", "",
         f"## Hook title on screen\n- FR: {s.get('hook_title', {}).get('fr')}\n- ARY: {s.get('hook_title', {}).get('ary')}", "", "## Scenes (what Jaouad's avatar says / what we show)"]
    for i, sc in enumerate(s["scenes"], 1):
        L.append(f"{i}. **[{sc['visual']}/{sc.get('role')}]** {sc['text']}")
        if sc.get("on_screen"):
            L.append(f"   - on screen: `{sc['on_screen']}`")
        if sc.get("shot"):
            sh = sc["shot"]
            what = sh.get("film_note_fr") or sh.get("still_prompt")
            L.append(f"   - shot `{sh['mode']}`" + (f" (fiche {sh['fiche']})" if sh.get("fiche") else "") + f": _{what}_")
            if sh.get("motion_prompt"):
                L.append(f"   - motion: _{sh['motion_prompt']}_")
        elif sc.get("broll_prompt"):
            L.append(f"   - b-roll: _{sc['broll_prompt']}_")
    L += ["", "## Claims checked"]
    for c in fc.get("claims") or [{"status": "?", "claim": x.get("claim"), "note": "not fact-checked"} for x in s.get("claims", [])]:
        sc_ = f"scene {c['scene']}: " if c.get("scene") else ""
        L.append(f"- [{c.get('status', '?')}] {sc_}{c.get('claim')}  _({c.get('note', '')})_")
    if fc.get("issues"):
        L += ["", "## Issues found"] + [f"- {x}" for x in fc["issues"]]
    if fc.get("required_disclaimer"):
        L += ["", f"## Disclaimer to add\n{fc['required_disclaimer']}"]
    if fc.get("sources"):
        L += ["", "## Sources"] + [f"- {u}" for u in fc["sources"]]
    lint_ = s.get("lint", {})
    if lint_.get("errors") or lint_.get("warnings"):
        L += ["", "## Linter"] + [f"- ERROR {e}" for e in lint_.get("errors", [])] + [f"- warning: {w}" for w in lint_.get("warnings", [])]
    L += ["", "## Approve?", f"`saga approve {proj.id}`  (edit script.json first if a Darija word sounds off)"]
    proj.path("review.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def approve(proj: store.Project, force: bool = False, legacy_broll: bool = False) -> None:
    s = proj.script
    if legacy_broll:
        s["legacy_broll"] = True        # this video buys b-roll without shot specs: a human asked for it
    if s.get("approval") == "blocked" and not force:
        raise SystemExit("Fact-check BLOCKED this script. Fix script.json (or rewrite) before approving, or use --force.")
    s["approval"] = "approved"
    proj.save_script(s)
    proj.mark("approved")


def localize(proj: store.Project, language: str) -> store.Project:
    """Adapt an approved script into another language (fr / en / ary / ar). b-roll prompts stay identical, so
    all b-roll clips come straight from the cache: only voice (+ avatar lip-sync) is regenerated."""
    src = proj.script
    if src["language"] == language:
        raise SystemExit(f"{proj.id} is already '{language}'")
    system = llm.prompt("localize")
    user = json.dumps({"TARGET_LANGUAGE": language, "SCRIPT": {k: src[k] for k in ("title", "series", "language", "hook_title", "scenes", "search_keywords") if k in src}},
                      ensure_ascii=False, indent=1)
    new, _ = llm.ask_json("script", system, user, max_tokens=7000)
    while "scenes" not in new and isinstance(new.get("SCRIPT") or new.get("script"), dict):   # model echoed the request wrapper
        new = new.get("SCRIPT") or new.get("script")
    if "scenes" not in new:
        raise SystemExit("localisation reply had no scenes; run again")
    new.update(series=src["series"], language=language, approval="pending", idea_id=src.get("idea_id"),
               idea=src.get("idea"), claims=src.get("claims", []), factcheck=src.get("factcheck"),
               localized_from=proj.id, needs_expert_review=src.get("needs_expert_review", False))
    if len(new["scenes"]) != len(src["scenes"]):
        raise SystemExit("localisation changed the scene count; retry")
    for a, b in zip(src["scenes"], new["scenes"]):
        b["visual"], b["role"], b["broll_prompt"] = a["visual"], a["role"], a.get("broll_prompt", "")
        if a.get("shot"):
            b["shot"] = a["shot"]
    if src.get("legacy_broll"):
        new["legacy_broll"] = True
    out = store.Project.create(f"{new.get('title', src['title'])}-{language}")
    new["lint"] = dict(zip(("errors", "warnings"), lint(new)))
    out.save_script(new)
    # same shot specs, same pictures: carry the stills, the footage and what was already paid and approved
    for name in ("stills", "clips"):
        if any(sc.get("shot") for sc in new["scenes"]) and proj.path(name).is_dir():
            shutil.copytree(proj.path(name), out.path(name), dirs_exist_ok=True)
    for name in ("stills.json", "credits.json"):
        if proj.path(name).exists():
            shutil.copy(proj.path(name), out.path(name))
    out.mark("script")
    review_file(out)
    return out


FRREF_SYSTEM = ("You translate the spoken lines of a short video script into natural spoken French (tutoiement, short sentences) as a REFERENCE for the "
                "chef who will record it. Keep meaning, numbers (°C) and safety wording exactly. Same number of lines, same order. "
                'Return ONLY JSON: {"fr": ["line 1", "line 2", ...]}')


def add_french_reference(proj: store.Project) -> list[str]:
    """Stores a French reference version of every spoken line in script.json (fr_reference). No new project is created."""
    s = proj.script
    if s["language"] == "fr":
        s["fr_reference"] = [strip_tags(c["text"]) for c in s["scenes"]]
    else:
        res, _ = llm.ask_json("package", FRREF_SYSTEM, json.dumps({"lines": [strip_tags(c["text"]) for c in s["scenes"]]}, ensure_ascii=False), max_tokens=3000)
        fr = res["fr"] if isinstance(res, dict) else res
        if len(fr) != len(s["scenes"]):
            raise ValueError("french reference line count mismatch")
        s["fr_reference"] = fr
    proj.save_script(s)
    return s["fr_reference"]


REQUIRED = ("title", "series", "language", "hook_title", "scenes")


def apply_shots(proj: store.Project, specs: dict) -> list[str]:
    """specs = {"1": {shot}, ...}. Attaches shot specs to a script and lints; nothing is saved on error.
    Only problems the shot specs bring are refused: an older bank script that is already too long stays usable."""
    s = proj.script
    already = set(lint(proj.script)[0])
    for key, shot in specs.items():
        n = int(key)
        if not 1 <= n <= len(s["scenes"]):
            raise SystemExit(f"no scene {n}")
        s["scenes"][n - 1]["shot"] = shot
    err, warn = lint(s)
    new = [e for e in err if e not in already]
    if new:
        raise SystemExit("shot specs rejected:\n  - " + "\n  - ".join(new))
    warn = warn + [f"already in the script: {e}" for e in err]
    from . import stills, visuals
    before = proj.script
    planned = stills.credit_plan(proj, visuals.plan_jobs(proj))["total"] if stills.shot_scenes(before) else 0
    s["lint"] = {"errors": err, "warnings": warn}
    proj.save_script(s)
    try:
        jobs = visuals.plan_jobs(proj)
        if stills.credit_plan(proj, jobs)["total"] > planned:       # a change that only saves credits is always accepted
            stills.check_cap(proj, jobs)
    except SystemExit:
        proj.save_script(before)
        raise
    review_file(proj)
    return warn


def import_script(data: dict, idea: dict | None = None) -> store.Project:
    """Session mode: Claude wrote the script JSON (and its fact-check) in the conversation; validate, lint and create the project."""
    missing = [k for k in REQUIRED if k not in data]
    if missing:
        raise SystemExit(f"script JSON is missing: {', '.join(missing)}")
    if data["series"] not in config.series()["series"]:
        raise SystemExit(f"unknown series '{data['series']}'")
    for i, sc in enumerate(data["scenes"], 1):
        for k in ("role", "visual", "text"):
            if not sc.get(k):
                raise SystemExit(f"scene {i} has no '{k}'")
        sc.setdefault("on_screen", "")
        sc.setdefault("broll_prompt", "")
    data.setdefault("claims", [])
    data.setdefault("search_keywords", [])
    data.setdefault("needs_expert_review", (idea or {}).get("claim_risk") == "high")
    if idea:
        data["idea_id"] = idea.get("id")
        data["idea"] = {k: idea.get(k) for k in ("working_title", "angle", "product", "claim_risk", "verify", "hooks")}
    else:
        data.setdefault("idea", {"working_title": data["title"], "claim_risk": "medium"})
    data.setdefault("factcheck", {"verdict": "pending", "claims": [], "sources": [], "note": "à vérifier"})
    err, warn = lint(data)
    data["lint"] = {"errors": err, "warnings": warn}
    if err:
        raise SystemExit("script rejected by the linter:\n  - " + "\n  - ".join(err))
    data["approval"] = "blocked" if data["factcheck"].get("verdict") == "block" else "pending"
    proj = store.Project.create(data["title"])
    proj.save_script(data)
    proj.mark("script")
    review_file(proj)
    return proj
