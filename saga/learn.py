"""Feedback loop: paste TikTok/Reels/Shorts analytics -> what to repeat, what to drop -> feeds the idea engine."""
from __future__ import annotations

import csv
import difflib
import json
import statistics
from pathlib import Path

from . import config, ideas, llm, store

COLS = {
    "title": ("video title", "title", "description", "caption", "video"),
    "date": ("date", "post time", "posted", "publish"),
    "views": ("video views", "views", "plays", "view"),
    "likes": ("likes", "like"),
    "comments": ("comments", "comment"),
    "shares": ("shares", "share"),
    "saves": ("saves", "favorites", "bookmarks", "save"),
    "avg_watch": ("average watch time", "avg watch", "average view duration", "avg view"),
    "completion": ("watched full video", "completion", "full video", "retention"),
    "followers": ("new followers", "followers gained", "subscribers", "new subs"),
}


def _num(x) -> float:
    if x is None:
        return 0.0
    x = str(x).strip().replace(",", "").replace("%", "").replace("s", "")
    mult = 1.0
    if x[-1:].lower() == "k":
        x, mult = x[:-1], 1000.0
    try:
        return float(x) * mult
    except ValueError:
        return 0.0


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        headers = {h: h.lower().strip() for h in rd.fieldnames or []}
        mapping: dict[str, str] = {}
        for key, names in COLS.items():
            for raw, low in headers.items():
                if key not in mapping and any(n == low or n in low for n in names):
                    mapping[key] = raw
        rows = []
        for r in rd:
            row = {k: r.get(v, "") for k, v in mapping.items()}
            row["views"] = _num(row.get("views"))
            for k in ("likes", "comments", "shares", "saves", "avg_watch", "completion", "followers"):
                row[k] = _num(row.get(k))
            rows.append(row)
        return rows


def _tokens(t: str) -> set[str]:
    return {w for w in "".join(c if c.isalnum() else " " for c in t.lower()).split() if len(w) > 2}


def _score(row_title: str, part: str) -> float:
    """Best of: character similarity and share of the row's words found in the part."""
    a, b = _tokens(row_title), _tokens(part)
    overlap = len(a & b) / len(a) if a else 0.0
    return max(difflib.SequenceMatcher(None, row_title.lower()[:120], part.lower()[:120]).ratio(), overlap)


def match(rows: list[dict]) -> list[dict]:
    """Join each analytics row to the project it came from (by title / caption / hook text)."""
    cands = []
    for p in store.Project.all():
        s = p.script
        post = store.read_json(p.path("post.json"), {})
        copy = post.get("copy") or {}
        parts = [s.get("title", ""), (copy.get("tiktok") or {}).get("caption", ""), (copy.get("youtube") or {}).get("title", ""),
                 s["scenes"][0]["text"]]
        cands.append((p, [x for x in parts if x]))
    for r in rows:
        t = (r.get("title") or "").strip()
        best, score = None, 0.0
        for p, parts in cands:
            sc = max((_score(t, x) for x in parts), default=0.0) if t else 0.0
            if sc > score:
                best, score = p, sc
        if best and score >= 0.5:
            s = best.script
            r.update(project=best.id, series=s["series"], hook=s["scenes"][0]["text"], language=s["language"],
                     est_len=round(sum(len(x["text"].split()) for x in s["scenes"]) / 2.0))
    return rows


def stats(rows: list[dict]) -> dict:
    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault(r.get("series", "unmatched"), []).append(r)
    out = {}
    for k, v in by.items():
        views = [x["views"] for x in v]
        out[k] = {"videos": len(v), "median_views": statistics.median(views), "best_views": max(views),
                  "avg_completion_pct": round(statistics.mean(x["completion"] for x in v), 1),
                  "save_share_rate_pct": round(100 * sum(x["saves"] + x["shares"] for x in v) / max(sum(views), 1), 2),
                  "new_followers": int(sum(x["followers"] for x in v))}
    return out


def ingest(csv_path: Path) -> dict:
    rows = match(read_csv(csv_path))
    st = stats(rows)
    prev = store.read_json(ideas.LEARN_FILE(), {})
    system = llm.prompt("learn")
    user = json.dumps({"per_video": rows[:60], "per_series": st, "previous_learnings": prev.get("analysis")}, ensure_ascii=False, indent=1)
    analysis, _ = llm.ask_json("learn", system, user, max_tokens=3000)
    res = {"stats": st, "analysis": analysis, "videos_analysed": len(rows)}
    store.write_json(ideas.LEARN_FILE(), res)
    return res
