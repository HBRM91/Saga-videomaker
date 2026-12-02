"""Word timing for karaoke captions.

We display the SCRIPT's spelling (what the writer approved) but take TIMING from speech-to-text.
Words are matched with difflib on a normalised form; unmatched words are interpolated between anchors.
If STT is unavailable we fall back to even spacing weighted by word length (accurate to ~0.2 s).
"""
from __future__ import annotations

import difflib
import re
import unicodedata

_AR_DIAC = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")
_PUNCT = re.compile(r"[^\w؀-ۿ]+", re.UNICODE)
_TAG = re.compile(r"\[[^\]]*\]")


def norm(tok: str) -> str:
    t = _TAG.sub("", tok)
    t = _AR_DIAC.sub("", t)
    t = t.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي", "گ": "ك", "ڤ": "ف", "پ": "ب"}))
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    return _PUNCT.sub("", t).lower()


def _similar(a: str, b: str) -> bool:
    return bool(a) and bool(b) and (a == b or difflib.SequenceMatcher(None, a, b).ratio() >= 0.72)


def match_tokens(a: list[str], b: list[str]) -> dict[int, int]:
    """Monotonic matching of normalised script tokens `a` to speech tokens `b` -> {index in a: index in b}.
    Exact blocks first (difflib), then a fuzzy pass inside the gaps (dialect spelling: وش ~ واش)."""
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    match: dict[int, int] = {}
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            match[blk.a + k] = blk.b + k
    used = set(match.values())
    for i in range(len(a)):
        if i in match:
            continue
        lo = max([match[j] for j in match if j < i], default=-1) + 1
        hi = min([match[j] for j in match if j > i], default=len(b))
        for j in range(lo, hi):
            if j not in used and _similar(a[i], b[j]):
                match[i] = j
                used.add(j)
                break
    return match


def even(script_words: list[str], t0: float, t1: float) -> list[dict]:
    w = [max(len(norm(x)), 1) for x in script_words]
    tot = sum(w) or 1
    out, t = [], t0
    for word, ww in zip(script_words, w):
        d = (t1 - t0) * ww / tot
        out.append({"text": word, "start": round(t, 3), "end": round(t + d, 3)})
        t += d
    return out


def align(script_words: list[str], stt_words: list[dict], t0: float, t1: float) -> list[dict]:
    """script_words: display tokens. stt_words: [{text,start,end}] relative to t0. Returns tokens with absolute times."""
    if not script_words:
        return []
    if not stt_words:
        return even(script_words, t0, t1)
    a = [norm(w) for w in script_words]
    b = [norm(w["text"]) for w in stt_words]
    match = match_tokens(a, b)
    starts: list[float | None] = [None] * len(a)
    ends: list[float | None] = [None] * len(a)
    for i, j in match.items():
        starts[i], ends[i] = t0 + stt_words[j]["start"], t0 + stt_words[j]["end"]
    # interpolate unmatched runs between anchors (weighted by length)
    i = 0
    while i < len(a):
        if starts[i] is not None:
            i += 1
            continue
        j = i
        while j < len(a) and starts[j] is None:
            j += 1
        left = ends[i - 1] if i > 0 else t0 + (stt_words[0]["start"] if stt_words else 0.0)
        right = starts[j] if j < len(a) else t0 + stt_words[-1]["end"]
        right = max(right, left + 0.05 * (j - i))
        for idx, ev in zip(range(i, j), even(script_words[i:j], left, right)):
            starts[idx], ends[idx] = ev["start"], ev["end"]
        i = j
    out, prev_end = [], t0
    for word, s_, e_ in zip(script_words, starts, ends):
        s_ = max(s_, prev_end)          # strictly monotonic
        e_ = max(e_, s_ + 0.04)
        out.append({"text": word, "start": round(s_, 3), "end": round(e_, 3)})
        prev_end = e_
    # captions must never outlive the scene window
    for o in out:
        o["start"], o["end"] = min(o["start"], t1 - 0.04), min(o["end"], t1)
    return out


def locate(scene_tokens: list[list[str]], stt_words: list[dict], total: float) -> dict:
    """Find where each script scene sits inside ONE continuous recording.

    Returns {"cuts": [t0, t1, ... tN] (scene i = cuts[i]..cuts[i+1]), "words": [[{text,start,end}] per scene], "ratio": share of
    script words found in the speech}. Displayed words use the approved script spelling when matched and the speech
    transcript otherwise, so captions always show what was REALLY said (the chef may improvise: he is the expert)."""
    flat = [(si, t) for si, toks in enumerate(scene_tokens) for t in toks]
    a = [norm(t) for _, t in flat]
    b = [norm(w["text"]) for w in stt_words]
    match = match_tokens(a, b)
    ratio = len(match) / max(len(a), 1)
    n = len(scene_tokens)
    first: list[float | None] = [None] * n
    last: list[float | None] = [None] * n
    for i, j in match.items():
        si = flat[i][0]
        w = stt_words[j]
        first[si] = w["start"] if first[si] is None else min(first[si], w["start"])
        last[si] = w["end"] if last[si] is None else max(last[si], w["end"])
    missing = [i + 1 for i in range(n) if first[i] is None and scene_tokens[i]]
    if missing:
        raise SystemExit(f"Scene(s) {missing} were not found in the recording (or the audio is too different from the script). "
                         "Re-record those lines, or check the language/spelling in script.json.")
    cuts = [0.0]
    for i in range(n - 1):
        cuts.append(round((last[i] + first[i + 1]) / 2, 3))
    cuts.append(round(total, 3))
    rev = {j: i for i, j in match.items()}
    words: list[list[dict]] = [[] for _ in range(n)]
    for j, w in enumerate(stt_words):
        si = max(k for k in range(n) if cuts[k] <= w["start"] + 1e-6) if w["start"] < total else n - 1
        text = flat[rev[j]][1] if j in rev else w["text"]
        words[min(si, n - 1)].append({"text": text, "start": round(w["start"], 3), "end": round(w["end"], 3)})
    return {"cuts": cuts, "words": words, "ratio": round(ratio, 3)}
