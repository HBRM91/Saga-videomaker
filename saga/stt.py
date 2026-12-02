"""Speech-to-text with word timestamps (cached by audio hash)."""
from __future__ import annotations

import hashlib

from . import api, config, store

LANG3 = {"ar": "ara", "fr": "fra", "en": "eng"}
LANG2 = {"ary": "ar", "fr": "fr", "en": "en", "ar": "ar"}


def transcribe(audio: bytes, language: str, ledger: api.Ledger | None = None, fmt: str = "mp3") -> list[dict]:
    """[{text,start,end}]. Returns [] when stt.provider is 'none'."""
    cfg = config.settings()["stt"]
    if cfg["provider"] == "none":
        return []
    ledger = ledger or api.Ledger()
    key = hashlib.sha1(audio + cfg["provider"].encode() + cfg.get("model", "").encode() + language.encode()).hexdigest()
    cp = config.CACHE_DIR / "stt" / f"{key}.json"
    if cp.exists():
        return store.read_json(cp)
    lang = LANG2.get(language)
    if cfg["provider"] == "openrouter":
        words = api.OpenRouter(ledger=ledger).stt(cfg["model"], audio, lang, fmt)
    elif cfg["provider"] == "elevenlabs":
        words = api.ElevenLabs(ledger=ledger).stt(audio, LANG3.get(lang))
    else:
        raise SystemExit(f"Unknown stt provider '{cfg['provider']}'")
    store.write_json(cp, words)
    return words
