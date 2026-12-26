"""Feedback loop: paste TikTok/Reels/Shorts analytics -> what to repeat, what to drop -> feeds the idea engine."""
from __future__ import annotations

import csv
import difflib
import json
import re
import statistics
import unicodedata
from pathlib import Path

from . import config, ideas, llm, store

MIN_POSTS = 8   # same rule as the studio statistics tab: fewer posts than this = not enough data
# Specific columns first: a header is claimed once ("Non-follower share" must not be read as shares).
COLS = {
    "ai_label": ("ai label", "ai info", "etiquette ia", "infos ia", "mention ia"),
    "nonfollower": ("non follower", "non abonne"),
    "view_3s": ("3 second view rate", "3 sec view rate", "taux de vues de 3 secondes", "taux de visionnage de 3 secondes"),
    "skip_rate": ("skip rate", "taux de passage", "taux de saut", "taux de skip"),
    "avg_watch": ("average watch time", "avg watch", "average view duration", "avg view", "temps de visionnage moyen",
                  "temps moyen de visionnage", "duree moyenne de visionnage", "duree moyenne de lecture"),
    "duration": ("video duration", "duration", "duree de la video", "duree"),
    "completion": ("watched full video", "completion", "full video", "retention"),
    "reach": ("accounts reached", "reach", "comptes atteints", "comptes touches", "portee"),
    "followers": ("new followers", "followers gained", "subscribers", "new subs", "follows", "nouveaux abonnes", "abonnements"),
    "shares": ("sends", "envois", "shares", "share", "partages"),
    "saves": ("saves", "favorites", "bookmarks", "save", "enregistrements"),
    "comments": ("comments", "comment", "commentaires"),
    "likes": ("likes", "like", "j aime"),
    "date": ("publish time", "post time", "date", "posted", "publish"),
    "views": ("video views", "views", "plays", "view", "vues", "lectures"),
    "title": ("video title", "title", "description", "caption", "video", "titre", "legende"),
}
NUMBERS = ("reach", "nonfollower", "skip_rate", "view_3s", "likes", "comments", "shares", "saves", "completion", "followers")
RATIOS = ("sends_per_reach", "likes_per_reach", "watch_ratio")


