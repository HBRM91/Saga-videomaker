"""Captions: number + unit stay together, Latin runs in Arabic lines, Arabic size, hook title drawn at frame 0."""
import inspect
import re
from pathlib import Path

from saga import captions, config

AR_F, LAT_F = r"\fnAR", r"\fnLAT"
TL = {"total": 5.0, "scenes": [{"n": 1, "start": 0.0, "end": 5.0}]}


def W(text):
    return [{"text": t, "start": i * .3, "end": i * .3 + .25} for i, t in enumerate(text.split())]


def S(language="ary", visual="broll", **hook):
    return {"series": "reflexe", "language": language, "hook_title": hook, "scenes": [{"visual": visual, "text": ""}]}


def events(ass: Path) -> list[str]:
    return [x for x in ass.read_text(encoding="utf-8").splitlines() if x.startswith("Dialogue:")]


def test_number_and_unit_are_one_token():
    for a, b in [("2", "%"), ("0,8", "%."), ("135", "°C،"), ("200", "g"), ("1,5", "kg"), ("250", "ml"),
                 ("5", "L"), ("20", "DH"), ("20", "درهم"), ("و2", "%")]:
        out = captions.join_units(W(f"{a} {b}"))
        assert [w["text"] for w in out] == [f"{a} {b}"], (a, b)
        assert (out[0]["start"], out[0]["end"]) == (0.0, 0.55)
    for text in ["3 أنواع", "10 ثواني", "واش g", "2 Lait", "5. %"]:
        assert len(captions.join_units(W(text))) == 2, text


def test_chunking_never_separates_number_and_unit():
    ch = captions.chunk(W("واش فيه 0,8 % ديال الملح"))   # without joining: '0,8' ends chunk 1 and '%' starts chunk 2
    assert any("0,8 %" in [w["text"] for w in c] for c in ch)


def test_latin_runs_of_an_arabic_line_use_the_latin_font():
    def m(tokens):   # \4a only keeps libass from merging neighbouring blocks (pixel check in test_captions_render)
        return re.sub(r"\\4a&H9[67]&", "", captions.chunk_markup(tokens, 0, "B", "H", fonts=(AR_F, LAT_F)))
    assert m(["واش", "2%"]) == r"{\cB\fnLAT}2% {\cH\fnAR}واش"
    assert m(["135 °C", "فالفران"]) == r"{\cB\fnAR}فالفران {\cH\fnLAT}135 °C"   # the C of °C must not turn the line LTR
    assert m(["4°C،", "هنا"]) == r"{\cB\fnAR}هنا {\cH\fnAR}،{\cH\fnLAT}4°C"      # Arabic comma: Arabic font, on the left
    assert m(["20 درهم", "غير"]) == r"{\cB\fnAR}غير {\cH\fnAR}درهم {\cH\fnLAT}20"  # reads 20 then درهم, right to left
    assert m(["4°C،"]) == r"{\cH\fnAR}،{\cH\fnLAT}4°C"                              # a number alone is still right-to-left
    assert m(["Extra", "20 درهم"]) == r"{\cB\fnAR}درهم {\cB\fnLAT}20 {\cH\fnLAT}Extra"   # Darija line: Extra is read first, on the right
    assert m(["وcassia.", "هنا"]) == r"{\cB\fnAR}هنا {\cH\fnAR}.{\cH\fnLAT}cassia{\cH\fnAR}و"


def test_arabic_captions_are_bigger_and_latin_is_matched(tmp_path):
    cap = config.settings()["captions"]
    assert cap["size_ary"] >= 140                       # digits ~2.5 % of 1920 (pixel check in test_captions_render)
    ass = captions.build_ass(S(), TL, [W("واش فيه 2 % ديال Extra Vierge.")], tmp_path / "a.ass")
    text = ass.read_text(encoding="utf-8")
    assert f"Style: CapAr,{cap['font_ary']},{cap['size_ary']}," in text
    lat = rf"\fn{cap['font_latin']}\fs{round(cap['size_ary'] * cap['latin_in_ary'])}"
    caps = [e for e in events(ass) if e.startswith("Dialogue: 1,")]
    assert all(",CapAr," in e for e in caps) and lat + "}2 %" in text and all(lat + "}" + x in text for x in ("Extra", "Vierge"))

    fr = captions.build_ass(S("fr"), TL, [W("Mets 2 % de sel")], tmp_path / "f.ass").read_text(encoding="utf-8")
    assert ",CapLat," in fr and r"\fn" not in fr         # French captions are unchanged


def test_hook_is_complete_at_time_zero(tmp_path):
    assert list(inspect.signature(captions.hook_ass).parameters) == ["script", "out"]
    s = S(fr="SIROP DE SYNTHÈSE ?", ary="سيرو؟")
    out = captions.hook_ass(s, tmp_path / "hook.ass")
    assert out == tmp_path / "hook.ass"
    ev = events(out)
    assert len(ev) == 2 and all(e.startswith("Dialogue: 2,0:00:00.00,") and ",Hook" in e for e in ev)
    assert all(r"\fad(0,160)" in e and r"\fsc" not in e and r"\t(" not in e for e in ev)
    full = captions.build_ass(s, TL, [[]], tmp_path / "full.ass")
    assert events(full) == ev                            # same events as in the video
    assert "PlayResX: 1080\nPlayResY: 1920" in out.read_text(encoding="utf-8")


def test_hook_takes_two_lines_as_soon_as_one_line_is_not_full_size(tmp_path):
    base = int(config.settings()["captions"]["size"] * 1.05)
    ev = events(captions.hook_ass(S(fr="SIROP DE SYNTHÈSE MAISON"), tmp_path / "h.ass"))[0]
    assert r"\N" in ev and int(re.search(r"\\fs(\d+)", ev)[1]) == base
    assert r"\N" not in events(captions.hook_ass(S(fr="MIEL PUR"), tmp_path / "s.ass"))[0]


def test_signs_missing_from_the_arabic_font_go_to_the_latin_font(tmp_path):
    ev = events(captions.hook_ass(S(ary="« عسل جامد = مغشوش »"), tmp_path / "q.ass"))[0]
    assert re.search(r"\\fnNoto Sans\\fs\d+}=", ev)   # '=' used to come out of a fallback font, oversized
