"""Embed docs/bank/site into one Worker script: deploy/dist/worker.js."""
import json, pathlib
root = pathlib.Path(__file__).resolve().parent
site = root.parent / "docs" / "bank" / "site"
types = {".html": "text/html; charset=utf-8", ".json": "application/json; charset=utf-8"}
files = {p.name: {"type": types[p.suffix], "body": p.read_text(encoding="utf-8")} for p in sorted(site.iterdir()) if p.suffix in types}
out = root / "dist"; out.mkdir(exist_ok=True)
js = (root / "worker.template.js").read_text(encoding="utf-8").replace("__FILES__", json.dumps(files, ensure_ascii=False))
(out / "worker.js").write_text(js, encoding="utf-8")
print(f"{out/'worker.js'}  {len(js)//1024} KB, files: {', '.join(files)}")
