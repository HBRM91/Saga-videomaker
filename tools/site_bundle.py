"""Embarque tout le site (texte + binaire) dans un dict, pour le Worker."""
import base64
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "docs" / "bank" / "site"
TEXT = {
    ".html": "text/html; charset=utf-8", ".json": "application/json; charset=utf-8",
    ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml", ".webmanifest": "application/manifest+json",
    ".csv": "text/csv; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
}
BINARY = {
    ".woff2": "font/woff2", ".png": "image/png", ".jpg": "image/jpeg",
    ".webp": "image/webp", ".avif": "image/avif", ".ico": "image/x-icon",
}


def collect_files(base: pathlib.Path = SITE) -> dict:
    files = {}
    for p in sorted(base.rglob("*")):
        if not p.is_file():
            continue
        key = p.relative_to(base).as_posix()
        ext = p.suffix.lower()
        if ext in TEXT:
            files[key] = {"type": TEXT[ext], "body": p.read_text(encoding="utf-8")}
        elif ext in BINARY:
            files[key] = {"type": BINARY[ext], "b64": base64.b64encode(p.read_bytes()).decode("ascii")}
        else:
            raise SystemExit(f"Type de fichier non géré dans le site : {key}")
    return files
