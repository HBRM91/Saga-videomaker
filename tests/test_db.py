"""The database of every script in the website: complete, searchable, and never stale."""
import json
import sqlite3
from pathlib import Path

from saga import config, db

ROOT = Path(__file__).resolve().parent.parent


def _read(p):
    return json.loads((ROOT / p).read_text(encoding="utf-8"))


def test_every_script_of_the_website_is_in_the_database():
    scripts, ideas = db.collect(ROOT)
    studio, bank = _read("docs/studio/studio.json"), _read("docs/bank/banque.json")
    count = {k: sum(1 for r in scripts if r["kind"] == k) for k in db.KINDS}
    assert count == {"video": len(bank), "reel": len(studio["reels_vie"]), "podcast": len(studio["podcast"]["episodes"]),
                     "linkedin": len(studio["linkedin"]["posts"]), "carrousel": len(studio["linkedin"]["carrousels"])}
    assert len(ideas) == len(studio["idees_reserve"])
    assert all(r["lines"] and r["title"] for r in scripts)
    by_rank = {r["number"]: r for r in scripts if r["kind"] == "video"}
    for e in bank:
        assert len(by_rank[e["rank"]]["lines"]) == len(e["script"]["scenes"]) and by_rank[e["rank"]]["category"]


def test_the_sql_loads_and_answers_questions(tmp_path):
    path = db.sqlite_file(db.outputs(ROOT)["docs/bank/base/scripts.sql"], tmp_path / "s.db")
    db.sqlite_file(db.outputs(ROOT)["docs/bank/base/scripts.sql"], path)          # rebuilding is safe
    con = sqlite3.connect(path)
    n = con.execute("SELECT count(*) FROM scripts").fetchone()[0]
    assert n == len(db.collect(ROOT)[0]) and con.execute("SELECT count(*) FROM lines").fetchone()[0] > n * 3
    assert con.execute("SELECT count(*) FROM lines l LEFT JOIN scripts s ON s.id = l.script_id WHERE s.id IS NULL").fetchone()[0] == 0
    con.close()
    assert any(sid.startswith("V") for sid, _t in db.search("cumin", path))
    assert db.search("ماشي", path)                                                    # Darija is searchable
    assert db.search("etiquette", path)                                               # accents do not matter
    assert db.search('l\'huile "olive', path) is not None                             # quotes cannot break the query


def test_committed_database_files_are_up_to_date():
    """If this fails: run `saga db` and commit the result."""
    for name, text in db.outputs(ROOT).items():
        assert (ROOT / name).read_text(encoding="utf-8") == text, name
