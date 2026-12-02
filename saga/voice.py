"""Voice-over: one TTS clip per scene -> trimmed, loudness-matched -> one master track + timeline."""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from . import align, api, config, media, script as scr, store, stt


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


def _assemble(proj: store.Project, files: list[Path], gap: float, source: str) -> dict:
    """scene wavs -> voice/master.wav (scenes separated by `gap` s of silence) + voice/timeline.json"""
    vdir = proj.path("voice")
    t, scenes = 0.0, []
    for i, wav in enumerate(files, 1):
        d = media.duration(wav)
        scenes.append({"n": i, "start": round(t, 3), "dur": round(d, 3), "end": round(t + d, 3), "file": wav.name})
        t += d + gap
    sil = vdir / "gap.wav"
    media.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", f"{max(gap, 0.01)}", str(sil)])
    lines = []
    for f in files:
        lines += [f"file '{f.name}'", f"file '{sil.name}'"]
    (vdir / "concat.txt").write_text("\n".join(lines) + "\n")
    media.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(vdir / "concat.txt"), "-c", "copy", str(vdir / "master.wav")])
    timeline = {"gap": gap, "total": round(t, 3), "scenes": scenes, "source": source}
    store.write_json(vdir / "timeline.json", timeline)
    return timeline


def build(proj: store.Project, ledger: api.Ledger | None = None) -> dict:
    """Synthetic voice (TTS): one clip per scene. Creates voice/scene_XX.wav, master.wav, timeline.json."""
    media.need_ffmpeg()
    ledger = ledger or api.Ledger()
    cfg = config.settings()["voice"]
    s = proj.script
    vdir = proj.path("voice")
    vdir.mkdir(exist_ok=True)
    files = []
    for i, sc in enumerate(s["scenes"], 1):
        data, ext = _synth(sc["text"], cfg, s["language"], ledger)
        raw = vdir / f"scene_{i:02d}.raw.{ext}"
        raw.write_bytes(data)
        wav = vdir / f"scene_{i:02d}.wav"
        _clean(raw, wav)
        raw.unlink()
        files.append(wav)
    timeline = _assemble(proj, files, float(cfg.get("gap_s", 0.12)), "tts")
    proj.add_cost(ledger.items)
    proj.mark("voice", seconds=timeline["total"])
    return timeline


# ---------------------------------------------------------------------------------------------- human voice-over
def _clean_human(src: Path, dst: Path) -> None:
    """Phone recording -> clean 48 kHz mono WAV: rumble filter, light denoise, silence trimmed. Keeps the performance as is."""
    af = ("highpass=f=75,afftdn=nr=10:nf=-40,"
          "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.05,"
          "areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.15,areverse,"
          "adelay=40|40,apad=pad_dur=0.04")
    media.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", "48000", "-af", af, str(dst)])


def import_recording(proj: store.Project, files: list[Path], ledger: api.Ledger | None = None, log=print) -> dict:
    """Use Jaouad's own recording instead of a synthetic voice.

    * ONE file with the whole script  -> speech-to-text finds where each scene starts (cuts follow HIS timing);
    * one file PER scene (in order)   -> scenes are used as recorded.
    Captions show what he actually said (approved spelling where it matches). Returns the timeline."""
    media.need_ffmpeg()
    ledger = ledger or api.Ledger()
    s = proj.script
    n = len(s["scenes"])
    vdir = proj.path("voice")
    for old in vdir.glob("*") if vdir.exists() else []:
        old.unlink()
    vdir.mkdir(exist_ok=True)
    files = [Path(f) for f in files]
    for f in files:
        if not f.exists():
            raise SystemExit(f"audio file not found: {f}")
    if len(files) == 1:
        master = vdir / "master.wav"
        _clean_human(files[0], master)
        total = media.duration(master)
        tmp = vdir / "stt.mp3"
        media.run(["ffmpeg", "-y", "-v", "error", "-i", str(master), "-ac", "1", "-ar", "24000", "-b:a", "64k", str(tmp)])
        words = stt.transcribe(tmp.read_bytes(), s["language"], ledger)
        tmp.unlink()
        if not words:
            raise SystemExit("A single continuous recording needs speech-to-text to find the scenes (stt.provider must not be 'none'). "
                             "Alternatively record one file per scene.")
        loc = align.locate([scr.words(sc["text"]) for sc in s["scenes"]], words, total)
        scenes = []
        for i in range(n):
            a, b = loc["cuts"][i], loc["cuts"][i + 1]
            wav = vdir / f"scene_{i + 1:02d}.wav"
            media.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", str(master), "-c", "copy", str(wav)])
            scenes.append({"n": i + 1, "start": a, "dur": round(b - a, 3), "end": b, "file": wav.name})
        timeline = {"gap": 0.0, "total": round(total, 3), "scenes": scenes, "source": "human-single", "match_ratio": loc["ratio"]}
        store.write_json(vdir / "timeline.json", timeline)
        store.write_json(vdir / "words.json", loc["words"])
        if loc["ratio"] < 0.7:
            log(f"  ! only {loc['ratio']:.0%} of the script words were found in the recording: he changed a lot. Captions follow his speech; "
                "re-read review.md if the facts changed (fact-check applies to the SCRIPT, not to improvisation).")
    else:
        if len(files) != n:
            raise SystemExit(f"{len(files)} audio files given but the script has {n} scenes. Give 1 file (whole script) or {n} files (one per scene, in order).")
        cleaned = []
        for i, f in enumerate(files, 1):
            wav = vdir / f"scene_{i:02d}.wav"
            _clean_human(f, wav)
            cleaned.append(wav)
        timeline = _assemble(proj, cleaned, 0.12, "human-scenes")
    proj.add_cost(ledger.items)
    proj.mark("voice", seconds=timeline["total"], source=timeline["source"])
    return timeline


