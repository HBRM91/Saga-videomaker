"""Pixel-level proof that Arabic captions read right-to-left with the highlighted word in the right place."""
import re
import subprocess

import numpy as np
import pytest
from PIL import Image

from saga import captions, config

HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 400
WrapStyle: 2
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: A,Noto Sans Arabic,80,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,4,2,5,60,60,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


@pytest.mark.parametrize("hi,expected", [(0, "right"), (1, "middle"), (2, "left")])
def test_highlight_position_follows_arabic_reading_order(tmp_path, hi, expected):
    base, hl = captions.ass_color("#FFFFFF"), captions.ass_color("#FFD23F")
    ass = tmp_path / "t.ass"
    ass.write_text(HEAD + "Dialogue: 0,0:00:00.00,0:00:05.00,A,,0,0,0,,{\\an5\\pos(540,200)}"
                   + captions.chunk_markup(["واش", "بصح", "غسيل"], hi, base, hl) + "\n", encoding="utf-8")
    png = tmp_path / "t.png"
    fonts = (config.ROOT / "assets" / "fonts").resolve().as_posix()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x335577:s=1080x400:d=1",
                    "-vf", f"ass={ass}:fontsdir={fonts}", "-frames:v", "1", str(png)], check=True)
    a = np.array(Image.open(png).convert("RGB")).astype(int)
    yel = (abs(a[:, :, 0] - 255) < 20) & (abs(a[:, :, 1] - 210) < 25) & (abs(a[:, :, 2] - 63) < 30)
    xs = np.where(yel.any(axis=0))[0]
    assert xs.size, "highlight not rendered"
    c = xs.mean()
    assert {"right": c > 600, "middle": 500 < c < 600, "left": c < 500}[expected], f"highlight centre at {c}"


# ------------------------------------------------------------------ full build_ass renders (1080x1920)
def _frame(ass, t=0.0):
    png = ass.with_suffix(".png")
    fonts = (config.ROOT / "assets" / "fonts").resolve().as_posix()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x335577:s=1080x1920:r=30:d=4",
                    "-vf", f"ass={ass}:fontsdir={fonts}", "-ss", str(t), "-frames:v", "1", str(png)], check=True)
    return np.array(Image.open(png).convert("RGB")).astype(int)


def _box(mask):
    ys, xs = np.where(mask)
    assert xs.size, "nothing rendered"
    return xs.min(), xs.max() + 1, ys.min(), ys.max() + 1


def _yellow(a):
    return (abs(a[:, :, 0] - 255) < 40) & (abs(a[:, :, 1] - 210) < 45) & (abs(a[:, :, 2] - 63) < 70)


def _ink(a):   # anything that is not the background: text, outline, shadow
    return np.abs(a - a[0, 0]).sum(axis=2) > 30


def _caption(tmp_path, tokens, hi):
    """Frame of the real caption pipeline while word `hi` of `tokens` is spoken."""
    words = [{"text": t, "start": float(i), "end": i + 1.0} for i, t in enumerate(tokens)]
    script = {"series": "reflexe", "language": "ary", "hook_title": {}, "scenes": [{"visual": "broll", "text": ""}]}
    tl = {"total": 9.0, "scenes": [{"n": 1, "start": 0.0, "end": 9.0}]}
    return _frame(captions.build_ass(script, tl, [words], tmp_path / f"c{hi}.ass"), hi + 0.5)


def _latin_reference(tmp_path, token):
    """The same token alone, left to right, in the Latin font at the matched size."""
    cap = config.settings()["captions"]
    size = round(cap["size_ary"] * cap["latin_in_ary"])
    ass = captions.build_ass({"series": "reflexe", "language": "fr", "scenes": []}, {"total": 1, "scenes": []}, [], tmp_path / "ref.ass")
    ass.write_text(ass.read_text(encoding="utf-8") + f"Dialogue: 0,0:00:00.00,0:00:05.00,CapLat,,0,0,0,,{{\\an5\\pos(495,1248)"
                   f"\\c{captions.ass_color(cap['highlight'])}\\fs{size}}}{token}\n", encoding="utf-8")
    return _frame(ass)


@pytest.mark.parametrize("parts", [["2%"], ["0,8", "%"], ["135", "°C"]])
def test_number_with_unit_in_arabic_line(tmp_path, parts):
    a = _caption(tmp_path, ["فيه", "غير", *parts], 2)
    got, ref = _yellow(a), _yellow(_latin_reference(tmp_path, " ".join(parts)))
    (x0, x1, y0, y1), (rx0, rx1, ry0, ry1) = _box(got), _box(ref)
    assert abs((x1 - x0) - (rx1 - rx0)) <= 4 and abs((y1 - y0) - (ry1 - ry0)) <= 3, "wrong font or size"
    g, r = got[y0:y1, x0:x1], ref[ry0:ry1, rx0:rx1]
    h, w = min(g.shape[0], r.shape[0]), min(g.shape[1], r.shape[1])
    iou = (g[:h, :w] & r[:h, :w]).sum() / (g[:h, :w] | r[:h, :w]).sum()
    assert iou > 0.75, f"glyphs differ from the left-to-right reference (wrong order?): {iou:.2f}"
    white = _ink(a) & (a.min(axis=2) > 200)
    assert x1 < _box(white)[0] + 5, "the last word read must be on the left"


