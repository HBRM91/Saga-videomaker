"""ffmpeg / ffprobe helpers shared by every stage."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path


class MediaError(RuntimeError):
    pass


def need_ffmpeg() -> None:
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise MediaError(f"{tool} not found. Install ffmpeg (apt install ffmpeg / brew install ffmpeg).")


def run(cmd: list[str], cwd: Path | None = None) -> None:
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        raise MediaError(f"{' '.join(cmd[:3])}... failed:\n{p.stderr[-1800:]}")


def probe(path: Path) -> dict:
    p = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise MediaError(f"ffprobe failed on {path}: {p.stderr[-300:]}")
    return json.loads(p.stdout)


def duration(path: Path) -> float:
    return float(probe(path)["format"]["duration"])


def video_info(path: Path) -> tuple[int, int, float]:
    v = next(s for s in probe(path)["streams"] if s["codec_type"] == "video")
    num, den = v.get("r_frame_rate", "30/1").split("/")
    return int(v["width"]), int(v["height"]), float(num) / max(float(den), 1)
