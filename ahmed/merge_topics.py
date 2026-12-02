"""Merge data/parts/topics_*.json into data/topics.json ordered by id."""
import json, pathlib
root = pathlib.Path(__file__).resolve().parent / "data"
allt = [t for f in sorted((root / "parts").glob("topics_*.json")) for t in json.loads(f.read_text(encoding="utf-8"))]
allt.sort(key=lambda t: t["id"])
(root / "topics.json").write_text(json.dumps(allt, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(allt), "topics ->", root / "topics.json")
