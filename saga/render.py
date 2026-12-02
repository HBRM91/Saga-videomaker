"""Final assembly with ffmpeg: clips -> 1080x1920 segments -> concat -> voice + music mix -> captions -> final.mp4"""
from __future__ import annotations

import random
import shutil
from pathlib import Path

from . import captions, config, media, store, visuals


def _fonts_arg() -> str:
    d = (config.ROOT / "assets" / "fonts").resolve().as_posix()
    return d.replace(":", r"\:")


def _segment(src: Path, off: float, length: float, out: Path, fps: int, w: int, h: int, crf: int) -> None:
    """Cut `length` seconds starting at `off`, fill 9:16, constant fps. Short clips are slowed (<=1.4x) then frozen."""
    avail = max(media.duration(src) - off, 0.1)
    vf = [f"scale={w}:{h}:force_original_aspect_ratio=increase", f"crop={w}:{h}"]
    if avail < length:
        f = min(length / avail, 1.4)
        vf.append(f"setpts={f:.4f}*PTS")
        if avail * f < length:
            vf.append(f"tpad=stop_mode=clone:stop_duration={length - avail * f + 0.1:.3f}")
    vf += [f"fps={fps}", "setsar=1", "format=yuv420p"]
    media.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{off:.3f}", "-i", str(src), "-t", f"{length:.3f}",
               "-vf", ",".join(vf), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
               "-g", str(fps * 2), "-pix_fmt", "yuv420p", str(out)])


def _music() -> Path | None:
    d = config.ROOT / config.settings()["render"]["music_dir"]
    tracks = [p for p in sorted(d.glob("*")) if p.suffix.lower() in (".mp3", ".wav", ".m4a", ".ogg")] if d.exists() else []
    return random.Random(len(tracks)).choice(tracks) if tracks else None


def _mix_audio(master: Path, total: float, out: Path) -> None:
    rn = config.settings()["render"]
    music = _music()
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


def render(proj: store.Project) -> Path:
    media.need_ffmpeg()
    rn = config.settings()["render"]
    W, H, FPS, CRF = rn["width"], rn["height"], rn["fps"], rn["crf"]
    tl = store.read_json(proj.path("voice", "timeline.json"))
    jobs = visuals.plan_jobs(proj)
    _done, pending = visuals.status(proj, jobs)
    if pending:
        raise SystemExit("Clips still missing: " + ", ".join(j["id"] for j in pending) +
                         "\n  -> run `saga clips` (autonomous engines) or the Kling fulfil skill for 'external' jobs.")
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
    (work / "list.txt").write_text("".join(f"file '{s.name}'\n" for s in segs))
    media.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(work / "list.txt"), "-c", "copy", str(work / "video.mp4")])

    # caption-free frame for the cover (package.py adds the hook title)
    media.run(["ffmpeg", "-y", "-v", "error", "-ss", "1.0", "-i", str(work / "video.mp4"), "-frames:v", "1", "-q:v", "2", str(proj.path("cover_base.jpg"))])
    total = media.duration(work / "video.mp4")
    _mix_audio(proj.path("voice", "master.wav"), total, work / "audio.m4a")

    ass = proj.path("captions.ass")
    if not ass.exists():
        captions.build(proj)
    final = proj.path("final.mp4")
    vf = f"ass={ass.name}:fontsdir={_fonts_arg()}"
    media.run(["ffmpeg", "-y", "-v", "error", "-i", str(work / "video.mp4"), "-i", str(work / "audio.m4a"),
               "-vf", vf, "-c:v", "libx264", "-preset", "medium", "-crf", str(CRF), "-profile:v", "high",
               "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "copy", "-movflags", "+faststart", "-shortest", str(final)],
              cwd=proj.dir)
    shutil.rmtree(work, ignore_errors=True)
    problems = verify(final)
    proj.mark("render", seconds=round(media.duration(final), 1), problems=problems)
    if problems:
        print("  ! render check:", "; ".join(problems))
    return final


def verify(path: Path) -> list[str]:
    """Fail loudly on anything the platforms would reject or that would hurt retention."""
    info = media.probe(path)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    d, problems = float(info["format"]["duration"]), []
    if not v or (int(v["width"]), int(v["height"])) != (1080, 1920):
        problems.append("not 1080x1920")
    if not a:
        problems.append("no audio track")
    if d > 180:
        problems.append(f"{d:.0f}s is over 3 minutes (Shorts/Reels limit)")
    if d < 8:
        problems.append(f"only {d:.0f}s: too short to build retention")
    if path.stat().st_size > 280 * 1024 * 1024:
        problems.append("file over 280 MB")
    return problems