def test_arabic_digits_are_about_2_5_percent_of_the_height(tmp_path):
    x0, x1, y0, y1 = _box(_yellow(_caption(tmp_path, ["2580"], 0)))
    assert 44 <= y1 - y0 <= 54, y1 - y0


@pytest.mark.parametrize("tokens", [["المستودعات", "والبراميل", "بالمكونات"], ["الميكروبيولوجية", "فالمستودعات"],
                                    ["Amandons", "torréfiés", "فالمعصرة"], ["135 °C", "20 درهم", "والبراميل"]])
def test_two_line_arabic_captions_stay_in_the_safe_zone(tmp_path, tokens):
    z = config.platforms()["safe_zone"]
    for hi in range(len(tokens)):
        x0, x1, y0, y1 = _box(_ink(_caption(tmp_path, tokens, hi)))
        assert x0 >= z["left"] and x1 <= 1080 - z["right"] and y0 >= z["top"] and y1 <= 1920 - z["bottom"], (x0, x1, y0, y1)


@pytest.mark.parametrize("visual", ["broll", "avatar"])
def test_hook_is_fully_drawn_at_frame_0_above_the_captions(tmp_path, visual):
    z = config.platforms()["safe_zone"]
    script = {"series": "reflexe", "language": "ary", "scenes": [{"visual": visual, "text": ""}],
              "hook_title": {"fr": "EAU INJECTÉE ET FUMÉE LIQUIDE", "ary": "الما مزيود والدخان السائل فالسومون"}}
    ass = captions.build_ass(script, {"total": 4.0, "scenes": []}, [], tmp_path / "h.ass")
    first, later = _frame(ass, 0.0), _frame(ass, 1.0)
    assert np.abs(first - later).max() <= 8, "title not complete at frame 0"
    x0, x1, y0, y1 = _box(_ink(first))
    caps = _box(_ink(_caption(tmp_path, ["المستودعات", "والبراميل", "بالمكونات"], 0)))
    assert x0 >= z["left"] and x1 <= 1080 - z["right"] and y0 >= z["top"], (x0, x1, y0, y1)
    assert y1 <= caps[2], f"hook bottom {y1} covers the captions (top {caps[2]})"


@pytest.mark.parametrize("hi", [0, 1, 2])
def test_word_order_does_not_depend_on_the_highlighted_word(tmp_path, hi):
    """libass merges neighbouring blocks of the same style into one run and reverses them a second time: with the
    highlight on the first or last word, the two white words used to swap."""
    cap = config.settings()["captions"]
    words = ["واش", "بصح", "غسيل"]
    a = _caption(tmp_path, words, hi)
    ref = captions.build_ass({"series": "reflexe", "language": "ary", "scenes": []}, {"total": 1, "scenes": []}, [], tmp_path / "ref.ass")
    ref.write_text(ref.read_text(encoding="utf-8") + f"Dialogue: 0,0:00:00.00,0:00:05.00,CapAr,,0,0,0,,{{\\an5\\pos(495,1248)}}"
                   + " ".join(words) + "\n", encoding="utf-8")   # one block: fribidi orders it correctly on its own
    assert cap["size_ary"] >= 140
    fill = lambda x: (x[:, :, 0] > 200) & (x[:, :, 1] > 160)     # white or yellow
    got, want = fill(a), fill(_frame(ref))
    iou = (got & want).sum() / (got | want).sum()
    assert iou > 0.93, f"words out of order with the highlight on word {hi}: {iou:.2f}"


def _auto_reference(tmp_path, text):
    """The same Arabic text laid out by fribidi with automatic base direction (Encoding -1): the correct drawing."""
    ass = captions.build_ass({"series": "reflexe", "language": "ary", "scenes": []}, {"total": 1, "scenes": []}, [], tmp_path / "ref.ass")
    body = ass.read_text(encoding="utf-8").replace(",150,0,1\nStyle: CapLat", ",150,0,-1\nStyle: CapLat")
    ass.write_text(body + "Dialogue: 0,0:00:00.00,0:00:05.00,CapAr,,0,0,0,,{\\an5\\pos(495,1248)}" + text + "\n", encoding="utf-8")
    return _frame(ass)


@pytest.mark.parametrize("token", ["الليبيل،", "رخيصة.", "لا!", "الجواب:", "«عصير»."])
def test_punctuation_stays_on_the_right_side_of_an_arabic_word(tmp_path, token):
    fill = lambda x: (x[:, :, 0] > 200) & (x[:, :, 1] > 160)
    got, want = fill(_caption(tmp_path, [token], 0)), fill(_auto_reference(tmp_path, token))
    iou = (got & want).sum() / (got | want).sum()
    assert iou > 0.93, f"{token}: punctuation misplaced ({iou:.2f})"


