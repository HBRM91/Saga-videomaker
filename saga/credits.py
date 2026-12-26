"""Kling subscription credits: a small price table, pinned engine arguments and a cap per video.

Only models with a known price are listed. An unlisted model is refused: the MCP default (4.5 Preview, 30 s, 1080p)
could spend most of the balance in one call. Sources and dates: docs/PIPELINE_V2.md.
"""
from __future__ import annotations

from . import config

VIDEO_PER_S = {("kling-video-v3_0", "1080p"): 8, ("kling-video-v3_0", "720p"): 6}
IMAGE_EACH = {("kling-image-v3_0", "1k"): 1}
MIN_S, MAX_S = 3, 5      # one short action per shot


def kling() -> dict:
    return config.settings()["visuals"]["kling"]


def image_args() -> dict:
    c = kling()
    key = (c["image_model"], c["image_resolution"])
    if key not in IMAGE_EACH:
        raise SystemExit(f"No credit price for image model {key}: add it to saga/credits.py with its source first.")
    return {"tool": "text_to_image", "model": key[0], "arguments": {"img_resolution": key[1], "aspect_ratio": "9:16", "imageCount": "1"},
            "credits": IMAGE_EACH[key]}


def video_args(seconds: int) -> dict:
    c = kling()
    key = (c["video_model"], c["video_resolution"])
    if key not in VIDEO_PER_S:
        raise SystemExit(f"No credit price for video model {key}: add it to saga/credits.py with its source first.")
    if not MIN_S <= seconds <= MAX_S:
        raise SystemExit(f"A motion shot lasts {MIN_S}-{MAX_S} s (asked {seconds} s): shorten the line or use a still shot.")
    return {"tool": "image_to_video", "model": key[0],
            "arguments": {"duration": str(seconds), "resolution": key[1], "enable_audio": "false", "prefer_multi_shots": "false", "imageCount": "1"},
            "credits": VIDEO_PER_S[key] * seconds}


def check_cap(total: int, force: bool = False) -> None:
    cap = int(kling()["max_credits_per_video"])
    if total > cap and not force:
        raise SystemExit(f"{total} Kling credits planned exceeds the cap of {cap} per video: turn a motion shot into a still (or --force).")
