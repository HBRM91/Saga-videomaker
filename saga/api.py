"""Thin, dependency-light clients for every external service.

OpenRouter is the default and needs ONE key for: LLM, TTS, speech-to-text, avatar video, b-roll video.
Gemini (native API) and ElevenLabs (direct) are optional alternatives.
All clients accept an injectable `session` so tests can fake the network.
"""
from __future__ import annotations

import base64
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable

import requests

from . import config

OPENROUTER = "https://openrouter.ai/api/v1"
GEMINI = "https://generativelanguage.googleapis.com/v1beta"
ELEVEN = "https://api.elevenlabs.io/v1"


class ApiError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(f"HTTP {status}: {message}")
        self.status = status


@dataclass
class Ledger:
    """Tracks what a run costs so `saga make` can show it and enforce the budget."""
    items: list[dict] = field(default_factory=list)

    def add(self, kind: str, usd: float | None, note: str = "") -> None:
        self.items.append({"kind": kind, "usd": round(float(usd or 0.0), 4), "note": note})

    @property
    def total(self) -> float:
        return round(sum(i["usd"] for i in self.items), 4)


def _request(session, method: str, url: str, *, retries: int = 3, timeout: int = 180, **kw):
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            r = session.request(method, url, timeout=timeout, **kw)
        except requests.RequestException as e:  # network blip
            last = e
            time.sleep(min(2 ** attempt, 10))
            continue
        if r.status_code in (429, 500, 502, 503, 504) and attempt < retries:
            time.sleep(min(2 ** attempt * 2, 20))
            continue
        if r.status_code >= 400:
            try:
                msg = r.json().get("error", r.text)
                msg = msg.get("message", msg) if isinstance(msg, dict) else msg
            except Exception:
                msg = r.text[:300]
            raise ApiError(r.status_code, str(msg)[:400])
        return r
    raise ApiError(0, f"network error: {last}")


# --------------------------------------------------------------------------- OpenRouter
class OpenRouter:
    def __init__(self, key: str | None = None, session=None, ledger: Ledger | None = None):
        self.key = key if key is not None else config.env("OPENROUTER_API_KEY", required=True)
        self.s = session or requests.Session()
        self.ledger = ledger or Ledger()

    @property
    def _h(self) -> dict:
        return {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json",
                "X-Title": "Saga Videomaker"}

    # ---- text
    def chat(self, model: str, system: str, user: str, *, max_tokens: int = 6000,
             web: bool = False, temperature: float | None = None) -> tuple[str, list[dict]]:
        body: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "max_tokens": max_tokens,
            "usage": {"include": True},
        }
        if temperature is not None:
            body["temperature"] = temperature
        if web:
            body["plugins"] = [{"id": "web", "max_results": 5}]
        r = _request(self.s, "POST", f"{OPENROUTER}/chat/completions", headers=self._h, json=body, timeout=300)
        j = r.json()
        msg = j["choices"][0]["message"]
        self.ledger.add("llm", (j.get("usage") or {}).get("cost"), model)
        cites = [a.get("url_citation", {}) for a in (msg.get("annotations") or []) if a.get("type") == "url_citation"]
        return msg.get("content") or "", cites

    # ---- speech
    def tts(self, model: str, voice: str, text: str, speed: float = 1.0) -> bytes:
        body: dict[str, Any] = {"model": model, "input": text, "voice": voice, "response_format": "mp3"}
        if speed and abs(speed - 1.0) > 1e-6:
            body["speed"] = speed
        r = _request(self.s, "POST", f"{OPENROUTER}/audio/speech", headers=self._h, json=body, timeout=300)
        self.ledger.add("tts", None, f"{model}:{len(text)} chars")
        return r.content

    def stt(self, model: str, audio: bytes, language: str | None = None, fmt: str = "mp3") -> list[dict]:
        body: dict[str, Any] = {
            "model": model,
            "input_audio": {"data": base64.b64encode(audio).decode(), "format": fmt},
        }
        if language:
            body["language"] = language
        r = _request(self.s, "POST", f"{OPENROUTER}/audio/transcriptions", headers=self._h, json=body, timeout=300)
        j = r.json()
        self.ledger.add("stt", (j.get("usage") or {}).get("cost"), model)
        out = []
        for w in j.get("words") or []:
            txt = w.get("word") or w.get("text") or ""
            if txt.strip() and w.get("type", "word") == "word":
                out.append({"text": txt.strip(), "start": float(w["start"]), "end": float(w["end"])})
        return out

    # ---- video (avatar + b-roll share the same async API)
    def video(self, model: str, prompt: str, *, duration: int | None = None, resolution: str | None = None,
              aspect_ratio: str | None = "9:16", frame_images: list[dict] | None = None,
              input_references: list[dict] | None = None, generate_audio: bool | None = None,
              options: dict | None = None, poll_every: float = 15, timeout: float = 900,
              on_status: Callable[[str], None] | None = None) -> bytes:
        body: dict[str, Any] = {"model": model, "prompt": prompt}
        for k, v in (("duration", duration), ("resolution", resolution), ("aspect_ratio", aspect_ratio),
                     ("frame_images", frame_images), ("input_references", input_references),
                     ("generate_audio", generate_audio)):
            if v is not None:
                body[k] = v
        if options:
            body["provider"] = {"options": options}
        r = _request(self.s, "POST", f"{OPENROUTER}/videos", headers=self._h, json=body)
        job = r.json()
        polling_url = job.get("polling_url") or f"{OPENROUTER}/videos/{job['id']}"
        t0 = time.time()
        while True:
            st = _request(self.s, "GET", polling_url, headers=self._h).json()
            status = st.get("status")
            if on_status:
                on_status(status)
            if status == "completed":
                self.ledger.add("video", (st.get("usage") or {}).get("cost"), model)
                url = (st.get("unsigned_urls") or [None])[0] or f"{OPENROUTER}/videos/{job['id']}/content"
                if not url.startswith(OPENROUTER):  # signed CDN urls must NOT receive our key
                    return _request(self.s, "GET", url).content
                return _request(self.s, "GET", url, headers=self._h, timeout=600).content
            if status in ("failed", "cancelled", "expired"):
                raise ApiError(0, f"video job {status}: {st.get('error') or st.get('status_detail') or ''}")
            if time.time() - t0 > timeout:
                raise ApiError(0, f"video job timed out after {int(timeout)}s (job {job['id']})")
            time.sleep(poll_every)

    def video_prices(self) -> dict[str, dict]:
        """Public price list, used for cost estimates before spending anything."""
        r = _request(self.s, "GET", f"{OPENROUTER}/videos/models", timeout=30)
        return {m["id"]: m for m in r.json().get("data", [])}


