"""Final assembly with ffmpeg: clips -> 1080x1920 segments -> concat -> voice + music mix -> captions -> final.mp4"""
from __future__ import annotations

import random
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

from . import captions, config, media, store, visuals


def _fonts_arg() -> str:
    d = (config.ROOT / "assets" / "fonts").resolve().as_posix()
    return d.replace(":", r"\:")


def _segment(src: Path, off: float, length: float, out: Path, fps: int, w: int, h: int, crf: int) -> None:
    """Cut `length` seconds starting at `off`, fill 9:16, constant fps. Short clips are slowed (<=1.25x) then frozen: generate b-roll with a margin so this never triggers."""
    avail = max(media.duration(src) - off, 0.1)
    # lanczos upscale (Kling clips are 720p) + a light unsharp to win back edge detail lost by the upscale
    vf = [f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos", f"crop={w}:{h}", "unsharp=5:5:0.5:3:3:0.0"]
    if avail < length:
        f = min(length / avail, 1.25)
        vf.append(f"setpts={f:.4f}*PTS")
        if avail * f < length:
            vf.append(f"tpad=stop_mode=clone:stop_duration={length - avail * f + 0.1:.3f}")
    vf += [f"fps={fps}", "setsar=1", "format=yuv420p"]
    media.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{off:.3f}", "-i", str(src), "-t", f"{length:.3f}",
               "-vf", ",".join(vf), "-an", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
               "-g", str(fps * 2), "-pix_fmt", "yuv420p", str(out)])


def _music() -> Path | None:
    d = config.ROOT / config.settings()["render"]["music_dir"]
    tracks = [p for p in sorted(d.glob("*")) if p.suffix.lower() in (".mp3", ".wav", ".m4a", ".ogg")] if d.exists() else []
    return random.Random(len(tracks)).choice(tracks) if tracks else None


def _mix_audio(master: Path, total: float, out: Path, music: bool = True) -> None:
    rn = config.settings()["render"]
    music = _music() if music else None
    voice = "aresample=48000,acompressor=threshold=-20dB:ratio=3:attack=5:release=90"
    norm = f"loudnorm=I={rn['loudness_lufs']}:TP=-1.5:LRA=11"
    if music:
        fc = (f"[0:a]{voice},asplit=2[v1][v2];"
              f"[1:a]aresample=48000,volume={rn['music_volume']},afade=t=in:d=0.6,afade=t=out:st={max(total-1.2,0):.2f}:d=1.2[m];"
              f"[m][v1]sidechaincompress=threshold=0.035:ratio=9:attack=8:release=400[d];"
              f"[v2][d]amix=inputs=2:duration=first:normalize=0,{norm},atrim=0:{total:.3f}[a]")
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(master), "-stream_loop", "-1", "-i", str(music),
               "-filter_complex", fc, "-map", "[a]"]
    else:
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(master), "-af", f"{voice},{norm},atrim=0:{total:.3f}"]
    media.run(cmd + ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(out)])


def base(proj: store.Project) -> tuple[Path, Path]:
    """Caption-free master: base/video.mp4 (1080x1920 cut to the voice timeline) + base/audio.m4a (voice + music, -14 LUFS).
    Every caption language is a quick final pass on top of this, so a translation never re-renders the footage."""
    media.need_ffmpeg()
    rn = config.settings()["render"]
    W, H, FPS, CRF = rn["width"], rn["height"], rn["fps"], rn["crf"]
    tl = store.read_json(proj.path("voice", "timeline.json"))
    jobs = visuals.plan_jobs(proj)
    _done, pending = visuals.status(proj, jobs)
    if pending:
        raise SystemExit("Clips still missing: " + ", ".join(j["id"] for j in pending) +
                         "\n  -> run `saga clips` (automatic engines) or the fulfil skill for 'external' jobs.")
    work = proj.path("work")
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    # which source clip (and offset) feeds each scene
    src: dict[int, tuple[Path, float]] = {}
    for j in jobs:
        if "slices" in j:
            for sl in j["slices"]:
                src[sl["scene"]] = (proj.path(j["out"]), sl["off"])
        else:
            src[j["scene"]] = (proj.path(j["out"]), 0.0)
    segs = []
    for tsc in tl["scenes"]:
        n, length = tsc["n"], tsc["dur"] + tl["gap"]
        out = work / f"seg_{n:02d}.mp4"
        p, off = src[n]
        _segment(p, off, length, out, FPS, W, H, CRF)
        segs.append(out)
    (work / "list.txt").write_text("".join(f"file '{x.name}'\n" for x in segs))
    out_dir = proj.path("base")
    out_dir.mkdir(exist_ok=True)
    video, audio = out_dir / "video.mp4", out_dir / "audio.m4a"
    media.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(work / "list.txt"), "-c", "copy", str(video)])
    # caption-free frame for the cover (package.py adds the hook title)
    media.run(["ffmpeg", "-y", "-v", "error", "-ss", "1.0", "-i", str(video), "-frames:v", "1", "-q:v", "2", str(proj.path("cover_base.jpg"))])
    _mix_audio(proj.path("voice", "master.wav"), media.duration(video), audio)
    shutil.rmtree(work, ignore_errors=True)
    return video, audio


