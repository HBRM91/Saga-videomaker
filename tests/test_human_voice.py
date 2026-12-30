"""Jaouad records the voice: teleprompter -> import (one file or per scene) -> cuts follow HIS timing -> captions/subtitles."""
import json
import subprocess

import pytest

from fakes import FakeLLM, SCRIPT
from saga import align, captions, config, ideas, llm, media, pipeline, script as scr, store, stt, voice


@pytest.fixture
def human(monkeypatch):
    llm.set_client(FakeLLM())
    cfg = config.settings()
    cfg["voice"]["provider"] = "human"
    cfg["subtitles"] = {"langs": ["fr", "en"], "burn": []}
    yield cfg
    cfg["voice"]["provider"] = "mock"
    llm.set_client(None)


def tone(path, seconds):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency=200:duration={seconds}",
                    "-af", "tremolo=f=4:d=0.8,volume=0.4", str(path)], check=True)


def fake_stt(monkeypatch, per_scene_gap=1.0, skip_scene=None):
    """Speech-to-text that 'hears' every script word, 0.4 s each, with a pause between scenes."""
    def run(audio, language, ledger=None, fmt="mp3"):
        words, t = [], 0.3
        for i, sc in enumerate(SCRIPT["scenes"]):
            if i == skip_scene:
                continue
            for w in scr.words(sc["text"]):
                words.append({"text": w, "start": round(t, 2), "end": round(t + 0.35, 2)})
                t += 0.4
            t += per_scene_gap
        return words
    monkeypatch.setattr(stt, "transcribe", run)


def total_len():
    n = sum(len(scr.words(s["text"])) for s in SCRIPT["scenes"])
    return n * 0.4 + len(SCRIPT["scenes"]) * 1.0 + 1.0


def test_make_waits_for_the_recording_and_writes_a_teleprompter(human):
    proj = scr.write(ideas.pick(ideas.generate(n=1)[0]["id"]), "ary")
    scr.approve(proj)
    assert pipeline.make(proj) == "waiting-voice"
    html = proj.path("recording", "teleprompter.html").read_text(encoding="utf-8")
    assert 'dir="rtl"' in html and "Scène 1" in html and "[serious]" not in html
    assert "Before recording" not in html and "Tips" not in html and "Avant d'enregistrer" in html   # Jaouad only gets French
    assert proj.path("recording", "script.txt").exists()


def test_single_recording_is_cut_into_scenes_and_the_video_is_finished(human, monkeypatch, tmp_path):
    proj = scr.write(ideas.pick(ideas.generate(n=1)[0]["id"]), "ary")
    scr.approve(proj)
    rec = tmp_path / "jaouad.wav"
    tone(rec, total_len())
    fake_stt(monkeypatch)
    tl = voice.import_recording(proj, [rec], log=lambda *_: None)
    assert tl["source"] == "human-single" and tl["match_ratio"] > 0.95
    starts = [s["start"] for s in tl["scenes"]]
    assert starts == sorted(starts) and len(starts) == len(SCRIPT["scenes"])
    assert all(s["dur"] > 0.5 for s in tl["scenes"])
    assert pipeline.make(proj) == "done"
    for f in ("final.mp4", "final_clean.mp4", "post.md", "subtitles/ary.srt", "subtitles/fr.srt", "subtitles/en.srt", "subtitles/fr.ass"):
        assert proj.path(f).exists(), f
    assert "[fr] " in proj.path("subtitles", "fr.srt").read_text(encoding="utf-8")
    assert "00:00:00" in proj.path("subtitles", "ary.vtt").read_text(encoding="utf-8")[:40]
    # the caption-free file has the same length as the captioned one and no burned subtitles pass
    assert abs(media.duration(proj.path("final.mp4")) - media.duration(proj.path("final_clean.mp4"))) < 0.2
    post = proj.path("post.md").read_text(encoding="utf-8")
    assert "livraison/" in post and "sous-titres_fr.srt" in post and "miniature.jpg" in post


def test_burned_variant_in_another_language_reuses_the_base_render(human, monkeypatch, tmp_path):
    from saga import render
    proj = scr.write(ideas.pick(ideas.generate(n=1)[0]["id"]), "ary")
    scr.approve(proj)
    rec = tmp_path / "j.wav"
    tone(rec, total_len())
    fake_stt(monkeypatch)
    voice.import_recording(proj, [rec], log=lambda *_: None)
    pipeline.make(proj)
    base_mtime = proj.path("base", "video.mp4").stat().st_mtime
    out = render.variant(proj, "fr")
    assert out.name == "final_fr.mp4" and out.exists()
    assert proj.path("base", "video.mp4").stat().st_mtime == base_mtime      # footage was NOT re-rendered


