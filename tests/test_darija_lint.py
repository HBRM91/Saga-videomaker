"""Script lint: no Modern Standard Arabic in Darija scripts, and no on-screen character the caption fonts cannot draw."""
import copy
import json
from pathlib import Path

import pytest

from fakes import SCRIPT
from saga import script as scr

ROOT = Path(__file__).resolve().parent.parent
MSA = ["هذه", "ليس", "ليست", "سوف", "لأن", "الذي", "التي", "الذين", "حيث أن", "يجب أن", "لن", "أنه", "لماذا", "ماذا", "هل"]


def _script(**change) -> dict:
    return {**copy.deepcopy(SCRIPT), **change}


def _fusha(found: list[str]) -> list[str]:
    return [m for m in found if "fusha" in m]


def _glyphs(found: list[str]) -> list[str]:
    return [m for m in found if "caption font" in m]


@pytest.mark.parametrize("word", MSA)
def test_msa_in_a_spoken_line_is_an_error(word):
    s = _script()
    s["scenes"][2]["text"] = f"شوف {word}، مزيان."
    err, warn = scr.lint(s)
    assert any(word in e for e in _fusha(err)), err
    assert not _fusha(warn)


@pytest.mark.parametrize("text", ["لماذا؟", "حيت هَذِهِ", "يجب   أن تشوف", "[serious] هل،"])
def test_msa_is_found_next_to_punctuation_and_vowel_marks(text):
    s = _script()
    s["scenes"][2]["text"] = text
    assert _fusha(scr.lint(s)[0]), text


def test_msa_in_the_darija_hook_title_is_an_error():
    s = _script(hook_title={"fr": "SAFRAN FAUX ?", "ary": "لماذا الزعفران؟"})
    assert any("لماذا" in e for e in _fusha(scr.lint(s)[0]))


@pytest.mark.parametrize("text", ["الأنزيمات والأنواع بزاف", "هلا بيك", "اللبن مزيان", "هادشي بحال الزيت اللي شريتي", "أنهم مزيانين"])
def test_msa_markers_match_whole_words_only(text):
    s = _script()
    s["scenes"][2]["text"] = text
    assert not _fusha(sum(scr.lint(s), [])), text


def test_msa_rule_is_for_darija_only():
    s = _script(language="ar")
    s["scenes"][2]["text"] = "لأن هذه"
    assert not _fusha(sum(scr.lint(s), []))


def test_no_darija_line_of_the_bank_is_flagged():
    bank = json.loads((ROOT / "docs/bank/banque.json").read_text(encoding="utf-8"))
    seen = 0
    for entry in bank:
        s = entry["script"]
        if s.get("language") != "ary":
            continue
        seen += 1
        assert not _fusha(scr.lint(copy.deepcopy(s))[0]), entry["rank"]
    assert seen >= 100


def test_a_character_no_caption_font_has_is_a_warning():
    s = _script(hook_title={"fr": "SAFRAN ≠ PUR", "ary": "زعفران مزور؟"})
    err, warn = scr.lint(s)
    assert err == [] and any("≠" in w and "hook_title.fr" in w for w in _glyphs(warn)), warn
    s = _script()
    s["scenes"][1]["on_screen"] = "الما → بارد"
    warn = scr.lint(s)[1]
    assert any("→" in w and "scene 2 on_screen" in w for w in _glyphs(warn)), warn


def test_drawable_characters_in_either_font_are_not_flagged():
    s = _script(hook_title={"fr": "« ÉTIQUETTE : 0,8 % À 74 °C ! »", "ary": "زعفران مزوّر، DLC = DDM؟ \u200f١"})
    s["scenes"][1]["on_screen"] = "N° ONSSA + LOT / 25 DH…"
    assert not _glyphs(scr.lint(s)[1])


def test_the_new_linter_messages_are_shown_in_french_to_jaouad():
    from saga import bank
    assert bank.lint_fr("fusha words in a Darija script (هل, لأن): say it in Darija") \
        == "mots d'arabe littéraire dans un texte en darija (هل, لأن) : à dire en darija"
    assert bank.lint_fr("hook_title.fr: no caption font can draw '≠' (empty box on screen)") \
        == "titre (fr) : le signe « ≠ » manque dans les polices des sous-titres (risque de case vide à l'écran)"
    assert bank.lint_fr("scene 3 on_screen: no caption font can draw '✓' (empty box on screen)") \
        == "mot à l'écran de la scène 3 : le signe « ✓ » manque dans les polices des sous-titres (risque de case vide à l'écran)"