# --------------------------------------------------------------------------- Gemini (native)
class Gemini:
    def __init__(self, key: str | None = None, session=None, ledger: Ledger | None = None):
        self.key = key if key is not None else config.env("GEMINI_API_KEY", required=True)
        self.s = session or requests.Session()
        self.ledger = ledger or Ledger()

    @property
    def _h(self) -> dict:
        return {"x-goog-api-key": self.key, "Content-Type": "application/json"}

    def chat(self, model: str, system: str, user: str, *, max_tokens: int = 8000, web: bool = False,
             temperature: float | None = None) -> tuple[str, list[dict]]:
        body: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"maxOutputTokens": max_tokens},
        }
        if temperature is not None:
            body["generationConfig"]["temperature"] = temperature
        if web:
            body["tools"] = [{"google_search": {}}]
        r = _request(self.s, "POST", f"{GEMINI}/models/{model}:generateContent", headers=self._h, json=body, timeout=300)
        j = r.json()
        cand = j["candidates"][0]
        text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []))
        cites = []
        for ch in (cand.get("groundingMetadata") or {}).get("groundingChunks", []):
            w = ch.get("web") or {}
            if w.get("uri"):
                cites.append({"url": w["uri"], "title": w.get("title", "")})
        self.ledger.add("llm", None, model)
        return text, cites

    def music(self, prompt: str, model: str = "lyria-3-clip-preview") -> bytes:
        """~30 s instrumental clip (mp3 bytes) from Google Lyria: original music, no licence to track."""
        body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseModalities": ["AUDIO"]}}
        r = _request(self.s, "POST", f"{GEMINI}/models/{model}:generateContent", headers=self._h, json=body, timeout=300)
        for part in r.json()["candidates"][0]["content"]["parts"]:
            if "inlineData" in part:
                self.ledger.add("music", None, model)
                return base64.b64decode(part["inlineData"]["data"])
        raise ApiError(0, "Lyria returned no audio")

    def tts(self, model: str, voice: str, text: str) -> bytes:
        """Returns a WAV (24 kHz mono PCM16) as bytes."""
        import io
        import wave
        body = {"contents": [{"parts": [{"text": text}]}],
                "generationConfig": {"responseModalities": ["AUDIO"],
                                     "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
        r = _request(self.s, "POST", f"{GEMINI}/models/{model}:generateContent", headers=self._h, json=body, timeout=300)
        pcm = base64.b64decode(r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
        self.ledger.add("tts", None, model)
        return buf.getvalue()


# --------------------------------------------------------------------------- ElevenLabs (direct)
class ElevenLabs:
    """Use this when you want a cloned / designed signature voice (OpenRouter only has stock voices)."""

    def __init__(self, key: str | None = None, session=None, ledger: Ledger | None = None):
        self.key = key if key is not None else config.env("ELEVENLABS_API_KEY", required=True)
        self.s = session or requests.Session()
        self.ledger = ledger or Ledger()

    def tts(self, voice_id: str, text: str, model_id: str = "eleven_v3", language_code: str | None = None) -> bytes:
        body: dict[str, Any] = {"text": text, "model_id": model_id}
        if language_code and model_id != "eleven_v3":
            body["language_code"] = language_code
        r = _request(self.s, "POST", f"{ELEVEN}/text-to-speech/{voice_id}?output_format=mp3_44100_128",
                     headers={"xi-api-key": self.key, "Content-Type": "application/json"}, json=body, timeout=300)
        self.ledger.add("tts", None, f"elevenlabs:{model_id}:{len(text)} chars")
        return r.content

    def stt(self, audio: bytes, language: str | None = None) -> list[dict]:
        data = {"model_id": "scribe_v1", "tag_audio_events": "false"}
        if language:
            data["language_code"] = language
        r = _request(self.s, "POST", f"{ELEVEN}/speech-to-text", headers={"xi-api-key": self.key},
                     data=data, files={"file": ("voice.mp3", audio, "audio/mpeg")}, timeout=300)
        self.ledger.add("stt", None, "scribe_v1")
        return [{"text": w["text"].strip(), "start": float(w["start"]), "end": float(w["end"])}
                for w in r.json().get("words", []) if w.get("type") == "word" and w["text"].strip()]
