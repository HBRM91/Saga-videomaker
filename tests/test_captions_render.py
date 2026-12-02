"""Pixel-level proof that Arabic captions read right-to-left with the highlighted word in the right place."""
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
