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


def match(rows: list[dict]) -> list[dict]:
    projs = store.Project.all()
    cands = []
    for p in projs:
        s = p.script
        post = store.read_json(p.path("post.json"), {})
        tt = (post.get("copy") or {}).get("tiktok", {}).get("caption", "")
        cands.append((p, " ".join([s.get("title", ""), tt, s["scenes"][0]["text"]]).lower()))
    for r in rows:
        t = (r.get("title") or "").lower()
        best, score = None, 0.0
        for p, blob in cands:
            sc = difflib.SequenceMatcher(None, t[:120], blob[:240]).ratio()
            if sc > score:
                best, score = p, sc
        if best and score > 0.35:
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
