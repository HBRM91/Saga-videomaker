#!/usr/bin/env python3
"""Déploie le studio (worker/) sur Cloudflare : base D1, Worker en modules, secrets, sous-domaine workers.dev.

Variables d'environnement (jamais écrites dans le dépôt) :
  CF_ACCOUNT_ID                                   compte Cloudflare
  SESSION_SECRET, OPERATOR_CODE, JAOUAD_CODE      obligatoires
  OPENAI_API_KEY, MISTRAL_API_KEY, ANTHROPIC_API_KEY, OPENAI_MODEL, MISTRAL_MODEL, CLAUDE_MODEL   optionnels
Authentification : CLOUDFLARE_API_TOKEN, ou un proxy qui l'injecte.
Ne touche qu'au Worker et à la base nommés `chef-jaouad-studio` (WORKER_NAME / D1_NAME pour changer).
"""
import json, os, pathlib, subprocess, sys, tempfile, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAME = os.environ.get("WORKER_NAME", "chef-jaouad-studio")
D1_NAME = os.environ.get("D1_NAME", NAME)
ACC = os.environ["CF_ACCOUNT_ID"]
API = f"https://api.cloudflare.com/client/v4/accounts/{ACC}"
REQUIRED = ["SESSION_SECRET", "OPERATOR_CODE", "JAOUAD_CODE"]
OPTIONAL = ["OPENAI_API_KEY", "MISTRAL_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_MODEL", "TERRA_MODEL", "MISTRAL_MODEL", "CLAUDE_MODEL"]
for k in REQUIRED:
    if not os.environ.get(k):
        sys.exit(f"variable manquante : {k}")


def call(method, path, body=None):
    h = {"content-type": "application/json"}
    if os.environ.get("CLOUDFLARE_API_TOKEN"):
        h["authorization"] = "Bearer " + os.environ["CLOUDFLARE_API_TOKEN"]
    req = urllib.request.Request(API + path, method=method, headers=h, data=json.dumps(body).encode() if body is not None else None)
    try:
        r = json.load(urllib.request.urlopen(req, timeout=60))
    except urllib.error.HTTPError as e:
        r = json.loads(e.read() or b"{}")
    if not r.get("success"):
        sys.exit(f"{method} {path} refusé : {json.dumps(r.get('errors'))[:400]}")
    return r["result"]


def main():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build_files_module.py")], check=True)
    dbs = call("GET", f"/d1/database?name={D1_NAME}&per_page=100")
    db = next((d for d in dbs if d["name"] == D1_NAME), None) or call("POST", "/d1/database", {"name": D1_NAME})
    call("POST", f"/d1/database/{db['uuid']}/query", {"sql": (ROOT / "worker" / "schema.sql").read_text(encoding="utf-8")})
    print("D1 prête :", D1_NAME, db["uuid"])

    bindings = [{"type": "d1", "name": "DB", "id": db["uuid"]}]
    for k in REQUIRED + OPTIONAL:
        if os.environ.get(k):
            bindings.append({"type": "secret_text" if k.endswith(("SECRET", "CODE", "KEY")) else "plain_text", "name": k, "text": os.environ[k]})
    meta = {"main_module": "entry.js", "compatibility_date": "2026-11-01", "bindings": bindings, "keep_bindings": []}
    with tempfile.TemporaryDirectory() as td:
        mp = pathlib.Path(td) / "meta.json"; mp.write_text(json.dumps(meta))
        cmd = ["curl", "-sS", "-X", "PUT", f"{API}/workers/scripts/{NAME}", "-F", f"metadata=<{mp};type=application/json"]
        if os.environ.get("CLOUDFLARE_API_TOKEN"):
            cmd += ["-H", "Authorization: Bearer " + os.environ["CLOUDFLARE_API_TOKEN"]]
        for p in sorted((ROOT / "worker" / "src").glob("*.js")):
            cmd += ["-F", f"{p.name}=@{p};type=application/javascript+module;filename={p.name}"]
        out = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    if not out.get("success"):
        sys.exit("envoi du Worker refusé : " + json.dumps(out.get("errors"))[:600])
    call("POST", f"/workers/scripts/{NAME}/subdomain", {"enabled": True, "previews_enabled": False})
    sub = call("GET", "/workers/subdomain")["subdomain"]
    print(f"Worker déployé : https://{NAME}.{sub}.workers.dev")


main()
