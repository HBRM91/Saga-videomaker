"""Configuration loading: .env, YAML files, repo paths."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(os.environ.get("SAGA_HOME") or Path(__file__).resolve().parent.parent)
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "output"
CACHE_DIR = DATA_DIR / "cache"
PROMPT_DIR = Path(__file__).resolve().parent / "prompts"


def load_env(path: Path | None = None) -> None:
    """Minimal .env loader (no extra dependency). Real environment variables win."""
    path = path or ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip().strip('"').strip("'")
        if v and not os.environ.get(k.strip()):
            os.environ[k.strip()] = v


def _merge(base: dict, over: dict) -> dict:
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = v
    return base


def _yaml(name: str) -> dict:
    p = CONFIG_DIR / name
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


@lru_cache(maxsize=None)
def brand() -> dict:
    return _yaml("brand.yaml")


@lru_cache(maxsize=None)
def series() -> dict:
    return _yaml("series.yaml")


@lru_cache(maxsize=None)
def seasonal() -> dict:
    return _yaml("seasonal.yaml")


@lru_cache(maxsize=None)
def platforms() -> dict:
    return _yaml("platforms.yaml")


@lru_cache(maxsize=None)
def settings() -> dict:
    s = _yaml("settings.yaml")
    prof = os.environ.get("SAGA_PROFILE")          # e.g. SAGA_PROFILE=kling -> config/profile_kling.yaml
    if prof:
        overlay = CONFIG_DIR / f"profile_{prof}.yaml"
        if not overlay.exists():
            raise SystemExit(f"Unknown profile '{prof}' (no {overlay.name})")
        _merge(s, yaml.safe_load(overlay.read_text(encoding="utf-8")) or {})
    if os.environ.get("SAGA_LLM"):  # quick override: SAGA_LLM=gemini
        s["llm"]["provider"] = os.environ["SAGA_LLM"]
    mock = os.environ.get("SAGA_MOCK", "").lower() in ("1", "true", "yes")
    if mock:  # free, offline, fake media: exercises the whole pipeline
        s["voice"]["provider"] = "mock"
        s["stt"]["provider"] = "none"
        s["visuals"]["avatar"]["provider"] = "mock"
        s["visuals"]["broll"]["provider"] = "mock"
    voice_only_guard(s)
    return s


def voice_only_guard(s: dict) -> None:
    """Rule (CLAUDE.md): ElevenLabs is used for voice only, never to make pictures or video."""
    for kind, cfg in (s.get("visuals") or {}).items():
        if not isinstance(cfg, dict):
            continue
        for key in [k for k in cfg if k.endswith("provider") or k.endswith("model")]:
            if "eleven" in str(cfg.get(key, "")).lower():
                raise SystemExit(f"visuals.{kind}.{key} = '{cfg[key]}': ElevenLabs is for voice only (see CLAUDE.md).")


def reset_caches() -> None:
    for f in (brand, series, seasonal, platforms, settings):
        f.cache_clear()


def env(name: str, required: bool = False) -> str:
    v = os.environ.get(name, "")
    if required and not v:
        raise RuntimeError(
            f"{name} is not set. Copy .env.example to .env and add your key "
            f"(or run with SAGA_MOCK=1 to test without any key)."
        )
    return v


def ensure_dirs() -> None:
    for d in (DATA_DIR, OUTPUT_DIR, CACHE_DIR):
        d.mkdir(parents=True, exist_ok=True)


load_env()
