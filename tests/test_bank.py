import json

import pytest

from fakes import FakeLLM
from saga import bank, config, ideas, llm, store


@pytest.fixture
def fake_llm():
    llm.set_client(FakeLLM())
    yield
    llm.set_client(None)


def idea(n, series="test_du_chef"):
    return {"id": f"i-{n:06d}", "series": series, "working_title": f"Idée numéro {n}", "product": "x", "angle": "promesse", "why_it_works": "prix",
            "hooks": [{"fr": "accroche", "ary": "عنوان"}], "claim_risk": "medium", "verify": "vérifier le chiffre", "publish_window": "avant Ramadan",
            "score": 20 - n, "virality": 8, "feasibility": 8, "season_fit": 2, "status": "new"}


def test_quotas_add_up_and_follow_series_weights():
    q = bank.quotas(50, 8)
    assert sum(q.values()) == 42 and q["test_du_chef"] > q["terroir"]


def test_bank_builds_scripts_in_parallel_and_exports_a_french_document(fake_llm, tmp_path):
    picked = [idea(i) for i in range(1, 5)] + [idea(9, "vrai_faux")]
    ideas.save_all(picked)
    items = bank.build_scripts(picked, workers=3, log=lambda *_: None)
    assert all(it["project"] for it in items)
    res = bank.export(items, tmp_path / "bank")
    assert res["scripted"] == 5
    md = (tmp_path / "bank" / "banque.md").read_text(encoding="utf-8")
    for needle in ("Calendrier de publication", "repère FR : repère 1", "Vérification", "Pourquoi ça marche au Maroc", "°C"):
        assert needle in md
    assert md.count("### #") == 5 and "Comment lire ce document" in md
    rows = (tmp_path / "bank" / "banque.csv").read_text(encoding="utf-8-sig").splitlines()
    assert len(rows) == 6
    # bundle -> projects again (output/ is ephemeral)
    import shutil
    shutil.rmtree(config.OUTPUT_DIR)
    assert bank.load_bank(tmp_path / "bank" / "banque.json") == 5
    assert all(p.script["approval"] == "pending" for p in store.Project.all())


def test_a_failing_script_does_not_stop_the_batch(fake_llm, monkeypatch):
    from saga import script as scr
    real = scr.write
    monkeypatch.setattr(scr, "write", lambda i, lang=None: (_ for _ in ()).throw(RuntimeError("boom")) if i["id"].endswith("2") else real(i, lang))
    monkeypatch.setattr(bank.time, "sleep", lambda *_: None)
    ps = [idea(1), idea(2)]
    ideas.save_all(ps)
    items = bank.build_scripts(ps, workers=2, log=lambda *_: None)
    assert [bool(i["project"]) for i in items] == [True, False] and "boom" in items[1]["error"]


def test_curation_picks_exactly_n_and_tops_up_when_the_model_returns_too_few(monkeypatch):
    cands = [dict(idea(i), product=f"p{i % 4}") for i in range(1, 9)]

    class Editor(FakeLLM):
        def chat(self, model, system, user, **kw):
            if "editor-in-chief" in system:
                return json.dumps({"selected": ["i-000001", "i-nope", "i-000002"], "dropped": [{"id": "i-000003", "why": "doublon"}]}), []
            return super().chat(model, system, user, **kw)
    llm.set_client(Editor())
    try:
        out = bank.curate(cands, 5, log=lambda *_: None)
    finally:
        llm.set_client(None)
    assert len(out) == 5 and {"i-000001", "i-000002"} <= {i["id"] for i in out}
    from collections import Counter
    assert max(Counter(i["product"] for i in out).values()) <= 2        # top-up never exceeds 2 ideas per product


def test_revise_applies_the_fact_checkers_exact_lines_and_keeps_delivery_tags():
    import copy
    from fakes import SCRIPT
    from saga import script as scr
    s = copy.deepcopy(SCRIPT)
    s["scenes"][1]["text"] = "[serious] ancienne phrase"
    new = scr.revise(s, [{"scene": 2, "problem": "faux", "replacement_text": "phrase corrigée"}, {"scene": 99, "replacement_text": "x"}, {"scene": "a"}])
    assert new["scenes"][1]["text"] == "[serious] phrase corrigée" and s["scenes"][1]["text"].endswith("ancienne phrase")
    assert new["revisions"] == [{"scene": 2, "problem": "faux"}]
