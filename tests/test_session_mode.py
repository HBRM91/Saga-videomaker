"""Session mode: Claude (in the Claude Code session) writes the text steps, the CLI only imports/validates/renders. No LLM client is set."""
import copy
import json

import pytest

from fakes import SCRIPT
from saga import captions, config, llm, package, pipeline, script as scr, store


@pytest.fixture(autouse=True)
def session_mode():
    llm.set_client(None)
    old = config.settings()["llm"]["provider"]
    config.settings()["llm"]["provider"] = "session"
    yield
    config.settings()["llm"]["provider"] = old


def test_llm_calls_raise_needs_session():
    with pytest.raises(llm.NeedsSession):
        llm.ask_json("script", "sys", "user")


def test_import_script_validates_and_creates_pending_project():
    data = copy.deepcopy(SCRIPT)
    data["factcheck"] = {"verdict": "pass", "claims": [], "sources": ["https://example.org"], "issues": []}
    proj = scr.import_script(data)
    assert proj.script["approval"] == "pending"
    assert proj.path("review.md").exists()
    bad = copy.deepcopy(SCRIPT)
    del bad["scenes"]
    with pytest.raises(SystemExit):
        scr.import_script(bad)


def test_import_script_blocks_when_factcheck_blocks():
    data = copy.deepcopy(SCRIPT)
    data["factcheck"] = {"verdict": "block", "claims": [], "sources": [], "issues": ["x"]}
    assert scr.import_script(data).script["approval"] == "blocked"


def test_make_waits_for_claude_text_then_finishes_with_imported_copy():
    data = copy.deepcopy(SCRIPT)
    data["factcheck"] = {"verdict": "pass", "claims": [], "sources": [], "issues": []}
    proj = scr.import_script(data)
    scr.approve(proj)
    assert pipeline.make(proj) == "waiting-text"          # video rendered, copy + translations still to be written
    assert proj.path("final.mp4").exists()
    store.write_json(proj.path("post_copy.json"), {
        "tiktok": {"caption": "c", "hashtags": ["#a"], "pinned_comment": "p"},
        "instagram": {"caption": "c", "hashtags": ["#a"], "alt_text": "alt"},
        "youtube": {"title": "t", "description": "d #Shorts", "tags": ["t"]},
        "cover_text": {"fr": "x", "ary": "y"}})
    sub = proj.path("subtitles")
    sub.mkdir(exist_ok=True)
    n = len(proj.script["scenes"])
    tr = {lang: {"hook_title": f"[{lang}]", "scenes": [{"text": f"[{lang}] mot", "on_screen": ""}] * n} for lang in ("fr", "en")}
    store.write_json(sub / "translations.json", tr)
    assert pipeline.make(proj) == "done"
    assert (sub / "fr.srt").exists() and proj.path("post.md").exists()


def test_lint_warns_on_vague_or_multi_shot_broll_prompt():
    sc = copy.deepcopy(SCRIPT)
    sc["scenes"][1]["broll_prompt"] = "a glass"
    _err, warn = scr.lint(sc)
    assert any("vague" in w for w in warn)
    sc["scenes"][1]["broll_prompt"] = ("Close-up of a glass of cold water with two saffron threads, then cut to the water slowly "
                                      "turning golden in soft daylight, static camera")
    _err, warn = scr.lint(sc)
    assert any("more than one shot" in w for w in warn)
