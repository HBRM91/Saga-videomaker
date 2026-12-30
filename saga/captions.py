"""Captions: STT word timing -> alignment with the approved script -> ASS subtitle file (word-pop style).

Layout rules (from docs/STRATEGY.md): captions sit at ~60% of the frame height, away from the TikTok/Reels/Shorts
UI (bottom ~480px, right ~150px, top ~220px), 2-3 words at a time, the spoken word highlighted.
"""
from __future__ import annotations

import copy
import json
import re
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

from . import align, api, config, media, script as scr, store, stt

_AR = re.compile(r"[؀-ۿ]")
_END = re.compile(r"[.!?؟…،,;:]$")
_UNIT = re.compile(r"(?:%|°C|g|kg|ml|mL|L|DH|درهم|دراهم)[.,;:!?؟،؛…)]*")
_NUMBER = re.compile(r"\S*\d\S*(?: (?:°C|g|kg|ml|mL|L|DH)\b)?")   # its Latin letters (°C, DH) say nothing about the line's direction
_LATIN = re.compile(r"[0-9]|[^\s!,\-.:«»\u0600-\u06ff\u200b-\u2011]")   # figures, and all Noto Sans Arabic lacks (%, °, a-z, =)
_AR_RUN = re.compile(r"([\u0600-\u06ff]+|[.,:!]+$)")                # inside such a token, what stays in the Arabic font
_AR_LETTER = re.compile(r"[\u0621-\u064a\u0671-\u06d3]")
_MIRROR = str.maketrans("()[]<>«»", ")(][><»«")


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


def line_rtl(words: list[str]) -> bool:
    """Direction of a line in a Darija video: right-to-left as soon as it holds an Arabic word, even when it starts with a
    Latin one ('ONSSA كيقول'), and also when it is only figures. Figures and their units ('135 °C') say nothing."""
    text = _NUMBER.sub(" ", " ".join(words))
    return bool(_AR_LETTER.search(text)) or not any(c.isalpha() for c in text)


def rtl_mark(text: str) -> str:
    """libass reads each run left-to-right, which throws the punctuation at the edge of an Arabic run to the wrong side
    ('لا!', 'رخيصة.'): a right-to-left mark on both ends keeps it where an Arabic reader expects it."""
    if text and _AR_LETTER.search(text) and not (text[0].isalpha() and text[-1].isalpha()):
        return f"\u200f{text}\u200f"
    return text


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
def join_units(words: list[dict]) -> list[dict]:
    """A number and its unit ('0,8' '%', '135' '°C') are one token: never split by a chunk or a line break."""
    out: list[dict] = []
    for w in words:
        if out and out[-1]["text"][-1:].isdigit() and _UNIT.fullmatch(w["text"]):
            out[-1] = {**out[-1], "text": f"{out[-1]['text']} {w['text']}", "end": w["end"]}
        else:
            out.append(w)
    return out


def chunk(words: list[dict], max_words: int = 3, max_chars: int = 22) -> list[list[dict]]:
    chunks, cur, chars = [], [], 0
    for w in join_units(words):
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


@lru_cache(maxsize=None)
def _font(name: str) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(config.ROOT / "assets" / "fonts" / name), 1000)


def _width(text: str, arabic: bool) -> float:
    """Rendered width of `text` per unit of ASS font size (libass: Fontsize = the font's ascent + descent)."""
    def w(part: str, name: str) -> float:
        f = _font(name)
        return f.getlength(part) / sum(f.getmetrics())
    if not arabic:
        return w(text, "NotoSans-Bold.ttf")
    k = config.settings()["captions"]["latin_in_ary"]
    return sum(k * w(x, "NotoSans-Bold.ttf") if _LATIN.search(x) else w(x, "NotoSansArabic-Bold.ttf") for x in _AR_RUN.split(text) if x)


def _safe_width() -> int:
    z, cap = config.platforms()["safe_zone"], config.settings()["captions"]
    return config.settings()["render"]["width"] - z["left"] - z["right"] - 2 * (cap["outline"] + 7)   # outline + shadow


def _ar_fonts(fs: int) -> tuple[str, str]:
    """Override tags (Arabic run, Latin run) for an Arabic line of size `fs`; Latin digits come out as tall as the Arabic font's."""
    cap = config.settings()["captions"]
    return (rf"\fn{cap['font_ary']}\fs{fs}", rf"\fn{cap['font_latin']}\fs{round(fs * cap['latin_in_ary'])}")