# ---------------------------------------------------------------------------------------------- recording sheet
HINTS = {"[serious]": "ton sérieux", "[excited]": "ton enthousiaste", "[curious]": "ton curieux", "[softly]": "doucement"}


def teleprompter(proj: store.Project) -> Path:
    """Self-contained HTML page for the phone: big text, one card per scene, tap-to-scroll, font size and speed controls."""
    import html
    s = proj.script
    rtl = s["language"] in ("ary", "ar")
    cards = []
    for i, sc in enumerate(s["scenes"], 1):
        raw = sc["text"]
        hint = next((h for t, h in HINTS.items() if t in raw), "")
        secs = max(2, round(len(scr.words(raw)) / scr.WPS))
        cards.append(f'<section><div class="meta">Scène {i} · ~{secs}s · {sc.get("role", "")}{" · " + hint if hint else ""}</div>'
                     f'<p>{html.escape(scr.strip_tags(raw))}</p></section>')
    page = f"""<!doctype html><html lang="{'ar' if rtl else s['language']}" dir="{'rtl' if rtl else 'ltr'}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(s['title'])}</title>
<style>
body{{margin:0;background:#111;color:#fff;font-family:'Noto Sans Arabic','Segoe UI',Tahoma,Arial,sans-serif;}}
header{{position:sticky;top:0;background:#000d;padding:10px 14px;display:flex;gap:10px;align-items:center;flex-wrap:wrap;font-size:14px}}
button{{font-size:18px;padding:6px 12px;border-radius:8px;border:0}} #t{{font-size:34px;line-height:1.7}}
section{{padding:18px 18px 8px;border-bottom:1px solid #333}} .meta{{color:#ffd23f;font-size:13px;margin-bottom:6px;direction:ltr;text-align:left}}
p{{margin:0 0 10px}} .tips{{padding:14px;color:#aaa;font-size:14px;direction:ltr;text-align:left}}
</style></head><body>
<header><b>{html.escape(s['title'])}</b><button onclick="z(-4)">A−</button><button onclick="z(4)">A+</button>
<label>Défilement <input id="sp" type="range" min="0" max="6" value="0"></label></header>
<div class="tips">Tips: quiet room, phone 20 cm from the mouth, speak like to a friend (not reading). Pause 1 second between scenes. One take for the whole script
is fine (the app finds the scenes), or re-record only a bad scene as its own file. Say it in YOUR words if a sentence feels unnatural: your version wins.</div>
<div id="t">{''.join(cards)}</div>
<script>let f=34;function z(d){{f+=d;document.getElementById('t').style.fontSize=f+'px'}}
setInterval(()=>{{const v=+document.getElementById('sp').value;if(v)window.scrollBy(0,v)}},60);</script></body></html>"""
    out = proj.path("recording")
    out.mkdir(exist_ok=True)
    (out / "teleprompter.html").write_text(page, encoding="utf-8")
    plain = [f"{i}. {scr.strip_tags(sc['text'])}" for i, sc in enumerate(s["scenes"], 1)]
    (out / "script.txt").write_text(s["title"] + "\n\n" + "\n\n".join(plain) + "\n", encoding="utf-8")
    return out / "teleprompter.html"
