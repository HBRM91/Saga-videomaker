"""LLM access: pick provider/model per task, load editable prompts, parse JSON robustly."""
from __future__ import annotations

import json
import re
from typing import Any

from . import api, config

class NeedsSession(RuntimeError):
    """Raised in session mode: this text step is written by Claude in the Claude Code session (no API call, no external credit)."""


_LEDGER = api.Ledger()
_client_override = None   # tests inject a fake client


def ledger() -> api.Ledger:
    return _LEDGER


def set_client(client) -> None:
    global _client_override
    _client_override = client


def _client():
    if _client_override is not None:
        return _client_override
    prov = config.settings()["llm"]["provider"]
    if prov == "session":
        raise NeedsSession("text step: written by Claude in the session (llm.provider: session). See .claude/skills/saga-session/SKILL.md")
    if prov == "gemini":
        return api.Gemini(ledger=_LEDGER)
    return api.OpenRouter(ledger=_LEDGER)


def model_for(task: str) -> str:
    cfg = config.settings()["llm"]
    key = "gemini_models" if cfg["provider"] == "gemini" else "models"
    return cfg[key][task]       # (unused in session mode)


def prompt(name: str, **vars: Any) -> str:
    """Load saga/prompts/<name>.md and fill {{placeholders}}."""
    text = (config.PROMPT_DIR / f"{name}.md").read_text(encoding="utf-8")
    for k, v in vars.items():
        if not isinstance(v, str):
            v = json.dumps(v, ensure_ascii=False, indent=1)
        text = text.replace("{{" + k + "}}", v)
    left = re.findall(r"\{\{(\w+)\}\}", text)
    if left:
        raise KeyError(f"prompt {name}: unfilled placeholders {left}")
    return text


def extract_json(text: str) -> Any:
    """Pull the first JSON object/array out of an LLM reply (handles ``` fences and chatter)."""
    t = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if fence:
        t = fence.group(1).strip()
    # try the bracket type that appears FIRST (an array of objects must not be mistaken for its first object)
    order = sorted((("{", "}"), ("[", "]")), key=lambda p: (t.find(p[0]) if t.find(p[0]) != -1 else 10 ** 9))
    for opener, closer in order:
        i, j = t.find(opener), t.rfind(closer)
        if i != -1 and j > i:
            try:
                return json.loads(t[i:j + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError("no valid JSON found in model reply: " + text[:200])


def ask_json(task: str, system: str, user: str, *, web: bool = False, max_tokens: int = 8000) -> tuple[Any, list[dict]]:
    """One call, one automatic repair attempt if the reply is not valid JSON."""
    c = _client()
    model = model_for(task)
    text, cites = c.chat(model, system, user, web=web, max_tokens=max_tokens)
    try:
        return extract_json(text), cites
    except ValueError:
        fix, cites2 = c.chat(model, "You repair broken JSON. Output ONLY valid JSON, nothing else.",
                             "Fix this so it is valid JSON, keep all content:\n" + text, max_tokens=max_tokens)
        return extract_json(fix), cites or cites2


def brand_context() -> str:
    """Compact brand brief injected into every creative prompt."""
    b = config.brand()
    return json.dumps({k: b[k] for k in ("persona", "audience", "language", "guardrails")},
                      ensure_ascii=False, indent=1)