def test_brackets_around_an_arabic_word_are_mirrored(tmp_path):
    markup = captions.chunk_markup(["(سكر)"], 0, "B", "H", fonts=("A", "L"))
    assert markup.index("(") < markup.index("سكر") < markup.index(")"), markup   # drawn left to right: ( word )


@pytest.mark.parametrize("tokens,order", [(["ONSSA", "كيقول"], (1, 0)), (["عصير", "=", "nectar"], (2, 1, 0))])
def test_a_darija_line_reads_right_to_left_even_when_it_has_latin_or_signs(tmp_path, tokens, order):
    """`order` = word indexes expected from left to right on screen."""
    centres = [np.where(_yellow(_caption(tmp_path, tokens, hi)).any(axis=0))[0].mean() for hi in range(len(tokens))]
    assert tuple(np.argsort(centres)) == order, centres


def test_hook_and_stamp_punctuation_is_marked_right_to_left(tmp_path):
    s = {"series": "reflexe", "language": "ary", "hook_title": {"ary": "ماشي عصير،"},
         "scenes": [{"visual": "broll", "text": ""}, {"visual": "broll", "text": "", "on_screen": "بلا سكر!"}]}
    tl = {"total": 4.0, "scenes": [{"n": 1, "start": 0.0, "end": 2.0, "dur": 2.0}, {"n": 2, "start": 2.0, "end": 4.0, "dur": 2.0}]}
    text = captions.build_ass(s, tl, [[], []], tmp_path / "p.ass").read_text(encoding="utf-8")
    assert "‏ماشي عصير،‏" in text and "‏بلا سكر!‏" in text


def test_cover_title_stays_big_on_an_avatar_shot(tmp_path):
    """A cover has no captions under it: the title must not be shrunk to make room for them."""
    script = {"series": "vrai_faux", "language": "ary", "scenes": [{"visual": "avatar", "text": ""}],
              "hook_title": {"fr": "LAVER LE POULET ?", "ary": "غسيل الدجاج؟"}}
    ass = captions.hook_ass(script, tmp_path / "h.ass")
    sizes = [int(x) for x in re.findall(r"\\fs(\d+)", ass.read_text(encoding="utf-8"))]
    assert min(sizes) >= 90, sizes
    x0, x1, y0, y1 = _box(_ink(_frame(ass)))
    z = config.platforms()["safe_zone"]
    assert y0 >= 1920 * 0.47 - 20 and y1 <= 1920 - z["bottom"], (y0, y1)   # below the face, above the platform UI


def test_lone_guillemets_are_mirrored_in_a_right_to_left_line():
    markup = captions.chunk_markup(["«", "الحليب", "»"], 1, "B", "H", fonts=("A", "L"))
    assert markup.index("«") < markup.index("الحليب") < markup.index("»"), markup   # drawn left to right: « word »


def _stamp(tmp_path, kw, name):
    s = {"series": "reflexe", "language": "ary", "hook_title": {},
         "scenes": [{"visual": "broll", "text": ""}, {"visual": "broll", "text": "", "on_screen": kw}]}
    tl = {"total": 4.0, "scenes": [{"n": 1, "start": 0.0, "end": 2.0, "dur": 2.0}, {"n": 2, "start": 2.0, "end": 4.0, "dur": 2.0}]}
    return captions.build_ass(s, tl, [[], []], tmp_path / f"{name}.ass")


def test_arabic_stamp_keeps_number_and_unit_together_at_the_stamp_size(tmp_path):
    ass = _stamp(tmp_path, "غير 135 °C", "s")
    line = [x for x in ass.read_text(encoding="utf-8").splitlines() if ",StampAr," in x][0]
    assert r"\fnNoto Sans\fs" in line and line.index("135 °C") < line.index("غير"), line   # drawn left to right: unit block, word
    ink = lambda a: (a.max(axis=2) < 60)
    x0, x1, y0, y1 = _box(ink(_frame(ass, 3.0)))
    wx0, wx1, wy0, wy1 = _box(ink(_frame(_stamp(tmp_path, "غير واش", "w"), 3.0)))
    assert y1 - y0 <= (wy1 - wy0) * 1.25, (y1 - y0, wy1 - wy0)    # '°C' no longer comes out of an oversized fallback font


def test_a_mostly_latin_stamp_with_an_arabic_word_reads_right_to_left(tmp_path):
    line = [x for x in _stamp(tmp_path, "زيت vierge", "m").read_text(encoding="utf-8").splitlines() if x.startswith("Dialogue: 2,")][0]
    assert ",StampAr," in line and line.index("vierge") < line.index("زيت"), line   # drawn left to right: zit is read first
