"""Studio data (LinkedIn, reels vie réelle, podcast, marque, atelier IA) and the web studio export."""
import json
import re
from pathlib import Path

import pytest

from saga import config, studio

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
    assert out["marque"]["persona"]["handle"] == "@jaouadsrecipes"
    assert config.brand()["persona"]["handles"]["instagram"] == "@jaouadsrecipes"
    assert out["marque"]["garde_fous"]["jamais"] and out["banque_titres"]["45"]


def test_site_data_is_in_sync_with_source():
    site = json.loads((ROOT / "docs/bank/site/studio.json").read_text(encoding="utf-8"))
    src = _data()
    assert site["linkedin"]["posts"] == src["linkedin"]["posts"], "run `saga studio` to refresh the site"
    assert site["reels_vie"] == src["reels_vie"]
    assert site["idees_reserve"] == src["idees_reserve"] and site["references_officielles"] == src["references_officielles"]


def test_no_shipped_studio_text_has_the_wrong_instagram_handle():
    for f in ("config/brand.yaml", "docs/studio/studio.json", "docs/bank/site/studio.json", "docs/bank/site/editor.js"):
        text = (ROOT / f).read_text(encoding="utf-8")
        assert "@jaouadsrecipes" in text, f
    for f in ("docs/studio/studio.json", "docs/bank/site/editor.js"):
        assert "@jaouads.recipes" not in (ROOT / f).read_text(encoding="utf-8"), f


def test_site_files_exist():
    for f in ("index.html", "app.css", "app.js", "banque.js", "sources.js", "studio.js", "editor.js", "banque.json", "studio.json"):
        assert (ROOT / "docs/bank/site" / f).stat().st_size > 100, f


# ---------- aide (manuel de Jaouad) ----------

def _copy(d):
    return json.loads(json.dumps(d))


def test_aide_is_valid_and_complete():
    a = _data()["aide"]
    assert studio.validate_aide(a) == []
    assert len(studio.SECTION_IDS) == 16 and len(set(studio.SECTION_IDS)) == 16
    assert set(a["sections"]) == set(studio.SECTION_IDS)
    assert len(a["demarrage"]) == 3 and 4 <= len(a["journee_type"]) <= 6
    for sid in studio.SECTION_IDS:
        s = a["sections"][sid]
        assert len(s["etapes"]) >= 3 and s["sert_a"].strip() and s["pour_qui"] in studio.POUR_QUI, sid
        assert not s["sert_a"].strip().endswith("?") and not s["titre"].strip().endswith("?"), sid


def test_aide_groups_cover_every_section_once():
    a = _data()["aide"]
    flat = [sid for g in a["groupes"] for sid in g["sections"]]
    assert sorted(flat) == sorted(studio.SECTION_IDS) and len(flat) == len(set(flat))
    assert [g["id"] for g in a["groupes"]] == ["quotidien", "creer", "piloter", "reglages"]
    refs = [x["section"] for x in a["demarrage"] + a["journee_type"] if x["section"]]
    assert refs and set(refs) <= set(studio.SECTION_IDS)


def test_aide_minimums_for_glossary_faq_and_ai_rules():
    a = _data()["aide"]
    assert len(a["glossaire"]) >= 12 and len(a["faq"]) >= 10 and 5 <= len(a["regles_ia"]) <= 8
    terms = {g["terme"].lower() for g in a["glossaire"]}
    for needed in ("réserve", "vague", "peur", "preuve réelle", "brouillon ia", "à vérifier", "plan réel", "voix off",
                   "accroche", "légende", "carte whatsapp", "catégorie", "mot-clé"):
        assert needed in terms, needed
    for needed in ("Idée", "À tourner", "Filmé", "Brouillon monté", "Validé par Jaouad", "Publié"):
        assert any(needed.lower() in t for t in terms), needed
    bad = _copy(_data())
    bad["aide"]["glossaire"] = bad["aide"]["glossaire"][:11]
    bad["aide"]["faq"] = bad["aide"]["faq"][:9]
    bad["aide"]["regles_ia"] = bad["aide"]["regles_ia"][:4]
    errs = studio.validate(bad, _ranks())
    assert any("glossaire" in e for e in errs) and any("faq" in e for e in errs) and any("regles_ia" in e for e in errs)