def _header() -> str:
    cap, rn = config.settings()["captions"], config.settings()["render"]
    W, H = rn["width"], rn["height"]
    base, hi = ass_color(cap["color"]), ass_color(cap["highlight"])
    size = cap["size"]
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: CapAr,{cap['font_ary']},{cap['size_ary']},{base},{base},&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,{cap['outline']},3,5,60,150,0,1
Style: CapLat,{cap['font_latin']},{int(size*0.95)},{base},{base},&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,{cap['outline']},3,5,60,150,0,1
Style: HookLat,{cap['font_latin']},{int(size*1.25)},{hi},{hi},&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,{cap['outline']+3},4,5,70,150,0,1
Style: HookAr,{cap['font_ary']},{int(size*1.25)},{base},{base},&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,{cap['outline']+3},4,5,70,150,0,1
Style: StampAr,{cap['font_ary']},{int(size*0.72)},&H00151515,&H00151515,{hi},&H00000000,-1,0,0,0,100,100,0,0,3,16,0,5,60,150,0,1
Style: Guide,{cap['font_latin']},{int(size*0.42)},&H002020E0,&H002020E0,&H00FFFFFF,&H00000000,-1,0,0,0,100,100,0,0,3,10,0,5,40,40,0,1
Style: StampLat,{cap['font_latin']},{int(size*0.72)},&H00151515,&H00151515,{hi},&H00000000,-1,0,0,0,100,100,0,0,3,16,0,5,60,150,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _hook_events(script: dict, hook_langs: list[str] | None = None, cover: bool = False) -> list[str]:
    """Hook title in the first seconds (languages configured in brand.yaml), complete from frame 0 so it is also the cover.
    On an avatar shot the title starts BELOW THE COLLAR (face_safe_top = 47% of the height; the chin of the reference
    stills is at ~43%), never over the face. It always ends above the captions; a cover has none, so it only has to stay
    above the platform UI."""
    cap, rn = config.settings()["captions"], config.settings()["render"]
    W, H = rn["width"], rn["height"]
    base = ass_color(cap["color"])
    cx = W // 2 - 45
    hook_s = float(rn.get("hook_seconds", 2.4))
    ht = script.get("hook_title") or {}
    langs = hook_langs or config.brand()["language"].get("on_screen_hook", ["fr", "ary"])
    first_is_avatar = bool(script.get("scenes")) and script["scenes"][0].get("visual") == "avatar"
    top = int(H * (cap.get("face_safe_top", 0.47) if first_is_avatar else 0.19))

    blocks: list[tuple[str, list[list[str]], int]] = []   # (language, lines of words, font size)
    for lang in [x for x in ("fr", "en", "es", "ary", "ar") if x in langs]:
        toks = [w["text"] for w in join_units([{"text": t, "end": 0} for t in esc(ht.get(lang, "")).split()])]
        if not toks:
            continue
        arabic = lang in ("ary", "ar")
        full = int((cap["size_ary"] if arabic else cap["size"]) * 1.05)

        def fit(lines):
            return int(min(full, _safe_width() / max(_width(" ".join(x), arabic) for x in lines)))

        lines, fs = [toks], fit([toks])
        two = [[toks[i] for i in g] for g in _split_lines(toks)]
        if fs < full and fit(two) > fs:          # not full size on one line: two lines, bigger
            lines, fs = two, fit(two)
        blocks.append((lang, lines, fs))

    cap_size = cap["size_ary"] if script.get("language") in ("ary", "ar") else int(cap["size"] * 0.95)
    room = int(H * cap["y_ratio"]) - cap_size - cap["outline"] - top          # down to the top of a two-line caption
    if cover:
        room = H - config.platforms()["safe_zone"]["bottom"] - top
    height = sum(len(ls) * int(fs * 1.3) for _, ls, fs in blocks) + 10 * (len(blocks) - 1)
    shrink = min(1.0, room / height) if blocks else 1.0

    ev: list[str] = []
    for lang, lines, fs in blocks:
        fs = int(fs * shrink)
        arabic = lang in ("ary", "ar")
        if arabic and any(_LATIN.search(t) for x in lines for t in x):   # digits, %, Latin words: own font
            rtl = line_rtl([t for x in lines for t in x])
            txt = r"\N".join(_line_markup(x, -1, rtl, base, base, _ar_fonts(fs)) for x in lines)
        else:
            txt = r"\N".join(rtl_mark(" ".join(x)) if arabic else " ".join(x) for x in lines)
        lh = int(fs * 1.3)
        ev.append(f"Dialogue: 2,{ass_time(0)},{ass_time(hook_s)},{_hook_style(lang)},,0,0,0,,{{\\an5\\pos({cx},{top + len(lines) * lh // 2})\\fs{fs}\\fad(0,160)}}{txt}")
        top += len(lines) * lh + 10
    return ev


