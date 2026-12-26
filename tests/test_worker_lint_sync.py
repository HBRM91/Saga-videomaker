"""Le lint du Worker (worker/src/lint.js) doit rester synchrone avec saga/studio.py::check_text."""
import json, pathlib, shutil, subprocess
import pytest
from saga import studio

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "docs" / "bank" / "site"

CORPUS = [
    "Ce miel guérit tout et élimine les toxines",
    "Cuire à 350 °F pendant 20 oz",
    "Meilleur que Danone, plus naturel que Lesieur",
    "Lis l’étiquette, vérifie l’origine, partage à ta famille",
    "Une cure détox miracle pour perdre du poids",
    "Il y a une once de safran dans le sachet",
    "Le Centrale Danone n’est pas Maggi ni Knorr",
]


def _bank_texts():
    data = json.loads((SITE / "banque.json").read_text(encoding="utf-8"))
    entries = data["entries"] if isinstance(data, dict) and "entries" in data else data
    return [" ".join(s.get("text", "") for s in e["script"]["scenes"]) for e in entries]


def _py(text, rules):
    out = set()
    for p in studio.check_text(text, rules):
        kind, term = p.split(" : ", 1)
        out.add((kind.split()[0], term.strip("« »")))
    return out


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_worker_lint_matches_python_check_text():
    rules = json.loads((SITE / "studio.json").read_text(encoding="utf-8"))["ia"]["regles_controle"]
    texts = CORPUS + _bank_texts()
    assert len(texts) >= 50
    script = (
        "import {lintText} from './src/lint.js';"
        "const rules=JSON.parse(process.argv[1]);const texts=JSON.parse(process.argv[2]);"
        "console.log(JSON.stringify(texts.map(t=>lintText(t,rules).problems.filter(p=>p.level==='bad').map(p=>[p.code,p.term]))));"
    )
    r = subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(rules), json.dumps(texts)],
                       capture_output=True, text=True, cwd=ROOT / "worker")
    assert r.returncode == 0, r.stderr[-1500:]
    js = json.loads(r.stdout)
    names = {"sante": "promesse", "unite": "unité", "marque": "marque"}
    for text, got in zip(texts, js):
        assert {(names[c], t.lower()) for c, t in got} == {(k, t.lower()) for k, t in _py(text, rules)}, text
    # tous les scripts de la banque passent sans problème bloquant
    bank_js = js[len(CORPUS):]
    assert all(not g for g in bank_js)
