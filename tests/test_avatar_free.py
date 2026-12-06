"""Avatar-free format (series `reflexe`, avatar: none): voice-over + b-roll + on-screen keywords, no talking head, no lip-sync."""
import copy

import pytest

from saga import config, llm, media, pipeline, render, script as scr


def S(role, text, on="", b=""):
    return {"role": role, "visual": "broll", "text": text, "on_screen": on, "broll_prompt": b}


# Fictional product, test fixture only.
FREE = {
    "title": "Test réflexe", "series": "reflexe", "language": "fr",
    "hook_title": {"fr": "SIROP DE SYNTHÈSE ?", "ary": "سيرو؟"},
    "scenes": [
        S("hook", "Regarde comment on fabrique ce sirop.", "", "Static close-up of amber syrup pouring on a steel conveyor belt in a bright factory, cold light"),
        S("step", "L'usine ajoute de l'eau et du sucre.", "EAU + SUCRE", "Top-down view of a stainless steel vat being filled with clear water, slow push-in, cold light"),
        S("result", "Résultat : un goût plat et sucré.", "GOÛT PLAT", "Close-up of a spoon lifting pale thick syrup above a white bowl, soft daylight"),
        S("step", "Réflexe : retourne le flacon.", "RETOURNE LE FLACON", "Two hands turning an unlabeled glass bottle to show its back, static camera, warm kitchen light"),
        S("step", "Exige trois mentions claires.", "3 MENTIONS", "Macro close-up of a blurred paper label with three blank lines, static camera, soft light"),
        S("cta", "Ne te fais plus avoir, abonne-toi pour d'autres réflexes.", "ABONNE-TOI", "Static shot of an amber bottle on a slate board in warm light, shallow depth of field"),
    ],
    "claims": [{"claim": "fixture", "kind": "fact", "confidence": "high"}],
    "needs_expert_review": False, "search_keywords": ["sirop"],
}


def test_every_shipped_series_is_avatar_free():
    import pathlib
    import yaml
    shipped = yaml.safe_load((pathlib.Path(__file__).resolve().parent.parent / "config" / "series.yaml").read_text(encoding="utf-8"))["series"]
    assert shipped and all(str(v.get("avatar")).lower() == "none" for v in shipped.values())
    assert all(v["length_s"][1] <= 28 for v in shipped.values())


def test_avatar_free_series_is_declared():
    assert scr.avatar_free("reflexe") and not scr.avatar_free("vrai_faux")


def test_lint_accepts_an_all_broll_script_for_an_avatar_free_series():
    err, _ = scr.lint(copy.deepcopy(FREE))
    assert err == []


def test_lint_rejects_avatar_scenes_missing_hook_title_and_wordy_scripts():
    s = copy.deepcopy(FREE)
    s["scenes"][0]["visual"] = "avatar"
    assert any("avatar-free" in e for e in scr.lint(s)[0])
    s = copy.deepcopy(FREE)
    s["hook_title"] = {"fr": "", "ary": ""}
    assert any("hook_title" in e for e in scr.lint(s)[0])
    s = copy.deepcopy(FREE)
    s["scenes"][2]["text"] = " ".join(["mot"] * 60)
    assert any("spoken words" in e for e in scr.lint(s)[0])


def test_talking_head_series_still_require_an_avatar_hook():
    s = copy.deepcopy(FREE)
    s["series"] = "vrai_faux"
    assert any("avatar" in e for e in scr.lint(s)[0])


def test_prompt_fills_avatar_free_rules():
    r = scr._format_rules("reflexe", 8)
    assert "AVATAR-FREE" in r["avatar_rule"] and "avatar" in r["cta_rule"].lower()
    assert "AVATAR-FREE" not in scr._format_rules("vrai_faux", 8)["avatar_rule"]


def test_avatar_free_video_renders_end_to_end_with_no_avatar_job():
    llm.set_client(None)
    old = config.settings()["llm"]["provider"]
    config.settings()["llm"]["provider"] = "session"
    try:
        data = copy.deepcopy(FREE)
        data["factcheck"] = {"verdict": "pass", "claims": [], "sources": ["https://example.org"], "issues": []}
        proj = scr.import_script(data)
        scr.approve(proj)
        assert pipeline.make(proj) in ("done", "waiting-text")
        import json
        jobs = proj.path("jobs.json")
        if jobs.exists():
            assert all(j["kind"] != "avatar" for j in json.loads(jobs.read_text(encoding="utf-8")).get("pending", []))
        ass = proj.path("captions.ass").read_text(encoding="utf-8")
        assert "SIROP DE SYNTHÈSE ?" in ass and "RETOURNE LE FLACON" in ass
        info = media.probe(proj.path("final_clean.mp4"))
        assert any(s["codec_type"] == "audio" for s in info["streams"])
    finally:
        config.settings()["llm"]["provider"] = old


def _bank():
    import json
    import pathlib
    return json.loads((pathlib.Path(__file__).resolve().parent.parent / "docs" / "bank" / "banque.json").read_text(encoding="utf-8"))


def test_the_50_bank_scripts_match_the_avatar_free_format():
    bank = _bank()
    assert len(bank) == 50
    # the test config keeps legacy talking-head series; the shipped one is avatar-free everywhere, so lint against that
    series = config.series()["series"]
    saved = {k: v.get("avatar") for k, v in series.items()}
    for v in series.values():
        v["avatar"] = "none"
    try:
        _check_bank(bank)
    finally:
        for k, a in saved.items():
            if a is None:
                series[k].pop("avatar", None)
            else:
                series[k]["avatar"] = a


def _check_bank(bank):
    for e in bank:
        s = e["script"]
        err, _ = scr.lint(copy.deepcopy(s))
        assert err == [], (e["rank"], err)
        assert e["idea"]["series"] == s["series"] != "reflexes_courses"
        assert all(sc["visual"] == "broll" for sc in s["scenes"])
        assert sum(len(scr.words(sc["text"])) for sc in s["scenes"]) <= 48
        assert len(s["fr_reference"]) == len(s["scenes"])
        assert (s["hook_title"].get("fr") or "").strip() and (s["hook_title"].get("ary") or "").strip()
        # market study (6 Dec 2026): statement hooks, WhatsApp-share ending, fear + real shot + pinned comment per idea
        assert "?" not in s["hook_title"]["fr"] and "؟" not in s["hook_title"]["ary"], e["rank"]
        assert "?" not in s["fr_reference"][0] and "؟" not in s["scenes"][0]["text"], e["rank"]
        assert "?" not in s["fr_reference"][-1] and "؟" not in s["scenes"][-1]["text"], e["rank"]
        i = e["idea"]
        assert i["peur"] and i["preuve_reelle"].startswith("Filme") and i["commentaire_epingle"] and i["vague"] in (1, 2, 3, 4), e["rank"]
        assert any(k in s["fr_reference"][-1] for k in ("Envoie", "envoie", "Partage")), e["rank"]


def test_load_bank_in_french_uses_the_french_reference_lines():
    from saga import bank, store
    n = bank.load_bank(__import__("pathlib").Path(__file__).resolve().parent.parent / "docs" / "bank" / "banque.json", lang="fr", ranks=[1, 3])
    assert n == 2
    projs = [store.Project(p) for p in sorted(config.OUTPUT_DIR.iterdir()) if (p / "script.json").exists()]
    assert len(projs) == 2 and all(p.script["language"] == "fr" for p in projs)
    ref = {e["rank"]: e["script"]["fr_reference"] for e in _bank()}
    assert [sc["text"] for sc in projs[0].script["scenes"]] in ref.values()
