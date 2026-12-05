"""Captions: STT word timing -> alignment with the approved script -> ASS subtitle file (word-pop style).

Layout rules (from docs/STRATEGY.md): captions sit at ~60% of the frame height, away from the TikTok/Reels/Shorts
UI (bottom ~480px, right ~150px, top ~220px), 2-3 words at a time, the spoken word highlighted.
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from . import align, api, config, media, script as scr, store, stt

_AR = re.compile(r"[؀-ۿ]")
_END = re.compile(r"[.!?؟…،,;:]$")


def ass_color(hex_rgb: str, alpha: int = 0) -> str:
    h = hex_rgb.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H{alpha:02X}{b}{g}{r}".upper()


def ass_time(t: float) -> str:
    t = max(t, 0.0)
    cs = int(round(t * 100))
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, cs = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def is_arabic(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(1 for c in letters if _AR.match(c)) / len(letters) > 0.4


def is_rtl(text: str) -> bool:
    """Paragraph direction = first strong letter (same rule as the Unicode bidi algorithm / fribidi)."""
    for c in text:
        if c.isalpha():
            return bool(_AR.match(c))
    return False


def esc(t: str) -> str:
    return t.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


# ------------------------------------------------------------------ speech-to-text timing
def _mp3_of(wav: Path) -> bytes:
    tmp = wav.with_suffix(".stt.mp3")
    media.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav), "-ac", "1", "-ar", "24000", "-b:a", "64k", str(tmp)])
    data = tmp.read_bytes()
    tmp.unlink()
    return data


def build_words(proj: store.Project, ledger: api.Ledger | None = None) -> list[list[dict]]:
    """Word timings per scene (approved script spelling, speech timing).
    Human recordings imported with `saga voice-import` already carry their own words.json."""
    ledger = ledger or api.Ledger()
    s, tl = proj.script, store.read_json(proj.path("voice", "timeline.json"))
    wj = proj.path("voice", "words.json")
    if tl.get("source") in ("human-single", "native") and wj.exists():
        return store.read_json(wj)
    out: list[list[dict]] = []
    for sc, tsc in zip(s["scenes"], tl["scenes"]):
        toks = scr.words(sc["text"])
        words: list[dict] = []
        try:
            words = stt.transcribe(_mp3_of(proj.path("voice", tsc["file"])), s["language"], ledger)
        except api.ApiError as e:   # captions still work with even spacing
            print(f"  ! speech-to-text failed for scene {tsc['n']} ({e}); using even spacing")
        out.append(align.align(toks, words, tsc["start"], tsc["end"]))
    store.write_json(wj, out)
    proj.add_cost(ledger.items)
    return out


# ------------------------------------------------------------------ ASS generation
def chunk(words: list[dict], max_words: int = 3, max_chars: int = 22) -> list[list[dict]]:
    chunks, cur, chars = [], [], 0
    for w in words:
        if cur and (len(cur) >= max_words or chars + len(w["text"]) > max_chars):
            chunks.append(cur)
            cur, chars = [], 0
        cur.append(w)
        chars += len(w["text"]) + 1
        if _END.search(w["text"]):
            chunks.append(cur)
            cur, chars = [], 0
    if cur:
        chunks.append(cur)
    return chunks


def _two_lines(tokens: list[str]) -> str:
    """Join tokens with spaces; break into two balanced lines when long."""
    total = sum(len(t) for t in tokens) + len(tokens) - 1
    if total <= 14 or len(tokens) < 2:
        return " ".join(tokens)
    best, best_gap = 1, 10 ** 9
    for k in range(1, len(tokens)):
        gap = abs(sum(len(t) for t in tokens[:k]) - sum(len(t) for t in tokens[k:]))
        if gap < best_gap:
            best, best_gap = k, gap
    return " ".join(tokens[:best]) + r"\N" + " ".join(tokens[best:])


def build_ass(script: dict, timeline: dict, words: list[list[dict]], out: Path, hook_langs: list[str] | None = None) -> Path:
    st, cap, rn = config.settings(), config.settings()["captions"], config.settings()["render"]
    W, H = rn["width"], rn["height"]
    base, hi = ass_color(cap["color"]), ass_color(cap["highlight"])
    y = int(H * cap["y_ratio"])
    size = cap["size"]
    cx = W // 2 - 45   # nudge left: the right-hand UI column (like/share) is ~150 px wide

    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: CapAr,{cap['font_ary']},{size},{base},{base},&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,{cap['outline']},3,5,60,150,0,1
Style: CapLat,{cap['font_latin']},{int(size*0.95)},{base},{base},&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,{cap['outline']},3,5,60,150,0,1
Style: HookLat,{cap['font_latin']},{int(size*1.25)},{hi},{hi},&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,{cap['outline']+3},4,5,70,150,0,1
Style: HookAr,{cap['font_ary']},{int(size*1.25)},{base},{base},&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,{cap['outline']+3},4,5,70,150,0,1
Style: StampAr,{cap['font_ary']},{int(size*0.72)},&H00151515,&H00151515,{hi},&H00000000,-1,0,0,0,100,100,0,0,3,16,0,5,60,150,0,1
Style: Guide,{cap['font_latin']},{int(size*0.42)},&H002020E0,&H002020E0,&H00FFFFFF,&H00000000,-1,0,0,0,100,100,0,0,3,10,0,5,40,40,0,1
Style: StampLat,{cap['font_latin']},{int(size*0.72)},&H00151515,&H00151515,{hi},&H00000000,-1,0,0,0,100,100,0,0,3,16,0,5,60,150,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev: list[str] = []

    # 1) hook title in the first seconds (languages configured in brand.yaml).
    #    On an avatar shot the title starts BELOW THE COLLAR (face_safe_top = 47% of the height; the chin of the reference
    #    stills is at ~43%), one compact line per language, never over the face.
    hook_s = float(rn.get("hook_seconds", 2.4))
    ht = script.get("hook_title") or {}
    langs = hook_langs or config.brand()["language"].get("on_screen_hook", ["fr", "ary"])
    first_is_avatar = script["scenes"][0].get("visual") == "avatar"
    top = int(H * (cap.get("face_safe_top", 0.47) if first_is_avatar else 0.19))
    pop = r"{\fad(100,160)\fscx82\fscy82\t(0,180,\fscx100\fscy100)}"
    for lang in [x for x in ("fr", "en", "es", "ary", "ar") if x in langs]:
        style, per_char = _hook_style(lang), (0.46 if lang in ("ary", "ar") else 0.56)
        txt = esc(ht.get(lang, "")).strip()
        if not txt:
            continue
        base_fs = int(size * 1.05)
        fs = int(min(base_fs, 880 / (max(len(txt), 1) * per_char)))
        lines = 1
        if fs < 62:                      # too long for one line: two lines at a readable size
            txt, lines = _two_lines(txt.split()), 2
            fs = int(min(base_fs, 880 / (max(len(txt) / 2 + 1, 1) * per_char)))
        lh = int(fs * 1.3)
        ev.append(f"Dialogue: 2,{ass_time(0.05)},{ass_time(hook_s)},{style},,0,0,0,,{{\\an5\\pos({cx},{top + lines * lh // 2})\\fs{fs}}}{pop}{txt}")
        top += lines * lh + 10

    # 2) per-scene keyword stamps (below the chin on avatar scenes, upper third on b-roll)
    free = str(config.series()["series"].get(script.get("series"), {}).get("avatar", "")).lower() == "none"
    for sc, tsc in zip(script["scenes"], timeline["scenes"]):
        kw = esc(sc.get("on_screen", "")).strip()
        if kw and tsc["n"] > 1:
            t0 = tsc["start"] + 0.1
            t1 = tsc["end"] if free else min(tsc["end"], t0 + 2.4)   # avatar-free format: the keyword stays for the whole shot
            style = "StampAr" if is_arabic(kw) else "StampLat"
            ys = int(H * (cap.get("face_safe_top", 0.47) + 0.035 if sc.get("visual") == "avatar" else 0.30))
            ev.append(f"Dialogue: 2,{ass_time(t0)},{ass_time(t1)},{style},,0,0,0,,{{\\an5\\pos({cx},{ys})\\fad(100,120)}}{kw}")

    banner = rn.get("guide_banner")
    if banner:   # guide cut: a permanent label so this file is never mistaken for a publishable video
        ev.append(f"Dialogue: 3,{ass_time(0)},{ass_time(timeline['total'] + 1)},Guide,,0,0,0,,{{\\an5\\pos({W // 2},{int(H * 0.055)})}}{esc(banner)}")

    # 3) word-pop captions. Chunks never overlap: the last word of a chunk is clamped to the next chunk's start.
    all_chunks = [ch for sc_words in words for ch in chunk(sc_words)]
    for ci, ch in enumerate(all_chunks):
        tokens = [esc(w["text"]) for w in ch]
        style = "CapAr" if is_arabic(" ".join(tokens)) else "CapLat"
        nxt = all_chunks[ci + 1][0]["start"] if ci + 1 < len(all_chunks) else float("inf")
        for i, w in enumerate(ch):
            t0 = w["start"]
            t1 = ch[i + 1]["start"] if i + 1 < len(ch) else min(w["end"] + 0.12, nxt)
            if t1 - t0 < 0.03:
                continue
            anim = r"{\fscx92\fscy92\t(0,110,\fscx100\fscy100)}" if i == 0 else ""
            ev.append(f"Dialogue: 1,{ass_time(t0)},{ass_time(t1)},{style},,0,0,0,,{{\\an5\\pos({cx},{y})}}{anim}{chunk_markup(tokens, i, base, hi)}")
    out.write_text(head + "\n".join(ev) + "\n", encoding="utf-8")
    return out


def _split_lines(plain: list[str]) -> list[list[int]]:
    """Index groups for one or two balanced lines."""
    total = sum(len(t) for t in plain) + len(plain) - 1
    if total <= 14 or len(plain) < 2:
        return [list(range(len(plain)))]
    best, best_gap = 1, 10 ** 9
    for k in range(1, len(plain)):
        gap = abs(sum(len(t) for t in plain[:k]) - sum(len(t) for t in plain[k:]))
        if gap < best_gap:
            best, best_gap = k, gap
    return [list(range(best)), list(range(best, len(plain)))]


def _line_markup(tokens: list[str], hi: int, rtl: bool, base: str, hl: str) -> str:
    """One caption line with word `hi` highlighted.

    libass (without whole-text layout, the ffmpeg default) lays colour-override blocks out left-to-right even in an
    RTL paragraph. So for RTL lines we emit the blocks in REVERSE logical order, one block per word (consecutive
    Latin words stay together so 'papier absorbant' keeps its natural order). Verified pixel-wise in tests/.
    """
    units: list[list[int]] = []
    for i, t in enumerate(tokens):
        latin = not _AR.search(t)
        if rtl and units and latin and not _AR.search(tokens[units[-1][-1]]):
            units[-1].append(i)
        else:
            units.append([i])
    if rtl:
        units.reverse()
    return " ".join(f"{{\\c{hl if hi in u else base}}}" + " ".join(tokens[i] for i in u) for u in units)


def chunk_markup(tokens: list[str], hi: int, base: str, hl: str) -> str:
    rtl = is_rtl(" ".join(tokens))
    lines = _split_lines(tokens)
    out = []
    for idxs in lines:
        out.append(_line_markup([tokens[i] for i in idxs], hi - idxs[0] if hi in idxs else -1, rtl, base, hl))
    return r"\N".join(out)


# ------------------------------------------------------------------ subtitles: translations, cues, SRT / VTT
def _hook_style(lang: str) -> str:
    return "HookAr" if lang in ("ary", "ar") else "HookLat"


def translate(proj: store.Project, langs: list[str], ledger: api.Ledger | None = None) -> dict:
    """Subtitle translations (cached in subtitles/translations.json). Primary-language text is never translated."""
    from . import llm
    s = proj.script
    sub = proj.path("subtitles")
    sub.mkdir(exist_ok=True)
    cache = store.read_json(sub / "translations.json", {})
    todo = [x for x in langs if x != s["language"] and x not in cache]
    if todo:
        system = llm.prompt("subs")
        user = json.dumps({"source_language": s["language"], "target_languages": todo, "hook_title": s.get("hook_title", {}),
                           "scenes": [{"text": scr.strip_tags(c["text"]), "on_screen": c.get("on_screen", "")} for c in s["scenes"]]},
                          ensure_ascii=False, indent=1)
        res, _ = llm.ask_json("package", system, user, max_tokens=5000)
        for lang in todo:
            r = res.get(lang)
            if not r or len(r.get("scenes", [])) != len(s["scenes"]):
                raise SystemExit(f"translation to '{lang}' failed (scene count mismatch); run again")
            cache[lang] = r
        store.write_json(sub / "translations.json", cache)
    return cache


def words_for(proj: store.Project, lang: str, translations: dict) -> list[list[dict]]:
    """Per-scene word timings for `lang`. Primary language = the real speech timing; other languages are spread evenly
    inside the time window the speaker occupied in each scene (accurate to about a word)."""
    primary = store.read_json(proj.path("voice", "words.json"))
    if lang == proj.script["language"]:
        return primary
    out = []
    for sc_words, tr in zip(primary, translations[lang]["scenes"]):
        if not sc_words:
            out.append([])
            continue
        out.append(align.even(tr["text"].split(), sc_words[0]["start"], sc_words[-1]["end"]))
    return out


def cues(words: list[list[dict]], max_chars: int = 38, max_lines: int = 2) -> list[dict]:
    """Group words into subtitle cues (<= 2 lines), breaking at punctuation and scene ends."""
    out = []
    for sc in words:
        cur: list[dict] = []
        for w in sc:
            width = sum(len(x["text"]) + 1 for x in cur) + len(w["text"])
            if cur and (width > max_chars * max_lines or (_END.search(cur[-1]["text"]) and width > max_chars * 0.5)):
                out.append(cur); cur = []
            cur.append(w)
        if cur:
            out.append(cur)
    res = []
    for i, c in enumerate(out):
        nxt = out[i + 1][0]["start"] if i + 1 < len(out) else float("inf")
        text = " ".join(w["text"] for w in c)
        if len(text) > max_chars and " " in text:   # two balanced lines
            toks = text.split()
            k = min(range(1, len(toks)), key=lambda j: abs(len(" ".join(toks[:j])) - len(" ".join(toks[j:]))))
            text = " ".join(toks[:k]) + "\n" + " ".join(toks[k:])
        res.append({"start": c[0]["start"], "end": min(c[-1]["end"] + 0.25, nxt - 0.02), "text": text})
    return res


def _ts(t: float, comma: bool) -> str:
    ms = int(round(max(t, 0) * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s_, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s_:02d}{',' if comma else '.'}{ms:03d}"


def to_srt(cs: list[dict]) -> str:
    return "\n".join(f"{i}\n{_ts(c['start'], True)} --> {_ts(c['end'], True)}\n{c['text']}\n" for i, c in enumerate(cs, 1))


def to_vtt(cs: list[dict]) -> str:
    return "WEBVTT\n\n" + "\n".join(f"{_ts(c['start'], False)} --> {_ts(c['end'], False)}\n{c['text']}\n" for c in cs)


def export_subtitles(proj: store.Project, langs: list[str], ledger: api.Ledger | None = None) -> list[str]:
    """Writes subtitles/<lang>.srt, .vtt and .ass for the primary language and every requested language."""
    s = proj.script
    tl = store.read_json(proj.path("voice", "timeline.json"))
    tr = translate(proj, langs, ledger)
    sub = proj.path("subtitles")
    sub.mkdir(exist_ok=True)
    done = []
    for lang in dict.fromkeys([s["language"], *langs]):
        words = words_for(proj, lang, tr)
        cs = cues(words, 32 if lang in ("ary", "ar") else 42)
        (sub / f"{lang}.srt").write_text(to_srt(cs), encoding="utf-8")
        (sub / f"{lang}.vtt").write_text(to_vtt(cs), encoding="utf-8")
        loc = copy.deepcopy(s)
        if lang != s["language"]:
            loc["hook_title"] = {lang: tr[lang].get("hook_title", "")}
            for sc, t in zip(loc["scenes"], tr[lang]["scenes"]):
                sc["on_screen"] = t.get("on_screen", "")
        build_ass(loc, tl, words, sub / f"{lang}.ass", hook_langs=[lang] if lang != s["language"] else None)
        done.append(lang)
    return done


def build(proj: store.Project, ledger: api.Ledger | None = None) -> Path:
    words = build_words(proj, ledger)
    tl = store.read_json(proj.path("voice", "timeline.json"))
    out = build_ass(proj.script, tl, words, proj.path("captions.ass"))
    proj.mark("captions")
    return out