def test_aide_missing_or_broken_structure_fails():
    d = _data()
    bad = _copy(d)
    del bad["aide"]["sections"]["fabrique"]
    assert any("fabrique" in e for e in studio.validate(bad, _ranks()))
    bad = _copy(d)
    bad["aide"]["groupes"][0]["sections"].remove("banque")
    assert any("banque" in e for e in studio.validate(bad, _ranks()))
    bad = _copy(d)
    bad["aide"]["groupes"][1]["sections"].append("banque")
    assert any("plusieurs fois" in e for e in studio.validate(bad, _ranks()))
    bad = _copy(d)
    bad["aide"]["demarrage"].pop()
    assert any("3 étapes" in e for e in studio.validate(bad, _ranks()))
    bad = _copy(d)
    bad["aide"]["demarrage"][0]["section"] = "inconnue"
    assert any("section inconnue" in e for e in studio.validate(bad, _ranks()))
    bad = _copy(d)
    bad["aide"]["sections"]["banque"]["etapes"] = bad["aide"]["sections"]["banque"]["etapes"][:2]
    assert any("étapes" in e for e in studio.validate(bad, _ranks()))
    bad = _copy(d)
    bad["aide"]["sections"]["banque"]["pour_qui"] = "tout le monde"
    assert any("pour_qui" in e for e in studio.validate(bad, _ranks()))
    bad = _copy(d)
    bad["aide"]["sections"]["banque"]["sert_a"] = "À quoi sert la banque ?"
    assert any("question" in e for e in studio.validate(bad, _ranks()))
    bad = _copy(d)
    del bad["aide"]["glossaire"]
    assert any("glossaire" in e for e in studio.validate(bad, _ranks()))


def test_aide_texts_go_through_the_shared_lint():
    d = _data()
    labels = {w for w, _ in studio.texts(d)}
    assert {"aide-bienvenue", "aide-banque", "aide-faq-1", "aide-glossaire-1", "aide-regles-ia"} <= labels
    for mutate, fragment in (
        (lambda a: a["faq"][0].__setitem__("r", a["faq"][0]["r"] + " Ce jus soigne tout."), "soigne"),
        (lambda a: a["sections"]["reels"]["etapes"].__setitem__(0, "Cuis à 165 °F avec du Danone."), "Danone"),
        (lambda a: a["glossaire"][0].__setitem__("definition", "Un régime détox."), "détox"),
        (lambda a: a["regles_ia"].__setitem__(0, "Garantie anti-cancer."), "anti-cancer"),
        (lambda a: a["journee_type"][0].__setitem__("texte", "Pèse 8 oz."), "oz"),
    ):
        bad = _copy(d)
        mutate(bad["aide"])
        assert any(fragment in e for e in studio.validate(bad, _ranks())), fragment


def test_aide_has_no_secret_or_provider_names():
    blob = json.dumps(_data()["aide"], ensure_ascii=False).lower()
    for word in ("openai", "mistral", "anthropic", "api key", "clé api", "mot de passe", "password", "secret"):
        assert word not in blob, word


def test_section_ids_match_the_site_menu():
    html = (ROOT / "docs/bank/site/index.html").read_text(encoding="utf-8")
    ids = set(re.findall(r'<section id="([a-z]+)"', html))
    # la refonte ajoute « fabrique » et « aide » : on compare ces deux-là seulement quand elles sont présentes
    assert set(studio.SECTION_IDS) - {"fabrique", "aide"} <= ids
    assert ids - {"fabrique", "aide"} <= set(studio.SECTION_IDS)
    for new in ("fabrique", "aide"):
        if new in ids:
            assert new in studio.SECTION_IDS


def test_manual_markdown_lists_every_page():
    d = _data()
    md = studio.manuel_markdown(d)
    assert md.startswith("# Manuel du studio Chef Jaouad") and "Généré par `saga studio`" in md
    for sid in studio.SECTION_IDS:
        assert f"### {d['aide']['sections'][sid]['titre']}\n" in md, sid
    for g in d["aide"]["groupes"]:
        assert f"## {g['titre']}\n" in md
    for h in ("## Démarrer en 3 minutes", "## Ta journée type", "## Glossaire", "## Questions fréquentes", "## Les règles de l'assistant"):
        assert h in md, h
    assert "Brouillon IA" in md and "Je valide" in md


def test_export_writes_the_manual_only_for_the_site_folder(tmp_path):
    studio.export(tmp_path, ROOT / studio.SOURCE, ROOT / studio.BANK)
    assert not (tmp_path.parent / "MANUEL_JAOUAD.md").exists()
    site = tmp_path / "docs" / "bank" / "site"
    site.mkdir(parents=True)
    res = studio.export(site, ROOT / studio.SOURCE, ROOT / studio.BANK)
    manual = tmp_path / "docs" / "MANUEL_JAOUAD.md"
    assert manual.exists() and res["aide_pages"] == 16
    assert manual.read_text(encoding="utf-8") == studio.manuel_markdown(_data())


def test_manual_in_repo_is_in_sync_with_source():
    assert (ROOT / "docs/MANUEL_JAOUAD.md").read_text(encoding="utf-8") == studio.manuel_markdown(_data()), "run `saga studio`"
    site = json.loads((ROOT / "docs/bank/site/studio.json").read_text(encoding="utf-8"))
    assert site["aide"] == _data()["aide"]
