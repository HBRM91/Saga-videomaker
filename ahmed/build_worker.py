"""Embed ahmed/site + merged topics into one Worker script: ahmed/dist/worker.js."""
import json, pathlib
root = pathlib.Path(__file__).resolve().parent
files = {"index.html": {"type": "text/html; charset=utf-8", "body": (root / "site" / "index.html").read_text(encoding="utf-8")}}
topics = root / "data" / "topics.json"
files["topics.json"] = {"type": "application/json; charset=utf-8", "body": topics.read_text(encoding="utf-8") if topics.exists() else "[]"}
out = root / "dist"; out.mkdir(exist_ok=True)
js = (root / "worker.template.js").read_text(encoding="utf-8").replace("__FILES__", json.dumps(files, ensure_ascii=False))
(out / "worker.js").write_text(js, encoding="utf-8")
print(f"{out/'worker.js'}  {len(js)//1024} KB")
