"""Convertit les photos brutes (tools/images/raw/<id>.jpg) en webp 480/960/1440 et écrit img/CREDITS.json."""
import json, pathlib
from PIL import Image

here = pathlib.Path(__file__).resolve().parent
out = here.parent.parent / "docs" / "bank" / "site" / "img"
out.mkdir(exist_ok=True)
credits = []
for s in json.loads((here / "sources.json").read_text(encoding="utf-8")):
    raw = here / "raw" / f"{s['id']}.jpg"
    if not raw.exists():
        raise SystemExit(f"photo brute manquante: {raw} (télécharger via le connecteur Unsplash)")
    im = Image.open(raw).convert("RGB")
    for w in (480, 960, 1400):
        h = round(im.height * w / im.width)
        im.resize((w, h), Image.LANCZOS).save(out / f"{s['slug']}-{w}.webp", "WEBP", quality=72, method=6)
    entry = {k: s[k] for k in ("slug", "id", "photographe", "alt_fr") if k in s}
    entry["url_photo"] = f"https://unsplash.com/photos/{s['id']}"
    entry["url_unsplash"] = "https://unsplash.com/?utm_source=chef_jaouad_studio&utm_medium=referral"
    entry["licence"] = "Licence Unsplash (usage libre, crédit apprécié)"
    if "drapeau" in s:
        entry["drapeau"] = s["drapeau"]
    credits.append(entry)
(out / "CREDITS.json").write_text(json.dumps(credits, ensure_ascii=False, indent=2), encoding="utf-8")
print(len(credits), "photos →", out)
