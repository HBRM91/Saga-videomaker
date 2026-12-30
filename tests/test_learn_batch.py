import json

import pytest

from fakes import FakeLLM
from saga import cli, config, ideas, learn, llm, plan, script as scr, store


@pytest.fixture
def fake_llm():
    llm.set_client(FakeLLM())
    yield
    llm.set_client(None)


def test_analytics_csv_is_parsed_matched_and_summarised(fake_llm, tmp_path):
    proj = scr.write(ideas.pick(ideas.generate(n=1)[0]["id"]))
    csv_path = tmp_path / "tiktok.csv"
    csv_path.write_text(
        "Video title,Video views,Likes,Comments,Shares,Add to Favorites,Average watch time,Watched full video (%),New followers\n"
        "Test safran,\"1,200\",80,12,30,45,9.5,41.2,18\n"
        "Some unrelated video,150,4,0,1,0,3.1,12,0\n", encoding="utf-8")
    rows = learn.read_csv(csv_path)
    assert rows[0]["views"] == 1200 and rows[0]["saves"] == 45 and rows[0]["completion"] == 41.2
    res = learn.ingest(csv_path)
    assert res["stats"]["test_du_chef"]["videos"] == 1
    assert json.loads(ideas.LEARN_FILE().read_text(encoding="utf-8"))["analysis"]["summary"] == "s"


def test_batch_stops_for_review_then_produces_videos(fake_llm, capsys):
    plan.make_plan()
    cli.main(["batch"])                                   # policy 'always': scripts are written, nothing is produced
    assert all(p.script["approval"] == "pending" for p in store.Project.all()) and store.Project.all()
    assert not list(config.OUTPUT_DIR.glob("*/final.mp4"))
    cli.main(["approve", "--all"])
    cli.main(["batch"])
    assert list(config.OUTPUT_DIR.glob("*/final.mp4")) and list(config.OUTPUT_DIR.glob("*/post.md"))


def test_auto_approve_policy_only_for_low_risk_and_passed_factcheck(fake_llm):
    plan.make_plan()
    cli.main(["batch", "--auto-approve", "risky"])        # FakeLLM ideas are medium risk -> must NOT auto-approve
    assert all(p.script["approval"] == "pending" for p in store.Project.all())


def test_localize_keeps_structure_and_requires_new_approval(fake_llm):
    proj = scr.write(ideas.pick(ideas.generate(n=1)[0]["id"]), "ary")
    scr.approve(proj)

    class Loc(FakeLLM):
        def chat(self, model, system, user, **kw):
            if "adapt an APPROVED" in system:
                from fakes import SCRIPT
                import copy
                s = copy.deepcopy(SCRIPT)
                for sc in s["scenes"]:
                    sc["text"] = "Texte en français."
                return json.dumps({"TARGET_LANGUAGE": "fr", "SCRIPT": s}), []     # models sometimes echo the request wrapper
            return super().chat(model, system, user, **kw)

    llm.set_client(Loc())
    out = scr.localize(proj, "fr")
    assert out.script["language"] == "fr" and out.script["approval"] == "pending"
    assert [s["broll_prompt"] for s in out.script["scenes"]] == [s["broll_prompt"] for s in proj.script["scenes"]]
