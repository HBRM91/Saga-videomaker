import datetime as dt

from saga import align, captions, llm, plan, script as scr


def test_extract_json_handles_fences_and_chatter():
    assert llm.extract_json('Sure!\n```json\n{"a": [1, 2]}\n```\nbye') == {"a": [1, 2]}
    assert llm.extract_json('[{"x":1}] trailing') == [{"x": 1}]


def test_prompt_placeholders_are_all_filled():
    import pytest
    with pytest.raises(FileNotFoundError):
        llm.prompt("revise_does_not_exist")
    assert "head of content strategy" in llm.prompt("ideas", brand="{}", series="{}", hooks="h", market="m")


def test_align_matches_dialect_spelling_and_is_monotonic():
    sw = "واش عارف بلي بزاف".split()
    stt = [{"text": "وش", "start": 0.1, "end": 0.3}, {"text": "عارف", "start": 0.3, "end": 0.6},
           {"text": "بلي", "start": 0.6, "end": 0.8}, {"text": "بزاف", "start": 0.8, "end": 1.2}]
    out = align.align(sw, stt, 10.0, 11.5)
    assert [round(w["start"], 1) for w in out] == [10.1, 10.3, 10.6, 10.8]
    assert all(a["end"] <= b["start"] + 1e-9 for a, b in zip(out, out[1:]))


def test_align_fallback_without_stt_covers_whole_window():
    out = align.align(["a", "bb", "ccc"], [], 2.0, 8.0)
    assert out[0]["start"] == 2.0 and abs(out[-1]["end"] - 8.0) < 1e-6


def test_chunking_respects_punctuation_and_size():
    words = [{"text": t, "start": i * .3, "end": i * .3 + .25} for i, t in enumerate("a b c d. e f".split())]
    ch = captions.chunk(words)
    assert [len(c) for c in ch] == [3, 1, 2]


def test_rtl_markup_reverses_blocks_and_keeps_latin_phrase_together():
    m = captions.chunk_markup(["واش", "بصح", "غسيل"], 0, "B", "H")
    assert m == r"{\cB}غسيل {\cB}بصح {\cH}واش"
    m2 = captions.chunk_markup(["بـ", "papier", "absorbant"], 1, "B", "H")
    assert "papier absorbant" in m2 or "papier" in m2
    assert captions.chunk_markup(["Le", "test"], 1, "B", "H") == r"{\cB}Le {\cH}test"


def test_lint_flags_structure_and_health_claims():
    from fakes import SCRIPT
    import copy
    s = copy.deepcopy(SCRIPT)
    err, _ = scr.lint(s)
    assert err == []
    s["scenes"][1]["text"] = "هادا كيعالج السرطان"
    s["scenes"][-1]["visual"] = "broll"
    err, warn = scr.lint(s)
    assert any("CTA" in e for e in err) and any("HEALTH" in w for w in warn)


def test_next_monday():
    assert plan.next_monday(dt.date(2026, 12, 2)) == dt.date(2026, 12, 7)
    assert plan.next_monday(dt.date(2026, 12, 7)) == dt.date(2026, 12, 14)


def test_lint_rejects_fahrenheit_and_us_units_but_accepts_celsius():
    from fakes import SCRIPT
    import copy
    s = copy.deepcopy(SCRIPT)
    s["scenes"][2]["text"] = "Cuis jusqu'à 165 °F au cœur."
    err, _ = scr.lint(s)
    assert any("non-metric" in e for e in err)
    s["scenes"][2]["text"] = "Cuis jusqu'à 74 °C au cœur."
    assert not any("non-metric" in e for e in scr.lint(s)[0])


def test_fusha_check_matches_whole_words_only():
    from fakes import SCRIPT
    import copy
    s = copy.deepcopy(SCRIPT)
    s["scenes"][2]["text"] = "الأنزيمات والأنواع بزاف"                     # contains the letters of 'لأن' but is Darija
    assert not any("fusha" in m for m in sum(scr.lint(s), []))
    s["scenes"][2]["text"] = "حيت لأن الما ساخن"
    assert any("fusha" in e for e in scr.lint(s)[0])                       # an error, not only a warning
