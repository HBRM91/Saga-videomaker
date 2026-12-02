"""Weekly content plan: which series on which day, which idea, at which time (Africa/Casablanca)."""
from __future__ import annotations

import datetime as dt

from . import config, ideas, store

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
PLAN = lambda: config.DATA_DIR / "plan.json"   # noqa: E731


def next_monday(today: dt.date | None = None) -> dt.date:
    today = today or dt.date.today()
    return today + dt.timedelta(days=(7 - today.weekday()) % 7 or 7)


def make_plan(start: dt.date | None = None, ensure_ideas: bool = True, today: dt.date | None = None) -> list[dict]:
    cad = config.series()["cadence"]
    start = start or next_monday(today)
    n = int(cad["videos_per_week"])
    template = cad["weekly_template"]
    days = [d for d in DAYS if d in template][:n]
    slots = cad["slots"]
    plan, used = [], set()
    for k, day in enumerate(days):
        key = template[day]
        idea = ideas.best_unused(key)
        if idea is None or idea["id"] in used:
            if ensure_ideas:
                ideas.generate(n=6, series_key=key, today=today)
                idea = ideas.best_unused(key)
        if idea is None:
            plan.append({"date": (start + dt.timedelta(days=DAYS.index(day))).isoformat(), "time": slots[k % len(slots)],
                         "series": key, "idea_id": None, "project": None, "status": "needs-idea"})
            continue
        used.add(idea["id"])
        ideas.set_status(idea["id"], "planned")
        plan.append({"date": (start + dt.timedelta(days=DAYS.index(day))).isoformat(), "time": slots[(k + 1) % len(slots)],
                     "series": key, "idea_id": idea["id"], "title": idea["working_title"], "project": None, "status": "planned"})
    store.write_json(PLAN(), plan)
    return plan


def load() -> list[dict]:
    return store.read_json(PLAN(), [])


def save(plan: list[dict]) -> None:
    store.write_json(PLAN(), plan)


def format_plan(plan: list[dict]) -> str:
    tz = config.series()["cadence"]["timezone"]
    rows = [f"Content plan ({tz})"]
    for e in plan:
        d = dt.date.fromisoformat(e["date"])
        rows.append(f"  {d:%a %d %b} {e['time']}  {e['series']:<16} {e.get('title') or '(needs idea)'}  [{e['status']}]")
    return "\n".join(rows)
