"""Voice-over: one TTS clip per scene -> trimmed, loudness-matched -> one master track + timeline."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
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


def spoken_hash(s: dict) -> str:
    """Fingerprint of the spoken lines, kept in the timeline: an edited line needs a new voice before any delivery."""
    lines = [s.get("language"), [scr.strip_tags(sc["text"]) for sc in s["scenes"]]]
    return hashlib.sha1(json.dumps(lines, ensure_ascii=False).encode()).hexdigest()[:16]


def _new_voice(proj: store.Project, s: dict) -> None:
    """Call before the old voice is replaced: its delivery is wrong, and so are translations of lines since edited."""
    shutil.rmtree(proj.path(store.DELIVERY), ignore_errors=True)
    old = (store.read_json(proj.path("voice", "timeline.json"), {}) or {}).get("script")
    if old and old != spoken_hash(s):
        proj.path("subtitles", "translations.json").unlink(missing_ok=True)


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
    timeline = {"gap": gap, "total": round(t, 3), "scenes": scenes, "source": source, "script": spoken_hash(proj.script)}
    store.write_json(vdir / "timeline.json", timeline)
    return timeline


def build(proj: store.Project, ledger: api.Ledger | None = None) -> dict:
    """Synthetic voice (TTS): one clip per scene. Creates voice/scene_XX.wav, master.wav, timeline.json."""
    media.need_ffmpeg()
    ledger = ledger or api.Ledger()
    cfg = config.settings()["voice"]
    s = proj.script
    _new_voice(proj, s)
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
    _new_voice(proj, s)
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
        timeline = {"gap": 0.0, "total": round(total, 3), "scenes": scenes, "source": "human-single", "match_ratio": loc["ratio"],
                    "script": spoken_hash(s)}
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


# ---------------------------------------------------------------------------------------------- guide cut (engine speaks)
def _speech_end(wav: Path) -> float:
    """End of the last speech in a clip's audio (start of the trailing silence), found with ffmpeg silencedetect."""
    import re
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(wav), "-af", "silencedetect=n=-42dB:d=0.35", "-f", "null", "-"],
                       capture_output=True, text=True)
    total = media.duration(wav)
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", p.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", p.stderr)]
    if starts and (len(ends) < len(starts) or ends[-1] >= total - 0.05):   # silence runs to the end of the clip
        return min(total, starts[-1] + 0.3)
    return total


def import_native(proj: store.Project, clips: list[Path], ledger: api.Ledger | None = None, log=print) -> dict:
    """GUIDE CUT. Talking clips generated by an engine WITH its own speech (e.g. Kling, French) are used as a scratch voice:
    their audio (trailing silence trimmed) is concatenated, scenes are located in it with speech-to-text, and every avatar scene
    is cut from the clip that speaks it, so lips match the scratch voice. Jaouad later re-records the voice."""
    media.need_ffmpeg()
    ledger = ledger or api.Ledger()
    s = proj.script
    n = len(s["scenes"])
    vdir = proj.path("voice")
    _new_voice(proj, s)
    shutil.rmtree(vdir, ignore_errors=True)
    vdir.mkdir()
    segs, off = [], 0.0
    for k, clip in enumerate(clips):
        raw = vdir / f"native_{k}_raw.wav"
        media.run(["ffmpeg", "-y", "-v", "error", "-i", str(clip), "-vn", "-ac", "1", "-ar", "48000", str(raw)])
        end = _speech_end(raw)
        seg = vdir / f"native_{k}.wav"
        media.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-t", f"{end:.3f}", str(seg)])
        raw.unlink()
        segs.append({"clip": Path(clip), "wav": seg, "start": off, "dur": end})
        off += end
    (vdir / "concat.txt").write_text("".join(f"file '{x['wav'].name}'\n" for x in segs))
    master = vdir / "master.wav"
    media.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(vdir / "concat.txt"), "-c", "copy", str(master)])
    total = media.duration(master)
    tmp = vdir / "stt.mp3"
    media.run(["ffmpeg", "-y", "-v", "error", "-i", str(master), "-ac", "1", "-ar", "24000", "-b:a", "64k", str(tmp)])
    words = stt.transcribe(tmp.read_bytes(), s["language"], ledger)
    tmp.unlink()
    if not words:
        raise SystemExit("speech-to-text is required to find the scenes in the engine's speech (stt.provider must not be 'none')")
    loc = align.locate([scr.words(sc["text"]) for sc in s["scenes"]], words, total)
    scenes = []
    (proj.dir / "clips").mkdir(exist_ok=True)
    for i, sc in enumerate(s["scenes"]):
        a, b = loc["cuts"][i], loc["cuts"][i + 1]
        wav = vdir / f"scene_{i + 1:02d}.wav"
        media.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", str(master), "-c", "copy", str(wav)])
        scenes.append({"n": i + 1, "start": a, "dur": round(b - a, 3), "end": b, "file": wav.name})
        if sc["visual"] == "avatar":
            seg = next((x for x in reversed(segs) if x["start"] <= a + 0.02), segs[0])
            local = max(a - seg["start"], 0.0)
            length = min(b - a + 0.2, media.duration(seg["clip"]) - local)
            media.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{local:.3f}", "-i", str(seg["clip"]), "-t", f"{length:.3f}", "-an",
                       "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", str(proj.path("clips", f"s{i + 1:02d}.mp4"))])
    timeline = {"gap": 0.0, "total": round(total, 3), "scenes": scenes, "source": "native", "match_ratio": loc["ratio"],
                "script": spoken_hash(s)}
    store.write_json(vdir / "timeline.json", timeline)
    # captions = the approved script (what SHOULD be said), timed to the scratch speech; the engine may paraphrase or misspeak
    script_words = []
    for i, sc in enumerate(s["scenes"]):
        a, b = loc["cuts"][i], loc["cuts"][i + 1]
        heard = [{"text": w["text"], "start": w["start"] - a, "end": w["end"] - a} for w in words if a <= w["start"] < b]
        script_words.append(align.align(scr.words(sc["text"]), heard, a, b))
    store.write_json(vdir / "words.json", script_words)
    proj.add_cost(ledger.items)
    proj.mark("voice", seconds=timeline["total"], source="native")
    if loc["ratio"] < 0.8:
        log(f"  ! only {loc['ratio']:.0%} of the script words were found in the engine's speech (it may have paraphrased)")
    return timeline


