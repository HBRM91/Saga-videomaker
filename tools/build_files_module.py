"""Écrit worker/src/files.generated.js (le site embarqué). Ignoré par git."""
import json, pathlib, sys
here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from site_bundle import collect_files  # noqa: E402

out = here.parent / "worker" / "src" / "files.generated.js"
files = collect_files()
out.write_text("export const FILES = " + json.dumps(files, ensure_ascii=False) + ";\n", encoding="utf-8")
print(f"{out}  {out.stat().st_size // 1024} Ko, {len(files)} fichiers")
