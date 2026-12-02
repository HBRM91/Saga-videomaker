#!/usr/bin/env python3
"""Publish one day of news to the site (Cloudflare KV) after validating it.
Usage: python3 ahmed/publish_news.py ahmed/data/news/YYYY-MM-DD.json
Auth: the environment's proxy injects the Cloudflare credential; or export CLOUDFLARE_API_TOKEN. No password is needed (the site password is a Worker secret)."""
import json, os, subprocess, sys, tempfile
from pathlib import Path

ACCOUNT = "b1b56dcea807e48c9d3bc918bf1266ec"
NAMESPACE = "269d78f1e26048a2b78dfe0692d78fda"
API = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/storage/kv/namespaces/{NAMESPACE}"
HERE = Path(__file__).resolve().parent


def cf(method, path, data=None, ctype="application/json"):
    cmd = ["curl", "-sS", "-X", method, API + path, "-H", f"content-type: {ctype}"]
    if os.environ.get("CLOUDFLARE_API_TOKEN"):
        cmd += ["-H", "Authorization: Bearer " + os.environ["CLOUDFLARE_API_TOKEN"]]
    if data is not None:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        tmp.write(data); tmp.close()
        cmd += ["--data-binary", "@" + tmp.name]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if data is not None:
        os.unlink(tmp.name)
    return out.stdout


def main(path):
    if subprocess.run([sys.executable, str(HERE / "validate.py"), "news", path]).returncode:
        sys.exit("validation failed: not published")
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    date = d["date"]
    r = json.loads(cf("PUT", f"/values/news:{date}", json.dumps(d, ensure_ascii=False), "text/plain"))
    if not r.get("success"):
        sys.exit(f"KV write failed: {r}")
    cur = cf("GET", "/values/index")
    try:
        dates = json.loads(cur).get("dates", [])
    except Exception:
        dates = []
    dates = sorted(set(dates) | {date}, reverse=True)
    r = json.loads(cf("PUT", "/values/index", json.dumps({"dates": dates}), "text/plain"))
    if not r.get("success"):
        sys.exit(f"KV index write failed: {r}")
    print(f"published {date} ({len(d['items'])} items); {len(dates)} day(s) on the site")


if __name__ == "__main__":
    main(sys.argv[1]) if len(sys.argv) == 2 else sys.exit(__doc__)