# ---------------------------------------------------------------------------------------------- recording sheet
HINTS = {"[serious]": "ton sérieux", "[excited]": "ton enthousiaste", "[curious]": "ton curieux", "[softly]": "doucement"}


ROLES_FR = {"hook": "accroche", "step": "étape", "result": "résultat", "limit": "limite du test", "cta": "question finale"}


def teleprompter(proj: store.Project, reference: store.Project | None = None) -> Path:
    """Page HTML autonome pour le téléphone (EN FRANÇAIS, pour Jaouad): un bloc par scène, texte grand, taille et défilement réglables.
    `reference` = une autre version du script (ex. la version française) affichée en petit sous chaque ligne, comme repère."""
    import html
    s = proj.script
    rtl = s["language"] in ("ary", "ar")
    ref = reference.script["scenes"] if reference and len(reference.script["scenes"]) == len(s["scenes"]) else None
    spoken = "en français, comme tu parles, en tutoyant" if s["language"] == "fr" else "darija mélangé de français comme d'habitude"
    cards = []
    for i, sc in enumerate(s["scenes"], 1):
        raw = sc["text"]
        hint = next((h for t, h in HINTS.items() if t in raw), "")
        secs = max(2, round(len(scr.words(raw)) / scr.WPS))
        refline = f'<div class="ref">Repère (français) : {html.escape(scr.strip_tags(ref[i - 1]["text"]))}</div>' if ref else ""
        cards.append(f'<section><div class="meta">Scène {i} · environ {secs} s · {ROLES_FR.get(sc.get("role", ""), "")}{" · " + hint if hint else ""}</div>'
                     f'<p>{html.escape(scr.strip_tags(raw))}</p>{refline}</section>')
    page = f"""<!doctype html><html lang="{'ar' if rtl else s['language']}" dir="{'rtl' if rtl else 'ltr'}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(s['title'])}</title>
<style>
body{{margin:0;background:#111;color:#fff;font-family:'Noto Sans Arabic','Segoe UI',Tahoma,Arial,sans-serif;}}
header{{position:sticky;top:0;background:#000d;padding:10px 14px;display:flex;gap:10px;align-items:center;flex-wrap:wrap;font-size:14px;direction:ltr}}
button{{font-size:18px;padding:6px 12px;border-radius:8px;border:0}} #t{{font-size:34px;line-height:1.7}}
section{{padding:18px 18px 8px;border-bottom:1px solid #333}} .meta{{color:#ffd23f;font-size:13px;margin-bottom:6px;direction:ltr;text-align:left}}
.ref{{color:#9aa;font-size:15px;line-height:1.4;direction:ltr;text-align:left;margin:0 0 10px}}
p{{margin:0 0 10px}} .tips{{padding:14px;color:#bbb;font-size:15px;direction:ltr;text-align:left;line-height:1.5}}
</style></head><body>
<header><b>{html.escape(s['title'])}</b><button onclick="z(-4)">A−</button><button onclick="z(4)">A+</button>
<label>Défilement <input id="sp" type="range" min="0" max="6" value="0"></label></header>
<div class="tips"><b>Avant d'enregistrer :</b> lis tout le script. Si un fait est faux ou si une phrase sonne mal, <b>dis-le à ta façon : l'expert, c'est toi</b>.<br>
<b>Enregistrement :</b> endroit calme, téléphone à ~20 cm de la bouche, {spoken}, ton naturel (comme à un ami).
Une seule prise pour toute la vidéo, avec 1 seconde de pause entre les scènes. Si une scène rate, enregistre juste celle-là à part.
Les températures sont en degrés Celsius.</div>
<div id="t">{''.join(cards)}</div>
<script>let f=34;function z(d){{f+=d;document.getElementById('t').style.fontSize=f+'px'}}
setInterval(()=>{{const v=+document.getElementById('sp').value;if(v)window.scrollBy(0,v)}},60);</script></body></html>"""
    out = proj.path("recording")
    out.mkdir(exist_ok=True)
    (out / "teleprompter.html").write_text(page, encoding="utf-8")
    plain = [f"{i}. {scr.strip_tags(sc['text'])}" + (f"\n   (repère français : {scr.strip_tags(ref[i - 1]['text'])})" if ref else "") for i, sc in enumerate(s["scenes"], 1)]
    (out / "script.txt").write_text(s["title"] + "\n\n" + "\n\n".join(plain) + "\n", encoding="utf-8")
    return out / "teleprompter.html"