def test_one_file_per_scene(human, tmp_path):
    proj = scr.write(ideas.pick(ideas.generate(n=1)[0]["id"]), "ary")
    files = []
    for i in range(len(SCRIPT["scenes"])):
        f = tmp_path / f"s{i}.wav"
        tone(f, 2.0 + i * 0.1)
        files.append(f)
    tl = voice.import_recording(proj, files)
    assert tl["source"] == "human-scenes" and len(tl["scenes"]) == len(files)
    with pytest.raises(SystemExit, match="one per scene"):
        voice.import_recording(proj, files[:3])


def test_recording_that_misses_a_scene_is_rejected_with_a_clear_message(human, monkeypatch, tmp_path):
    proj = scr.write(ideas.pick(ideas.generate(n=1)[0]["id"]), "ary")
    rec = tmp_path / "j.wav"
    tone(rec, total_len())
    fake_stt(monkeypatch, skip_scene=3)
    with pytest.raises(SystemExit, match=r"Scene\(s\) \[4\]"):
        voice.import_recording(proj, [rec], log=lambda *_: None)


def test_locate_keeps_improvised_words_visible():
    sc = [["واش", "عارف"], ["بزاف", "د", "الزعفران"]]
    words = [{"text": "واش", "start": 0.2, "end": 0.5}, {"text": "عارف", "start": 0.5, "end": 0.9},
             {"text": "بزاف", "start": 2.0, "end": 2.4}, {"text": "ايوا", "start": 2.4, "end": 2.6},
             {"text": "الزعفران", "start": 2.6, "end": 3.4}]
    r = align.locate(sc, words, 4.0)
    assert 1.0 < r["cuts"][1] < 2.0 and [w["text"] for w in r["words"][1]] == ["بزاف", "ايوا", "الزعفران"]


def test_srt_cues_never_overlap_and_translations_keep_timing():
    ws = [[{"text": f"w{i}", "start": i * 0.4, "end": i * 0.4 + 0.35} for i in range(20)]]
    cs = captions.cues(ws, 20)
    assert all(a["end"] <= b["start"] for a, b in zip(cs, cs[1:])) and len(cs) > 1
    srt = captions.to_srt(cs)
    assert srt.startswith("1\n00:00:00,000 --> ")


def talking_clip(path, speech_s, total_s, color):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={color}:s=720x1280:r=24:d={total_s}",
                    "-f", "lavfi", "-i", f"sine=frequency=220:duration={speech_s}", "-af", f"apad=whole_dur={total_s}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-shortest", str(path)], check=True)


def test_guide_cut_uses_engine_speech_and_cuts_avatar_scenes_from_the_clips(human, monkeypatch, tmp_path):
    proj = scr.write(ideas.pick(ideas.generate(n=1)[0]["id"]), "ary")
    scr.approve(proj)
    c1, c2 = tmp_path / "a.mp4", tmp_path / "b.mp4"
    talking_clip(c1, 5.0, 8.0, "red")      # scenes 1-4 spoken in the first 5 s, then 3 s of silence (must be trimmed)
    talking_clip(c2, 4.0, 7.0, "green")    # scenes 5-7

    def run(audio, language, ledger=None, fmt="mp3"):
        words = []
        for lo, hi, idxs in ((0.2, 4.9, range(0, 4)), (5.6, 9.2, range(4, 7))):
            toks = [w for i in idxs for w in scr.words(SCRIPT["scenes"][i]["text"])]
            step = (hi - lo) / len(toks)
            words += [{"text": w, "start": round(lo + k * step, 3), "end": round(lo + k * step + step * 0.8, 3)} for k, w in enumerate(toks)]
        return words
    monkeypatch.setattr(stt, "transcribe", run)
    tl = voice.import_native(proj, [c1, c2], log=lambda *_: None)
    assert tl["source"] == "native" and 8.5 < tl["total"] < 10.0          # silence between/after the clips was trimmed
    for n in (1, 5, 7):                                                    # the avatar scenes
        f = proj.path("clips", f"s{n:02d}.mp4")
        assert f.exists() and media.duration(f) > 0.8
    assert not proj.path("clips", "s02.mp4").exists()                      # b-roll scenes are not cut from the talking clips
    cfg = config.settings()
    cfg["visuals"]["avatar"].update(provider="external", mode="native")
    try:
        assert pipeline.make(proj) == "done"                               # b-roll comes from the (mock) engine
    finally:
        cfg["visuals"]["avatar"].update(provider="mock", mode="lipsync")
    assert proj.path("final.mp4").exists()
