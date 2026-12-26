"""End-to-end with mock media + fake LLM: idea -> script -> approval -> voice -> clips -> captions -> render -> post pack."""
import json

import pytest

from fakes import FakeLLM
from saga import config, ideas, llm, media, pipeline, plan, render, script as scr, store


@pytest.fixture
def fake_llm():
    f = FakeLLM()
    llm.set_client(f)
    yield f
    llm.set_client(None)


def test_full_pipeline_produces_a_valid_post_ready_video(fake_llm):
    new = ideas.generate(n=3)
    assert new and new[0]["id"].startswith("i-")
    proj = scr.write(ideas.pick(new[0]["id"]))
    assert proj.script["approval"] == "pending"
    assert proj.path("review.md").read_text(encoding="utf-8").count("[avatar") >= 2
    with pytest.raises(SystemExit):                       # must not render before approval
        pipeline.make(proj)
    scr.approve(proj)
    assert pipeline.make(proj) == "done"
    final = proj.path("final.mp4")
    assert render.verify(final) == [] or all("trop court" in p for p in render.verify(final))
    info = media.probe(final)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert (v["width"], v["height"]) == (1080, 1920)
    assert any(s["codec_type"] == "audio" for s in info["streams"])
    post = json.loads(proj.path("post.json").read_text(encoding="utf-8"))
    assert post["ai_disclosure_required"] and "tiktok" in post["ai_disclosure_steps"]
    assert proj.path("cover.jpg").exists() and proj.path("post.md").exists()


def test_rerun_uses_cache_and_external_engine_waits(fake_llm):
    proj = scr.write(ideas.pick(ideas.generate(n=1)[0]["id"]))
    scr.approve(proj, legacy_broll=True)                  # buying b-roll without shot specs is now an explicit choice
    config.settings()["visuals"]["broll"]["provider"] = "external"
    try:
        assert pipeline.make(proj) == "waiting"           # b-roll needs Kling via Claude Code
        pend = json.loads(proj.path("jobs.json").read_text(encoding="utf-8"))["pending"]
        assert pend and all(j["kind"] == "broll" for j in pend)
        # simulate the Kling fulfil skill dropping the files in place
        import shutil
        mock = next((config.CACHE_DIR / "clips").glob("*.mp4"))
        for j in pend:
            (proj.dir / "clips").mkdir(exist_ok=True)
            shutil.copy(mock, proj.path(j["out"]))
        assert pipeline.make(proj) == "done"
    finally:
        config.settings()["visuals"]["broll"]["provider"] = "mock"


def test_budget_guard_blocks_expensive_runs(fake_llm):
    proj = scr.write(ideas.pick(ideas.generate(n=1)[0]["id"]))
    scr.approve(proj)
    cfg = config.settings()
    cfg["visuals"]["avatar"]["provider"] = cfg["visuals"]["broll"]["provider"] = "openrouter"
    cfg["budget"]["max_usd_per_video"] = 0.01
    try:
        with pytest.raises(SystemExit, match="exceeds budget"):
            pipeline.make(proj)
    finally:
        cfg["visuals"]["avatar"]["provider"] = cfg["visuals"]["broll"]["provider"] = "mock"
        cfg["budget"]["max_usd_per_video"] = 3.0


def test_weekly_plan_picks_one_idea_per_slot(fake_llm):
    p = plan.make_plan()
    assert p and all(e["series"] for e in p)