def _norm(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def _num(x) -> float | None:
    """None when the cell is absent or unreadable, so a missing column is never counted as zero."""
    x = re.sub(r"[\s%]", "", str(x or ""))
    x = x.replace(",", "") if re.fullmatch(r"[1-9]\d{0,2}(,\d{3})+(\.\d+)?[kK]?", x) else x.replace(",", ".")
    mult = 1.0
    if x[-1:].lower() == "k":
        x, mult = x[:-1], 1000.0
    try:
        return float(x) * mult
    except ValueError:
        return None


def _secs(x) -> float | None:
    """'9.5', '9,5 s', '1 min 5 s', '0:12' -> seconds."""
    t = str(x or "").strip().lower()
    clock = re.fullmatch(r"(\d+):(\d\d)", t)
    if clock:
        return int(clock[1]) * 60.0 + int(clock[2])
    m = re.fullmatch(r"(?:(\d+)\s*min\s*)?([\d.,]+)\s*s(?:ec(?:ondes?|onds?)?)?", t)
    if m and _num(m[2]) is not None:
        return int(m[1] or 0) * 60 + _num(m[2])
    return _num(t)


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        first = f.readline()
        f.seek(0)
        rd = csv.DictReader(f, delimiter=max(",;\t", key=first.count))   # French exports often use ';'
        headers = {h: _norm(h) for h in rd.fieldnames or []}
        mapping: dict[str, str] = {}
        for fits in (lambda low, n: low == n, lambda low, n: n in low):   # exact headers first, then partial ones
            for key, names in COLS.items():
                for n in names:
                    for raw, low in headers.items():
                        if key not in mapping and raw not in mapping.values() and fits(low, n):
                            mapping[key] = raw
        rows = []
        for r in rd:
            row = {k: r.get(v) or "" for k, v in mapping.items()}
            row["views"] = _num(row.get("views")) or 0.0
            for k in NUMBERS:
                row[k] = _num(row.get(k))
            for k in ("avg_watch", "duration"):
                row[k] = _secs(row.get(k))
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
        published = store.read_json(p.path("publish.json"), {})             # what `saga published` recorded
        parts += [e.get("caption", "") for e in published.values()]
        one = published.get("instagram") or next(iter(published.values()), {})  # the CSV is Instagram Insights
        if one.get("ai_label_required") and not one.get("ai_label"):
            post = {**post, "ai_label": False}
        cands.append((p, [x for x in parts if x], post))
    for r in rows:
        t = (r.get("title") or "").strip()
        best, score, record = None, 0.0, {}
        for p, parts, post in cands:
            sc = max((_score(t, x) for x in parts), default=0.0) if t else 0.0
            if sc > score:
                best, score, record = p, sc, post
        if best and score >= 0.5:
            s = best.script
            r.update(project=best.id, series=s["series"], hook=s["scenes"][0]["text"], language=s["language"],
                     est_len=round(sum(len(x["text"].split()) for x in s["scenes"]) / 2.0))
            if "ai_label" in record and not r.get("ai_label"):
                r["ai_label"] = record["ai_label"]
    return rows


def stats(rows: list[dict]) -> dict:
    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault(r.get("series", "unmatched"), []).append(r)
    out = {}
    for k, v in by.items():
        views = [x["views"] for x in v]
        out[k] = {"videos": len(v), "median_views": statistics.median(views), "best_views": max(views),
                  "avg_completion_pct": round(statistics.mean(x["completion"] or 0 for x in v), 1),
                  "save_share_rate_pct": round(100 * sum((x["saves"] or 0) + (x["shares"] or 0) for x in v) / max(sum(views), 1), 2),
                  "new_followers": int(sum(x["followers"] or 0 for x in v))}
    return out


def _ratio(a: float | None, b: float | None) -> float | None:
    return round(a / b, 4) if a is not None and b else None


def reels(rows: list[dict]) -> tuple[list[dict], dict]:
    """Per reel: sends/reach, likes/reach, watch time/duration, each compared with the account median of the export."""
    out = [{"title": r.get("title", ""), "date": r.get("date", ""), "project": r.get("project"),
            **{k: r.get(k) for k in ("reach", "nonfollower", "skip_rate", "view_3s", "avg_watch", "duration", "shares")},
            "follows": r.get("followers"),
            "sends_per_reach": _ratio(r.get("shares"), r.get("reach")),
            "likes_per_reach": _ratio(r.get("likes"), r.get("reach")),
            "watch_ratio": _ratio(r.get("avg_watch"), r.get("duration")),
            "vs_median": {}} for r in rows]
    medians = {}
    for k in RATIOS:
        values = [x[k] for x in out if x[k] is not None]
        if len(values) < MIN_POSTS:
            continue
        med = medians[k] = statistics.median(values)
        for x in out:
            if x[k] is not None:
                x["vs_median"][k] = "au-dessus" if x[k] > med else "en dessous" if x[k] < med else "dans la médiane"
    return out, medians


def _unlabelled(value) -> bool:
    """True only when the record explicitly says there is no AI label (an absent or empty field says nothing)."""
    return _norm(str(value)) in ("no", "non", "false", "0", "aucune", "sans")


def ingest(csv_path: Path) -> dict:
    rows = match(read_csv(csv_path))
    st = stats(rows)
    per_reel, medians = reels(rows)
    prev = store.read_json(ideas.LEARN_FILE(), {})
    enough = len(rows) >= MIN_POSTS
    if not enough:
        note = f"Pas assez de données : {len(rows)} publication(s), il en faut au moins {MIN_POSTS} pour comparer."
    elif medians:
        note = f"{len(rows)} publications, comparées à la médiane du compte."
    else:
        note = "Aucune comparaison possible : portée ou durée absentes de l'export."
    res = {"stats": st, "analysis": prev.get("analysis"), "videos_analysed": len(rows), "reels": per_reel, "medians": medians,
           "min_posts": MIN_POSTS, "enough": enough, "note": note,
           "no_ai_label": [r.get("title") or r.get("project") or "" for r in rows if _unlabelled(r.get("ai_label"))]}
    store.write_json(ideas.LEARN_FILE(), res)   # saved BEFORE the text model: the analysis is optional, the numbers are not
    system = llm.prompt("learn")
    user = json.dumps({"per_video": rows[:60], "per_series": st, "account_medians": medians,
                       "previous_learnings": prev.get("analysis")}, ensure_ascii=False, indent=1)
    try:
        res["analysis"], _ = llm.ask_json("learn", system, user, max_tokens=3000)
    except llm.NeedsSession:
        return {**res, "analysis": {"note": "Statistiques enregistrées. Analyse non écrite (mode session) : demande-la à Claude dans la session.",
                                    "comparaison": note, "sans_mention_ia": res["no_ai_label"]}}
    store.write_json(ideas.LEARN_FILE(), res)
    return res
