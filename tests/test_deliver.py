"""The standing delivery model: a raw video (no burned text, voice only), subtitle files and a thumbnail."""
import json
from pathlib import Path

import pytest
from PIL import Image

from saga import captions, config, deliver, media, render, store, visuals, voice

ROOT = Path(__file__).resolve().parent.parent


def script():
    return {"title": "t", "series": "reflexe", "language": "fr", "hook_title": {"fr": "PAS DANS LA MAISON", "ary": "ماشي وسط الدار"},
            "scenes": [{"text": "a", "on_screen": "", "visual": "broll", "broll_prompt": "a pot on a table"},
                       {"text": "b", "on_screen": "DEHORS", "visual": "broll", "broll_prompt": "a door open to a yard"}]}


TIMELINE = {"total": 4.0, "scenes": [{"n": 1, "start": 0.0, "dur": 2.0, "end": 2.0}, {"n": 2, "start": 2.0, "dur": 2.0, "end": 4.0}]}


def test_titles_file_holds_the_hook_and_keywords_without_overlap():
    srt = captions.titles_srt(script(), TIMELINE)
    assert "PAS DANS LA MAISON" in srt and "DEHORS" in srt and "ماشي" not in srt
    assert "00:00:00,000 --> 00:00:02,100" in srt and "00:00:02,100 --> 00:00:04,000" in srt


def test_delivery_folder_holds_raw_video_subtitles_and_thumbnail(tmp_path):
    proj = store.Project.create("livraison")
    proj.save_script(script())
    voice = proj.path("voice"); voice.mkdir()
    base = proj.path("base"); base.mkdir()
    media.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x406020:s=1080x1920:r=30:d=4",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", str(base / "video.mp4")])
    media.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=220:d=4", str(voice / "master.wav")])
    media.run(["ffmpeg", "-y", "-v", "error", "-i", str(base / "video.mp4"), "-frames:v", "1", str(proj.path("cover_base.jpg"))])
    store.write_json(voice / "timeline.json", TIMELINE)
    store.write_json(voice / "words.json", [[{"text": "Bonjour.", "start": 0.1, "end": 1.0}], [{"text": "Dehors.", "start": 2.1, "end": 3.0}]])
    (proj.path(deliver.FOLDER)).mkdir()
    (proj.path(deliver.FOLDER) / "sous-titres_en.srt").write_text("stale", encoding="utf-8")

    out = deliver.build(proj)

    assert sorted(p.name for p in out.iterdir()) == ["miniature.jpg", "sous-titres_fr.srt", "titres-ecran.srt", "video.mp4"]
    assert "Bonjour." in (out / "sous-titres_fr.srt").read_text(encoding="utf-8")
    info = media.probe(out / "video.mp4")
    assert {s["codec_type"] for s in info["streams"]} == {"video", "audio"}
    with Image.open(out / "miniature.jpg") as im:
        assert im.size == (1080, 1920)
    frame = tmp_path / "f.png"
    media.run(["ffmpeg", "-y", "-v", "error", "-ss", "0.5", "-i", str(out / "video.mp4"), "-frames:v", "1", str(frame)])
    with Image.open(frame) as im:                              # one flat colour: nothing is burned on the video
        lows_highs = im.convert("RGB").getextrema()
    assert all(high - low <= 6 for low, high in lows_highs), lows_highs


def fake_render(proj):
    proj.save_script(script())
    voice_dir = proj.path("voice"); voice_dir.mkdir()
    base = proj.path("base"); base.mkdir()
    (base / "video.mp4").write_bytes(b"old cut")
    store.write_json(voice_dir / "timeline.json", dict(TIMELINE, source="tts"))
    store.write_json(voice_dir / "words.json", [[], []])
    (voice_dir / "master.wav").write_bytes(b"old voice")
    proj.mark("render", inputs=render.fingerprint(proj, visuals.plan_jobs(proj)))
    (proj.path(deliver.FOLDER)).mkdir()


def test_a_changed_voice_never_ships_with_the_old_cut():
    proj = store.Project.create("vieille voix")
    fake_render(proj)
    assert deliver.blocked(proj) is None
    proj.path("voice", "master.wav").write_bytes(b"new voice")
    assert "saga make" in deliver.blocked(proj)
    with pytest.raises(SystemExit):
        deliver.build(proj)
    assert not proj.path(deliver.FOLDER).exists()


def test_an_edited_line_needs_a_new_voice_before_delivery():
    proj = store.Project.create("ligne modifiée")
    fake_render(proj)
    tl = store.read_json(proj.path("voice", "timeline.json"))
    store.write_json(proj.path("voice", "timeline.json"), dict(tl, script=voice.spoken_hash(proj.script)))
    proj.mark("render", inputs=render.fingerprint(proj, visuals.plan_jobs(proj)))
    assert deliver.blocked(proj) is None
    s = proj.script
    s["scenes"][0]["text"] = "autre phrase"
    proj.save_script(s)
    assert "redo the voice" in deliver.blocked(proj)


def test_a_guide_cut_is_never_handed_over():
    proj = store.Project.create("coupe guide")
    fake_render(proj)
    store.write_json(proj.path("voice", "timeline.json"), dict(TIMELINE, source="native"))
    said = []
    deliver.refresh(proj, log=said.append)
    assert "ne pas publier" in said[0] and not proj.path(deliver.FOLDER).exists()


def test_french_is_the_default_voice_and_the_queue_fits_the_format():
    assert deliver.voice_lang() == "fr" and config.brand()["language"]["default"] == "fr"
    assert deliver.language_warning({"language": "fr"}) is None and "ary" in deliver.language_warning({"language": "ary"})
    from saga import script as scr
    for e in json.loads((ROOT / "docs" / "bank" / "banque.json").read_text(encoding="utf-8")):
        if e["rank"] not in (34, 101, 102, 105, 108, 109):
            continue
        s = e["script"]
        fr = dict(s, language="fr", scenes=[dict(sc, text=line) for sc, line in zip(s["scenes"], s["fr_reference"])])
        assert scr.lint(fr)[0] == [], e["rank"]
