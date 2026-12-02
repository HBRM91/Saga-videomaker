"""Voice-over: one TTS clip per scene -> trimmed, loudness-matched -> one master track + timeline."""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from . import api, config, media, script as scr, store


def _cache_path(key: str, ext: str) -> Path:
    config.ensure_dirs()
    return config.CACHE_DIR / "voice" / f"{key}.{ext}"


def _synth(text: str, cfg: dict, language: str, ledger: api.Ledger) -> tuple[bytes, str]:
    """Returns (audio bytes, extension). Cached by content so re-renders and localisations are free."""
    prov = cfg["provider"]
    v3 = "v3" in cfg.get("model", "") or cfg.get("elevenlabs", {}).get("model_id") == "eleven_v3"
    clean = text if (v3 and prov in ("openrouter", "elevenlabs")) else scr.strip_tags(text)
    key = hashlib.sha1(f"{prov}|{cfg.get('model')}|{cfg.get('voice')}|{cfg.get('elevenlabs')}|{cfg.get('speed')}|{clean}".encode()).hexdigest()
    ext = "wav" if prov in ("gemini", "mock") else "mp3"
    cp = _cache_path(key, ext)
    if cp.exists():
        return cp.read_bytes(), ext
    cp.parent.mkdir(parents=True, exist_ok=True)
    if prov == "mock":
        n = max(1.4, len(scr.words(text)) / scr.WPS)
        media.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                   f"sine=frequency=180:duration={n:.2f}", "-af", "tremolo=f=5:d=0.9,volume=0.35", str(cp)])
        return cp.read_bytes(), ext
    if prov == "openrouter":
        data = api.OpenRouter(ledger=ledger).tts(cfg["model"], cfg["voice"], clean, cfg.get("speed", 1.0))
    elif prov == "elevenlabs":
        e = cfg["elevenlabs"]
        if not e.get("voice_id"):
            raise SystemExit("voice.elevenlabs.voice_id is empty in config/settings.yaml")
        data = api.ElevenLabs(ledger=ledger).tts(e["voice_id"], clean, e.get("model_id", "eleven_v3"),
                                                  {"ary": "ar", "fr": "fr", "en": "en"}.get(language))
    elif prov == "gemini":
        g = cfg["gemini"]
        data = api.Gemini(ledger=ledger).tts(g["model"], g["voice"], clean)
    else:
        raise SystemExit(f"Unknown voice provider '{prov}'")
    cp.write_bytes(data)
    return data, ext


def _clean(src: Path, dst: Path) -> None:
    """48 kHz mono WAV, leading/trailing silence trimmed, small breathing pad kept."""
    af = ("silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.04,"
          "areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.12,areverse,"
          "adelay=40|40,apad=pad_dur=0.04")
    media.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-ac", "1", "-ar", "48000", "-af", af, str(dst)])


def build(proj: store.Project, ledger: api.Ledger | None = None) -> dict:
    """Creates voice/scene_XX.wav, voice/master.wav and voice/timeline.json. Returns the timeline."""
    media.need_ffmpeg()
    ledger = ledger or api.Ledger()
    cfg = config.settings()["voice"]
    s = proj.script
    vdir = proj.path("voice")
    vdir.mkdir(exist_ok=True)
    gap = float(cfg.get("gap_s", 0.12))
    t, scenes, files = 0.0, [], []
    for i, sc in enumerate(s["scenes"], 1):
        data, ext = _synth(sc["text"], cfg, s["language"], ledger)
        raw = vdir / f"scene_{i:02d}.raw.{ext}"
        raw.write_bytes(data)
        wav = vdir / f"scene_{i:02d}.wav"
        _clean(raw, wav)
        raw.unlink()
        d = media.duration(wav)
        scenes.append({"n": i, "start": round(t, 3), "dur": round(d, 3), "end": round(t + d, 3), "file": wav.name})
        files.append(wav)
        t += d + gap
    # master track = scenes separated by silence
    lst = vdir / "concat.txt"
    sil = vdir / "gap.wav"
    media.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=mono", "-t", f"{gap}", str(sil)])
    lines = []
    for f in files:
        lines += [f"file '{f.name}'", f"file '{sil.name}'"]
    lst.write_text("\n".join(lines) + "\n")
    media.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(vdir / "master.wav")])
    timeline = {"gap": gap, "total": round(t, 3), "scenes": scenes}
    store.write_json(vdir / "timeline.json", timeline)
    proj.add_cost(ledger.items)
    proj.mark("voice", seconds=timeline["total"])
    return timeline