def titles_srt(script: dict, timeline: dict, lang: str = "fr") -> str:
    """Hook title + on-screen keywords as their own SRT: the raw video carries no text, the editor adds it from this file."""
    cs = []
    for sc, tsc in zip(script["scenes"], timeline["scenes"]):
        kw = (sc.get("on_screen") or "").strip()
        if kw and tsc["n"] > 1:
            cs.append({"start": tsc["start"] + 0.1, "end": tsc["end"], "text": kw})
    title = ((script.get("hook_title") or {}).get(lang) or "").strip()
    if title:
        end = float(config.settings()["render"].get("hook_seconds", 2.4))
        cs.insert(0, {"start": 0.0, "end": min([end] + [c["start"] for c in cs]), "text": title})
    return to_srt(cs)


def hook_ass(script: dict, out: Path) -> Path:
    """ASS file with only the hook title, at time 0 (1080x1920): burned on the cover image."""
    out.write_text(_header() + "\n".join(_hook_events(script, cover=True)) + "\n", encoding="utf-8")
    return out


def build_ass(script: dict, timeline: dict, words: list[list[dict]], out: Path, hook_langs: list[str] | None = None) -> Path:
    cap, rn = config.settings()["captions"], config.settings()["render"]
    W, H = rn["width"], rn["height"]
    base, hi = ass_color(cap["color"]), ass_color(cap["highlight"])
    y = int(H * cap["y_ratio"])
    cx = W // 2 - 45   # nudge left: the right-hand UI column (like/share) is ~150 px wide

    # 1) hook title
    ev = _hook_events(script, hook_langs)

    # 2) per-scene keyword stamps (below the chin on avatar scenes, upper third on b-roll)
    free = str(config.series()["series"].get(script.get("series"), {}).get("avatar", "")).lower() == "none"
    for sc, tsc in zip(script["scenes"], timeline["scenes"]):
        kw = esc(sc.get("on_screen", "")).strip()
        if kw and tsc["n"] > 1:
            t0 = tsc["start"] + 0.1
            t1 = tsc["end"] if free else min(tsc["end"], t0 + 2.4)   # avatar-free format: the keyword stays for the whole shot
            style = "StampAr" if _AR_LETTER.search(kw) else "StampLat"   # one Arabic word makes it a right-to-left stamp
            ys = int(H * (cap.get("face_safe_top", 0.47) + 0.035 if sc.get("visual") == "avatar" else 0.30))
            if style == "StampAr":
                toks = [w["text"] for w in join_units([{"text": t, "end": 0} for t in kw.split()])]
                if any(_LATIN.search(t) for t in toks):     # digits, %, Latin words: own font, as in the captions
                    kw = _line_markup(toks, -1, line_rtl(toks), "&H00151515", "&H00151515", _ar_fonts(int(cap["size"] * 0.72)))
                else:
                    kw = rtl_mark(kw)
            ev.append(f"Dialogue: 2,{ass_time(t0)},{ass_time(t1)},{style},,0,0,0,,{{\\an5\\pos({cx},{ys})\\fad(100,120)}}{kw}")

    banner = rn.get("guide_banner")
    if banner:   # guide cut: a permanent label so this file is never mistaken for a publishable video
        ev.append(f"Dialogue: 3,{ass_time(0)},{ass_time(timeline['total'] + 1)},Guide,,0,0,0,,{{\\an5\\pos({W // 2},{int(H * 0.055)})}}{esc(banner)}")

    # 3) word-pop captions. Chunks never overlap: the last word of a chunk is clamped to the next chunk's start.
    all_chunks = [ch for sc_words in words for ch in chunk(sc_words)]
    arabic = any(_AR.search(w["text"]) for ch in all_chunks for w in ch)   # Darija video: every chunk gets the Arabic size
    for ci, ch in enumerate(all_chunks):
        tokens = [esc(w["text"]) for w in ch]
        style, fonts = "CapLat", None
        if arabic:
            widest = max(_width(" ".join(tokens[i] for i in g), True) for g in _split_lines(tokens))
            style, fonts = "CapAr", _ar_fonts(int(min(cap["size_ary"], _safe_width() / widest)))
        nxt = all_chunks[ci + 1][0]["start"] if ci + 1 < len(all_chunks) else float("inf")
        for i, w in enumerate(ch):
            t0 = w["start"]
            t1 = ch[i + 1]["start"] if i + 1 < len(ch) else min(w["end"] + 0.12, nxt)
            if t1 - t0 < 0.03:
                continue
            anim = r"{\fscx92\fscy92\t(0,110,\fscx100\fscy100)}" if i == 0 else ""
            ev.append(f"Dialogue: 1,{ass_time(t0)},{ass_time(t1)},{style},,0,0,0,,{{\\an5\\pos({cx},{y})}}{anim}{chunk_markup(tokens, i, base, hi, fonts)}")
    out.write_text(_header() + "\n".join(ev) + "\n", encoding="utf-8")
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


