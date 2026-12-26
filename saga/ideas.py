"""Idea engine: turns brand + season + learnings + inbox into a ranked bank of video ideas."""
from __future__ import annotations

import datetime as dt
import difflib
import hashlib
import json
from pathlib import Path

from . import config, llm, store

IDEAS_FILE = lambda: config.DATA_DIR / "ideas.jsonl"          # noqa: E731
INBOX_FILE = lambda: config.DATA_DIR / "inbox.txt"            # noqa: E731
LEARN_FILE = lambda: config.DATA_DIR / "learnings.json"       # noqa: E731

RISK_PENALTY = {"low": 0.0, "medium": 0.6, "high": 1.5}


def load_all() -> list[dict]:
    p = IDEAS_FILE()
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def save_all(items: list[dict]) -> None:
    config.ensure_dirs()
    IDEAS_FILE().write_text("\n".join(json.dumps(i, ensure_ascii=False) for i in items) + "\n", encoding="utf-8")


def score(idea: dict) -> float:
    s = (float(idea.get("virality", 5)) * 1.0 + float(idea.get("feasibility", 5)) * 0.6
         + float(idea.get("season_fit", 0)) * 1.2 - RISK_PENALTY.get(idea.get("claim_risk", "medium"), 0.6))
    return round(s, 2)


def idea_id(idea: dict) -> str:
    return "i-" + hashlib.sha1((idea.get("series", "") + idea.get("working_title", "")).encode()).hexdigest()[:6]


def season_context(today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    sea = config.seasonal()
    m = sea["months"].get(today.month, {})
    nxt = sea["months"].get(today.month % 12 + 1, {})
    return {"today": today.isoformat(), "this_month": m, "next_month": nxt, "evergreen": sea.get("evergreen", [])}


def _done_titles() -> list[str]:
    titles = [i.get("working_title", "") for i in load_all()]
    titles += [p.script.get("title", "") for p in store.Project.all()]
    return [t for t in titles if t]


def _too_similar(title: str, existing: list[str]) -> bool:
    t = title.lower()
    return any(difflib.SequenceMatcher(None, t, e.lower()).ratio() > 0.78 for e in existing)


def propose(n: int = 12, theme: str | None = None, series_key: str | None = None, today: dt.date | None = None,
            avoid: list[str] | None = None) -> list[dict]:
    """One LLM call -> raw ideas (no file access, safe to run in parallel threads)."""
    ser = config.series()["series"]
    if series_key and series_key not in ser:
        raise SystemExit(f"Unknown series '{series_key}'. Available: {', '.join(ser)}")
    series_view = {k: {kk: v[kk] for kk in ("name_fr", "weight", "claim_risk", "promise", "structure", "visuals")}
                   for k, v in ser.items() if not series_key or k == series_key}
    inbox = INBOX_FILE().read_text(encoding="utf-8").strip() if INBOX_FILE().exists() else ""
    learn = json.loads(LEARN_FILE().read_text(encoding="utf-8")) if LEARN_FILE().exists() else None
    if learn:
        learn.pop("reels", None)          # the per-reel figures stay in the file; the prompt needs the summaries only
    system = llm.prompt("ideas", brand=llm.brand_context(), series=series_view, market=(config.CONFIG_DIR / "market_morocco.md").read_text(encoding="utf-8"),
                        hooks=(config.PROMPT_DIR / "hooks.md").read_text(encoding="utf-8"))
    user = json.dumps({
        "how_many_ideas": n,
        "theme_requested": theme or "",
        "only_series": series_key or "all, proportional to weights",
        "SEASON": season_context(today),
        "ALREADY_DONE": (avoid if avoid is not None else _done_titles())[-60:],
        "AUDIENCE_INBOX (questions, comments, doubts sent by followers; highest priority if present)": inbox[-3000:],
        "LEARNINGS": learn or "none yet",
    }, ensure_ascii=False, indent=1)
    raw, _ = llm.ask_json("ideas", system, user, max_tokens=12000)
    return raw if isinstance(raw, list) else raw.get("ideas", [])


def register(raw: list[dict]) -> list[dict]:
    """Dedupe against everything already in the bank, score, save. Returns the ideas that were added (best first)."""
    ser = config.series()["series"]
    existing = _done_titles()
    bank = load_all()
    added = []
    now = dt.datetime.now().isoformat(timespec="seconds")
    for it in raw:
        if it.get("series") not in ser or not it.get("working_title"):
            continue
        if _too_similar(it["working_title"], existing):
            continue
        it.setdefault("claim_risk", "medium")
        it["id"], it["score"], it["status"], it["created"] = idea_id(it), score(it), "new", now
        existing.append(it["working_title"])
        added.append(it)
    bank.extend(added)
    save_all(bank)
    return sorted(added, key=lambda i: -i["score"])


def generate(n: int = 12, theme: str | None = None, series_key: str | None = None, today: dt.date | None = None) -> list[dict]:
    return register(propose(n, theme, series_key, today))


def pick(ref: str) -> dict:
    for i in load_all():
        if i["id"] == ref:
            return i
    raise SystemExit(f"Idea '{ref}' not found. Run `saga ideas --list`.")


def best_unused(series_key: str) -> dict | None:
    pool = [i for i in load_all() if i.get("series") == series_key and i.get("status") == "new"]
    return max(pool, key=lambda i: i["score"]) if pool else None


def set_status(idea_id_: str, status: str, project: str | None = None) -> None:
    items = load_all()
    for i in items:
        if i["id"] == idea_id_:
            i["status"] = status
            if project:
                i["project"] = project
    save_all(items)


def format_list(items: list[dict], limit: int = 30) -> str:
    rows = []
    for i in sorted(items, key=lambda x: -x.get("score", 0))[:limit]:
        hook = (i.get("hooks") or [{}])[0]
        rows.append(f"{i['id']}  [{i['score']:>5}] {i['series']:<16} {i.get('status','new'):<6} risk={i.get('claim_risk','?'):<6} "
                    f"{i['working_title']}\n          hook FR : {hook.get('fr','')}\n          hook ARY: {hook.get('ary','')}")
    return "\n".join(rows) or "No ideas yet. Run `saga ideas`."
