"""Rule: ElevenLabs is used for voice only (CLAUDE.md, 26 Dec 2026)."""
from pathlib import Path

import pytest
import yaml

from saga import api, config

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("visuals", [
    {"broll": {"provider": "elevenlabs"}},
    {"avatar": {"provider": "external", "model": "elevenlabs/heygen-avatar6-turbo"}},
])
def test_guard_refuses_elevenlabs_visuals(visuals):
    with pytest.raises(SystemExit, match="voice only"):
        config.voice_only_guard({"visuals": visuals})


def test_every_profile_respects_the_rule():
    for f in (ROOT / "config").glob("profile_*.yaml"):
        config.voice_only_guard(yaml.safe_load(f.read_text(encoding="utf-8")) or {})
    config.voice_only_guard(yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8")))


def test_elevenlabs_client_only_speaks_and_transcribes():
    public = {n for n, v in vars(api.ElevenLabs).items() if callable(v) and not n.startswith("_")}
    assert public <= {"tts", "stt"}, public


def test_skills_never_call_elevenlabs_picture_tools():
    banned = ("creative_generate_video", "creative_generate_image", "creative_edit_image", "creative_run_flow_nodes")
    for f in (ROOT / ".claude" / "skills").rglob("*.md"):
        text = f.read_text(encoding="utf-8")
        assert not [b for b in banned if b in text], f