def _font_runs(text: str, color: str, rtl: bool, fonts: tuple[str, str]) -> str:
    """One block of an Arabic-video line with each run in the font that has its glyphs. A block that mixes runs
    ('20 درهم', 'وcassia', '4°C،') is emitted in reverse order too, for the same libass reason as below."""
    parts = [text]
    if _LATIN.search(text):   # spaces are items of their own, so they stay between the same two runs when reversed
        parts = [x for p in _AR_RUN.split(text) for x in re.split(r"^(\s+)|(\s+)$", p) if x]
    def run(p: str) -> str:
        if p.isspace():
            return p
        latin = _LATIN.search(p)
        if rtl and not any(c.isalnum() for c in p):
            p = p.translate(_MIRROR)          # a bracket alone in its run is not mirrored by libass
        elif rtl:
            p = rtl_mark(p)
        return f"{{\\c{color}{fonts[1] if latin else fonts[0]}}}{p}"

    return "".join(run(p) for p in (reversed(parts) if rtl else parts))


def _line_markup(tokens: list[str], hi: int, rtl: bool, base: str, hl: str, fonts: tuple[str, str] | None = None) -> str:
    """One caption line with word `hi` highlighted.

    libass (without whole-text layout, the ffmpeg default) lays colour-override blocks out left-to-right even in an
    RTL paragraph. So for RTL lines we emit the blocks in REVERSE logical order, one block per word (consecutive
    Latin words stay together so 'papier absorbant' keeps its natural order). Verified pixel-wise in tests/.
    """
    foreign = [not _AR.search(t) for t in tokens]
    # a lone sign ('=') next to an Arabic word is not part of the Latin phrase on its other side
    latin = [f and (any(c.isalnum() for c in t) or (0 < i < len(tokens) - 1 and foreign[i - 1] and foreign[i + 1]))
             for i, (t, f) in enumerate(zip(tokens, foreign))]
    units: list[list[int]] = []
    for i in range(len(tokens)):
        if rtl and units and latin[i] and latin[i - 1]:
            units[-1].append(i)
        else:
            units.append([i])
    if rtl:
        units.reverse()
    blocks = [(hl if hi in u else base, " ".join(tokens[i] for i in u)) for u in units]
    if fonts:   # libass merges neighbours of identical style into one run (and reverses their words again): vary the shadow alpha by 1
        return " ".join(_font_runs(t, rf"{c}\4a&H9{6 + n % 2}&", rtl, fonts) for n, (c, t) in enumerate(blocks))
    return " ".join(f"{{\\c{c}}}{t}" for c, t in blocks)


def chunk_markup(tokens: list[str], hi: int, base: str, hl: str, fonts: tuple[str, str] | None = None) -> str:
    rtl = line_rtl(tokens) if fonts else is_rtl(" ".join(tokens))
    lines = _split_lines(tokens)
    out = []
    for idxs in lines:
        out.append(_line_markup([tokens[i] for i in idxs], hi - idxs[0] if hi in idxs else -1, rtl, base, hl, fonts))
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
        for w in join_units(sc):
            width = sum(len(x["text"]) + 1 for x in cur) + len(w["text"])
            if cur and (width > max_chars * max_lines or (_END.search(cur[-1]["text"]) and width > max_chars * 0.5)):
                out.append(cur); cur = []
            cur.append(w)
        if cur:
            out.append(cur)
    res = []
    for i, c in enumerate(out):
        nxt = out[i + 1][0]["start"] if i + 1 < len(out) else float("inf")
        toks = [w["text"] for w in c]
        text = " ".join(toks)
        if len(text) > max_chars and len(toks) > 1:   # two balanced lines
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
