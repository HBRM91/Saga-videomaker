"""Statistiques Instagram Insights : enregistrées même en mode session, colonnes FR/EN, ratios par reel contre la médiane du compte."""
import json
import pathlib
import shutil
import subprocess

import pytest

from fakes import FakeLLM
from saga import config, ideas, learn, llm, store

ROOT = pathlib.Path(__file__).resolve().parent.parent

EN = ("Description,Views,Reach,Non-follower share,Skip rate,3-second view rate,Average watch time,Duration,"
      "Likes,Comments,Shares,Saves,Follows\n")


@pytest.fixture(autouse=True)
def session_mode():
    llm.set_client(None)
    old = config.settings()["llm"]["provider"]
    config.settings()["llm"]["provider"] = "session"
    yield
    llm.set_client(None)
    config.settings()["llm"]["provider"] = old


def _csv(tmp_path, text, name="insights.csv"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def _reels(n):
    """n reels : envois/portée = 1 %, 2 %, ... ; j'aime/portée = 10 % ; visionnage/durée = 50 %."""
    return EN + "".join(f"Reel {i},2000,1000,60%,30%,55%,0:10,20,100,5,{10 * i},3,2\n" for i in range(1, n + 1))


def test_statistics_are_saved_in_session_mode(tmp_path):
    store.write_json(ideas.LEARN_FILE(), {"analysis": {"summary": "ancienne"}})
    res = learn.ingest(_csv(tmp_path, _reels(2)))
    saved = json.loads(ideas.LEARN_FILE().read_text(encoding="utf-8"))
    assert saved["videos_analysed"] == 2 and saved["stats"] and len(saved["reels"]) == 2
    assert saved["analysis"] == {"summary": "ancienne"}          # the previous learnings are not wiped
    assert "session" in res["analysis"]["note"]                  # French note instead of a failure


def test_statistics_stay_saved_when_a_paid_analysis_fails(tmp_path):
    class Broken(FakeLLM):
        def chat(self, *a, **kw):
            raise RuntimeError("HTTP 402")

    llm.set_client(Broken())
    with pytest.raises(RuntimeError):
        learn.ingest(_csv(tmp_path, _reels(1)))
    assert json.loads(ideas.LEARN_FILE().read_text(encoding="utf-8"))["videos_analysed"] == 1


def test_english_insights_columns(tmp_path):
    row = learn.read_csv(_csv(tmp_path, EN + 'Safran,"1,200","1,000",61.5%,32%,54%,9.5s,0:20,80,12,30,45,18\n'))[0]
    assert row["title"] == "Safran" and row["views"] == 1200 and row["reach"] == 1000
    assert row["nonfollower"] == 61.5 and row["skip_rate"] == 32 and row["view_3s"] == 54
    assert row["avg_watch"] == 9.5 and row["duration"] == 20
    assert row["shares"] == 30 and row["saves"] == 45 and row["followers"] == 18


def test_publish_time_wins_over_the_lifetime_date_column_and_small_decimals_stay_decimals(tmp_path):
    row = learn.read_csv(_csv(tmp_path, 'Publish time,Date,Views,Skip rate\n12/20/2026,Lifetime,10,"0,125"\n'))[0]
    assert row["date"] == "12/20/2026" and row["skip_rate"] == 0.125


def test_french_insights_columns(tmp_path):
    text = ("Légende;Vues;Portée;Part de non-abonnés;Taux de passage;Taux de vues de 3 secondes;Temps de visionnage moyen;"
            "Durée;J’aime;Commentaires;Envois;Enregistrements;Abonnements\n"
            "Safran;1 200;1 000;61,5 %;32 %;54 %;9,5 s;20 s;80;12;30;45;18\n")
    row = learn.read_csv(_csv(tmp_path, text))[0]
    assert row["title"] == "Safran" and row["views"] == 1200 and row["reach"] == 1000
    assert row["nonfollower"] == 61.5 and row["skip_rate"] == 32 and row["view_3s"] == 54
    assert row["avg_watch"] == 9.5 and row["duration"] == 20
    assert row["likes"] == 80 and row["comments"] == 12 and row["shares"] == 30 and row["saves"] == 45
    assert row["followers"] == 18


def test_under_eight_reels_is_not_enough_data(tmp_path):
    res = learn.ingest(_csv(tmp_path, _reels(7)))
    assert res["enough"] is False and res["min_posts"] == 8 and res["medians"] == {}
    assert "Pas assez de données" in res["note"]
    reel = res["reels"][0]
    assert reel["sends_per_reach"] == 0.01 and reel["likes_per_reach"] == 0.1 and reel["watch_ratio"] == 0.5
    assert reel["vs_median"] == {}


def test_eight_reels_are_compared_with_the_account_median(tmp_path):
    res = learn.ingest(_csv(tmp_path, _reels(9)))
    assert res["enough"] is True and res["medians"]["sends_per_reach"] == 0.05
    low, mid, high = res["reels"][0], res["reels"][4], res["reels"][8]
    assert low["vs_median"]["sends_per_reach"] == "en dessous"
    assert mid["vs_median"]["sends_per_reach"] == "dans la médiane"
    assert high["vs_median"]["sends_per_reach"] == "au-dessus"
    assert high["follows"] == 2 and high["reach"] == 1000 and high["skip_rate"] == 30


def test_missing_columns_give_no_ratio_instead_of_zero(tmp_path):
    res = learn.ingest(_csv(tmp_path, "Title,Views\n" + "".join(f"R{i},100\n" for i in range(9))))
    reel = res["reels"][0]
    assert reel["sends_per_reach"] is None and reel["likes_per_reach"] is None and reel["watch_ratio"] is None
    assert res["medians"] == {} and reel["vs_median"] == {}


def test_reels_recorded_without_ai_label_are_listed(tmp_path):
    res = learn.ingest(_csv(tmp_path, "Title,Views,Étiquette IA\nUn,10,Non\nDeux,10,Oui\nTrois,10,\n"))
    assert res["no_ai_label"] == ["Un"] and res["analysis"]["sans_mention_ia"] == ["Un"]
    assert learn.ingest(_csv(tmp_path, "Title,Views\nUn,10\n"))["no_ai_label"] == []   # no such field: nothing is claimed


def test_project_record_without_ai_label_is_listed(tmp_path):
    proj = store.Project.create("Safran")
    proj.save_script({"title": "Test safran", "series": "test_du_chef", "language": "ary", "scenes": [{"text": "x"}]})
    store.write_json(proj.path("post.json"), {"ai_label": False})
    assert learn.ingest(_csv(tmp_path, "Title,Views\nTest safran,10\n"))["no_ai_label"] == ["Test safran"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_studio_statistics_tab_keeps_reach():
    js = ("const AL=require('./docs/bank/site/analytics-logic.js');"
          "const r=AL.toPosts(AL.parseCSV('Description;Vues;Portée\\nA;1000;800\\nB;10;\\n'));"
          "console.log(JSON.stringify(r.posts.map(p=>p.reach)));")
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=ROOT, check=True)
    assert json.loads(out.stdout) == [800, None]


def test_a_publication_recorded_without_ai_label_is_listed():
    """`saga published` writes publish.json: `saga learn` must read the answer given there."""
    from saga import package

    def project(title, mode, label):
        proj = store.Project.create(title)
        proj.save_script({"title": title, "series": "test_du_chef", "language": "ary",
                          "scenes": [{"text": title, "shot": {"mode": mode}}]})
        package.publish(proj, "https://www.instagram.com/reel/x", label, f"{title} : légende publiée en entier #épices")

    project("Curcuma sans étiquette", "still", False)
    project("Gingembre étiqueté", "still", True)
    project("Menthe filmée en vrai", "real", False)          # everything filmed: no label required
    csv = config.DATA_DIR / "insta.csv"
    csv.write_text("Description,Views\n" + "".join(f"{t} : légende publiée en entier #épices,10\n" for t in
                   ("Curcuma sans étiquette", "Gingembre étiqueté", "Menthe filmée en vrai")), encoding="utf-8")
    res = learn.ingest(csv)
    assert res["no_ai_label"] == ["Curcuma sans étiquette : légende publiée en entier #épices"]


def test_cli_learn_prints_the_figures_and_not_only_the_analysis(tmp_path, capsys):
    from saga import cli
    cli.main(["learn", str(_csv(tmp_path, _reels(9).replace("Follows\n", "Follows,AI label\n").replace(",3,2\n", ",3,2,No\n")))])
    out = capsys.readouterr().out
    assert "9 publications" in out and "Sans étiquette IA" in out and "Reel 9" in out
    assert "envois/portée 9 % (au-dessus)" in out


def test_ideas_prompt_does_not_carry_the_per_reel_list(tmp_path):
    seen = {}

    class Spy(FakeLLM):
        def chat(self, model, system, user, **kw):
            seen["user"] = str(user)
            raise RuntimeError("stop")

    store.write_json(ideas.LEARN_FILE(), {"analysis": {"summary": "garder"}, "reels": [{"title": "REEL-UNIQUE"}]})
    llm.set_client(Spy())
    with pytest.raises(RuntimeError):
        ideas.propose(2)
    assert "garder" in seen["user"] and "REEL-UNIQUE" not in seen["user"]