def burn(proj: store.Project, ass: Path | None, out: Path) -> Path:
    """Final pass: burn `ass` captions onto the base video (or just mux when ass is None -> caption-free file)."""
    rn = config.settings()["render"]
    video, audio = proj.path("base", "video.mp4"), proj.path("base", "audio.m4a")
    if not video.exists():
        base(proj)
    if ass is None:
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(audio), "-c:v", "copy", "-c:a", "copy",
               "-movflags", "+faststart", "-shortest", str(out)]
        media.run(cmd, cwd=proj.dir)
        return out
    vf = f"ass={ass.relative_to(proj.dir).as_posix()}:fontsdir={_fonts_arg()}"
    media.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(audio), "-vf", vf, "-c:v", "libx264", "-preset", "medium",
               "-crf", str(rn["crf"]), "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", str(rn["fps"]), "-c:a", "copy",
               "-movflags", "+faststart", "-shortest", str(out)], cwd=proj.dir)
    return out


def _inputs(proj: store.Project, jobs: list[dict]) -> list[Path]:
    files = [proj.path(j["out"]) for j in jobs] + [proj.path("voice", "master.wav"), proj.path("voice", "timeline.json")]
    return [f for f in files if f.exists()]


def fingerprint(proj: store.Project, jobs: list[dict]) -> str:
    """Changes when a clip, the voice or an on-screen text changes: the video must then be rendered again.
    A spoken line edited without a new voice does not count: new captions over old audio would look finished."""
    h = hashlib.sha1()
    for f in _inputs(proj, jobs):
        h.update(f.name.encode())
        h.update(f.read_bytes())
    s = proj.script
    texts = [s.get("hook_title"), s.get("language"), [sc.get("on_screen") for sc in s["scenes"]]]
    h.update(json.dumps(texts, sort_keys=True, ensure_ascii=False).encode())
    return h.hexdigest()[:16]


def newer_inputs(proj: store.Project, jobs: list[dict]) -> bool:
    """For videos rendered before fingerprints existed."""
    final = proj.path("final.mp4").stat().st_mtime
    return any(f.stat().st_mtime > final for f in _inputs(proj, jobs))


def render(proj: store.Project) -> Path:
    """final.mp4 = primary-language captions burned in (TikTok / Reels).  final_clean.mp4 = no captions (YouTube + SRT files)."""
    base(proj)
    ass = proj.path("captions.ass")
    if not ass.exists():
        captions.build(proj)
    final = burn(proj, ass, proj.path("final.mp4"))
    burn(proj, None, proj.path("final_clean.mp4"))
    problems = verify(final)
    proj.mark("render", seconds=round(media.duration(final), 1), problems=problems, inputs=fingerprint(proj, visuals.plan_jobs(proj)))
    if problems:
        print("  ! render check:", "; ".join(problems))
    return final


def variant(proj: store.Project, lang: str) -> Path:
    """final_<lang>.mp4: same footage and voice, captions burned in `lang` (needs `saga subtitles` first)."""
    ass = proj.path("subtitles", f"{lang}.ass")
    if not ass.exists():
        raise SystemExit(f"No subtitles for '{lang}'. Run: saga subtitles {proj.id} --langs {lang}")
    return burn(proj, ass, proj.path(f"final_{lang}.mp4"))


def verify(path: Path) -> list[str]:
    """Fail loudly on anything the platforms would reject or that would hurt retention."""
    info = media.probe(path)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    d, problems = float(info["format"]["duration"]), []
    if not v or (int(v["width"]), int(v["height"])) != (1080, 1920):
        problems.append("pas en 1080x1920")
    if not a:
        problems.append("pas de piste audio")
    if d > 180:
        problems.append(f"{d:.0f} s : plus de 3 minutes (limite Shorts/Reels)")
    if d < 8:
        problems.append(f"seulement {d:.0f} s : trop court pour retenir")
    if path.stat().st_size > 280 * 1024 * 1024:
        problems.append("fichier de plus de 280 Mo")
    return problems


def first_cut(path: Path) -> float | None:
    """Time of the first change of shot (ffmpeg scene detection), None when there is none."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-an", "-vf", "select='gt(scene,0.3)',showinfo",
                        "-frames:v", "1", "-f", "null", "-"], capture_output=True, text=True)
    if p.returncode != 0:
        raise media.MediaError(f"détection des plans impossible : {p.stderr[-300:]}")
    m = re.search(r"pts_time:([\d.]+)", p.stderr)
    return float(m.group(1)) if m else None
