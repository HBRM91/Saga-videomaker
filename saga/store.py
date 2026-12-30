"""Project folders and resumable stage state. One video = one folder under output/."""
from __future__ import annotations

import datetime as dt
import json
import re
import unicodedata
from pathlib import Path

from . import config

STAGES = ["script", "factcheck", "approved", "voice", "visuals", "render", "package"]


def slugify(text: str, maxlen: int = 40) -> str:
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-zA-Z0-9]+", "-", t).strip("-").lower()
    return (t or "video")[:maxlen].strip("-")


def read_json(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


DELIVERY = "livraison"      # per project: the raw video, subtitle files and thumbnail that are handed over

class Project:
    def __init__(self, path: Path):
        self.dir = Path(path)
        self.id = self.dir.name

    # -- creation / lookup
    @classmethod
    def create(cls, title: str, date: dt.date | None = None) -> "Project":
        config.ensure_dirs()
        date = date or dt.date.today()
        base = f"{date.isoformat()}_{slugify(title)}"
        p, n = config.OUTPUT_DIR / base, 2
        while p.exists():
            p = config.OUTPUT_DIR / f"{base}-{n}"
            n += 1
        p.mkdir(parents=True)
        return cls(p)

    @classmethod
    def find(cls, ref: str) -> "Project":
        cand = Path(ref)
        if cand.is_dir() and (cand / "script.json").exists():
            return cls(cand)
        direct = config.OUTPUT_DIR / ref
        if direct.is_dir():
            return cls(direct)
        matches = sorted(p for p in config.OUTPUT_DIR.glob("*") if ref in p.name and p.is_dir())
        if len(matches) == 1:
            return cls(matches[0])
        if not matches:
            raise SystemExit(f"No project matching '{ref}' in {config.OUTPUT_DIR}")
        raise SystemExit("Ambiguous project, matches:\n  " + "\n  ".join(m.name for m in matches))

    @staticmethod
    def all() -> list["Project"]:
        if not config.OUTPUT_DIR.exists():
            return []
        return [Project(p) for p in sorted(config.OUTPUT_DIR.glob("*")) if (p / "script.json").exists()]

    # -- files
    def path(self, *parts: str) -> Path:
        return self.dir.joinpath(*parts)

    @property
    def script(self) -> dict:
        return read_json(self.path("script.json"), {})

    def save_script(self, s: dict) -> None:
        write_json(self.path("script.json"), s)

    @property
    def state(self) -> dict:
        return read_json(self.path("state.json"), {"stages": {}, "cost_usd": 0.0, "ledger": []})

    def mark(self, stage: str, status: str = "done", **extra) -> None:
        st = self.state
        st["stages"][stage] = {"status": status, "at": dt.datetime.now().isoformat(timespec="seconds"), **extra}
        write_json(self.path("state.json"), st)

    def add_cost(self, items: list[dict]) -> None:
        st = self.state
        st["ledger"].extend(items)
        st["cost_usd"] = round(sum(i["usd"] for i in st["ledger"]), 4)
        write_json(self.path("state.json"), st)

    def done(self, stage: str) -> bool:
        return self.state["stages"].get(stage, {}).get("status") == "done"
