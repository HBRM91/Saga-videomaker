"""Studio data (LinkedIn, reels vie réelle, podcast, marque, atelier IA) and the web studio export."""
import json
from pathlib import Path

import pytest

from saga import studio

ROOT = Path(__file__).resolve().parent.parent


def _data():
    return studio.load(ROOT / studio.SOURCE)


def _ranks():
    return {e["rank"] for e in json.loads((ROOT / studio.BANK).read_text(encoding="utf-8"))}


def test_source_is_valid():
    assert studio.validate(_data(), _ranks()) == []


def test_volumes():
    d = _data()
    assert len(d["linkedin"]["posts"]) >= 12 and len(d["reels_vie"]) >= 20 and len(d["podcast"]["episodes"]) >= 12
    assert {p["format"] for p in d["linkedin"]["posts"]} >= {"Carrousel 6 pages", "Texte + photo"}
    assert {r["vague"] for r in d["reels_vie"]} == {1, 2, 3, 4}


def test_reserve_and_references():
    d = _data()
    assert len(d["idees_reserve"]) >= 430 and len(d["references_officielles"]) >= 6
    assert all(r["preuve"].startswith("Filme") and r["a_verifier"] for r in d["idees_reserve"])
    assert all(x["url"].startswith("https://") for x in d["references_officielles"])
    bad = json.loads(json.dumps(d))
    bad["idees_reserve"][0]["titre"] = "Pourquoi ce piège ?"
    assert studio.validate(bad, _ranks())


def test_reserve_is_classified_by_keyword_categories():
    d = _data()
    cats = d["categories_reserve"]
    assert len(cats) == 14 and len(set(cats)) == 14
    assert all(r["categorie"] in cats and 2 <= len(r["mots_cles"]) <= 6 for r in d["idees_reserve"])
    assert {r["categorie"] for r in d["idees_reserve"]} == set(cats)
    assert len({r["titre"] for r in d["idees_reserve"]}) == len(d["idees_reserve"])
    assert set(d["classement_banque"]) == {str(k) for k in _ranks()}
    bad = json.loads(json.dumps(d))
    bad["idees_reserve"][5]["categorie"] = "Inconnue"
    assert studio.validate(bad, _ranks())


def test_reserve_hooks_are_statements_not_questions():
    d = _data()
    hooked = [r for r in d["idees_reserve"] if "accroche" in r]
    assert len(hooked) >= 200
    assert all(r["accroche"].strip() and not r["accroche"].strip().endswith("?") for r in hooked)
    bad = json.loads(json.dumps(d))
    bad["idees_reserve"][-1]["accroche"] = "Et si on changeait de pot ?"
    assert any("accroche" in e for e in studio.validate(bad, _ranks()))


def test_lint_catches_forbidden_content():
    rules = _data()["ia"]["regles_controle"]
    bad = studio.check_text("Ce jus détox guérit tout, cuit à 165 °F, marque Danone", rules)
    assert any("détox" in p for p in bad) and any("°F" in p or "°f" in p.lower() for p in bad) and any("Danone" in p for p in bad)
    assert studio.check_text("Extra vierge : 0,8 % d'acidité maximum. Cuit à 74 °C.", rules) == []


def test_bank_scripts_pass_the_same_lint():
    rules = _data()["ia"]["regles_controle"]
    for e in json.loads((ROOT / studio.BANK).read_text(encoding="utf-8")):
        txt = " ".join(e["script"].get("fr_reference") or [])
        bad = [p for p in studio.check_text(txt, rules) if not p.startswith("promesse")]  # vrai/faux scripts may quote a myth
        assert bad == [], (e["rank"], bad)


def test_unknown_bank_rank_is_reported():
    d = _data()
    d["linkedin"]["posts"][1]["banque"] = 999
    assert any("999" in e for e in studio.validate(d, _ranks()))


def test_export_merges_brand_and_titles(tmp_path):
    res = studio.export(tmp_path, ROOT / studio.SOURCE, ROOT / studio.BANK)
    out = json.loads((tmp_path / "studio.json").read_text(encoding="utf-8"))
    assert res["posts"] == len(out["linkedin"]["posts"])
    assert out["marque"]["persona"]["handle"] == "@jaouads.recipes"
    assert out["marque"]["garde_fous"]["jamais"] and out["banque_titres"]["45"]


def test_site_data_is_in_sync_with_source():
    site = json.loads((ROOT / "docs/bank/site/studio.json").read_text(encoding="utf-8"))
    src = _data()
    assert site["linkedin"]["posts"] == src["linkedin"]["posts"], "run `saga studio` to refresh the site"
    assert site["reels_vie"] == src["reels_vie"]
    assert site["idees_reserve"] == src["idees_reserve"] and site["references_officielles"] == src["references_officielles"]


def test_site_files_exist():
    for f in ("index.html", "app.css", "app.js", "banque.js", "sources.js", "studio.js", "editor.js", "banque.json", "studio.json"):
        assert (ROOT / "docs/bank/site" / f).stat().st_size > 100, f
