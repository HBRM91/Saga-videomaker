"""Embed docs/bank/site into one Worker script: deploy/dist/worker.js."""
import json, pathlib, sys
root = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(root.parent / "tools"))
from site_bundle import collect_files  # noqa: E402

files = collect_files()
out = root / "dist"; out.mkdir(exist_ok=True)
js = (root / "worker.template.js").read_text(encoding="utf-8").replace("__FILES__", json.dumps(files, ensure_ascii=False))
(out / "worker.js").write_text(js, encoding="utf-8")
print(f"{out/'worker.js'}  {len(js)//1024} KB, {len(files)} fichiers")
