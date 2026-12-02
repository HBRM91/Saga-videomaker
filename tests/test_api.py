import json

import pytest

from fakes import FakeResp
from saga import api


class FakeSession:
    def __init__(self, script):
        self.script, self.requests = list(script), []

    def request(self, method, url, **kw):
        self.requests.append((method, url, kw))
        return self.script.pop(0)


def test_video_job_flow_sends_audio_reference_and_does_not_leak_key_to_cdn():
    s = FakeSession([
        FakeResp(202, {"id": "job1", "polling_url": "https://openrouter.ai/api/v1/videos/job1", "status": "pending"}),
        FakeResp(200, {"status": "in_progress"}),
        FakeResp(200, {"status": "completed", "unsigned_urls": ["https://cdn.example.com/x.mp4"], "usage": {"cost": 0.3}}),
        FakeResp(200, content=b"MP4DATA"),
    ])
    o = api.OpenRouter(key="K", session=s)
    refs = [{"type": "audio_url", "audio_url": {"url": "data:audio/wav;base64,AAA"}}]
    out = o.video("heygen/avatar-iv", "talk", resolution="1080p", input_references=refs,
                  options={"heygen": {"motion_prompt": "m"}}, poll_every=0)
    assert out == b"MP4DATA" and o.ledger.total == 0.3
    body = s.requests[0][2]["json"]
    assert body["input_references"] == refs and body["provider"] == {"options": {"heygen": {"motion_prompt": "m"}}}
    assert body["aspect_ratio"] == "9:16" and "frame_images" not in body
    cdn = s.requests[-1]
    assert "Authorization" not in (cdn[2].get("headers") or {})      # signed CDN url must not get our key


def test_video_job_failure_raises():
    s = FakeSession([FakeResp(202, {"id": "j", "polling_url": "https://openrouter.ai/api/v1/videos/j"}),
                     FakeResp(200, {"status": "failed", "error": "moderation"})])
    with pytest.raises(api.ApiError, match="moderation"):
        api.OpenRouter(key="K", session=s).video("m", "p", poll_every=0)


def test_payment_required_is_reported_clearly():
    s = FakeSession([FakeResp(402, {"error": {"message": "requires at least $0.50 in balance"}})])
    with pytest.raises(api.ApiError) as e:
        api.OpenRouter(key="K", session=s).stt("elevenlabs/scribe-v2", b"x")
    assert e.value.status == 402 and "$0.50" in str(e.value)


def test_stt_words_are_normalised():
    s = FakeSession([FakeResp(200, {"words": [{"word": "واش", "start": 0.1, "end": 0.3},
                                              {"text": " ", "type": "spacing", "start": 0.3, "end": 0.31}], "usage": {"cost": 0.001}})])
    assert api.OpenRouter(key="K", session=s).stt("m", b"x") == [{"text": "واش", "start": 0.1, "end": 0.3}]


def test_retry_on_429_then_success(monkeypatch):
    monkeypatch.setattr(api.time, "sleep", lambda *_: None)
    s = FakeSession([FakeResp(429, {"error": "slow down"}), FakeResp(200, {"choices": [{"message": {"content": "ok"}}], "usage": {"cost": 0.01}})])
    text, _ = api.OpenRouter(key="K", session=s).chat("m", "sys", "u")
    assert text == "ok" and len(s.requests) == 2
