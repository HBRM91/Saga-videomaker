"""One database of every script in the website: videos, real-life reels, podcast episodes, LinkedIn posts and
carousels, plus the idea reserve.

The JSON files stay the source of truth (reviewed in git). `build()` derives from them:
  docs/bank/site/base.json    what the website lists and searches
  docs/bank/site/base.csv     the download for a spreadsheet
  docs/bank/base/scripts.sql  schema and rows, loadable in SQLite or Cloudflare D1
  output/scripts.db           the SQLite file itself (not committed)
Production tracking (filmed, edited, published) is not here: it lives in the studio's own store and changes daily.
"""
from __future__ import annotations

import csv
import io
import json
import sqlite3
from pathlib import Path

from . import config, script as scr

KINDS = {"video": "Vidéo courte", "reel": "Reel vie réelle", "podcast": "Podcast", "linkedin": "Post LinkedIn", "carrousel": "Carrousel LinkedIn"}
VERDICTS = {"pass": "validé", "revise": "à revoir (corrigé)", "block": "bloqué", "": "à sourcer"}

SCHEMA = """CREATE TABLE scripts (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL, number INTEGER NOT NULL, title TEXT NOT NULL, series TEXT, category TEXT,
  hook_fr TEXT, hook_ary TEXT, verdict TEXT, risk TEXT, wave INTEGER, season TEXT, fear TEXT, real_shot TEXT,
  pinned_comment TEXT, to_validate TEXT, words_ary INTEGER, seconds REAL, production_note TEXT,
  related_video INTEGER, idea_id TEXT
);
CREATE TABLE lines (script_id TEXT NOT NULL, n INTEGER NOT NULL, role TEXT, text_fr TEXT, text_ary TEXT, on_screen TEXT, PRIMARY KEY (script_id, n));
CREATE TABLE claims (script_id TEXT NOT NULL, n INTEGER NOT NULL, line INTEGER, claim TEXT NOT NULL, status TEXT, note TEXT, PRIMARY KEY (script_id, n));
CREATE TABLE sources (script_id TEXT NOT NULL, n INTEGER NOT NULL, url TEXT NOT NULL, PRIMARY KEY (script_id, n));
CREATE TABLE ideas (
  id TEXT PRIMARY KEY, title TEXT NOT NULL, hook TEXT, series TEXT, category TEXT, fear TEXT, wave INTEGER,
  real_shot TEXT, to_check TEXT, linkedin TEXT, script_id TEXT
);
CREATE TABLE keywords (owner_id TEXT NOT NULL, word TEXT NOT NULL);
CREATE INDEX scripts_kind ON scripts (kind, number);
CREATE INDEX scripts_category ON scripts (category);
CREATE INDEX keywords_word ON keywords (word);
CREATE VIRTUAL TABLE search USING fts5(id UNINDEXED, body, tokenize = "unicode61 remove_diacritics 2");
"""
TABLES = ("scripts", "lines", "claims", "sources", "ideas", "keywords", "search")


def _read(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _record(kind: str, number: int, title: str, **kw) -> dict:
    prefix = {"video": "V", "reel": "R", "podcast": "P", "linkedin": "L", "carrousel": "C"}[kind]
    rec = {"id": f"{prefix}{number:03d}", "kind": kind, "number": number, "title": title, "series": "", "category": "", "hook_fr": "",
           "hook_ary": "", "verdict": "", "risk": "", "wave": None, "season": "", "fear": "", "real_shot": "", "pinned_comment": "",
           "to_validate": "", "words_ary": None, "seconds": None, "production_note": "", "related_video": None, "idea_id": None,
           "lines": [], "claims": [], "sources": [], "keywords": []}
    rec.update({k: v for k, v in kw.items() if v is not None})
    return rec


def _line(fr: str, ary: str = "", role: str = "", on_screen: str = "") -> dict:
    return {"role": role, "text_fr": fr or "", "text_ary": ary or "", "on_screen": on_screen or ""}


def collect(root: Path | None = None) -> tuple[list[dict], list[dict]]:
    """(scripts, ideas), in website order."""
    root = Path(root or config.ROOT)
    bank = _read(root / "docs" / "bank" / "banque.json")
    studio = _read(root / "docs" / "studio" / "studio.json")
    series = config.series()["series"]
    cats = studio.get("classement_banque", {})
    out: list[dict] = []
    for e in bank:
        i, s = e["idea"], e["script"]
        fc, ht = s.get("factcheck") or {}, s.get("hook_title") or {}
        fr = s.get("fr_reference") or []
        lines = [_line(fr[n] if n < len(fr) else "", scr.strip_tags(sc.get("text", "")), sc.get("role", ""), sc.get("on_screen", ""))
                 for n, sc in enumerate(s["scenes"])]
        n_words = sum(len(scr.words(x["text_ary"])) for x in lines)
        out.append(_record(
            "video", e["rank"], i["working_title"], series=(series.get(i["series"]) or {}).get("name_fr", i["series"]),
            category=cats.get(str(e["rank"]), ""), hook_fr=ht.get("fr", ""), hook_ary=ht.get("ary", ""), verdict=fc.get("verdict", ""),
            risk=i.get("claim_risk", ""), wave=i.get("vague"), season=i.get("publish_window", ""), fear=i.get("peur", ""),
            real_shot=i.get("preuve_reelle", ""), pinned_comment=i.get("commentaire_epingle", ""), to_validate=i.get("verify", ""),
            words_ary=n_words, seconds=scr.est_seconds(s), production_note=i.get("statut", ""), idea_id=i.get("reserve_id"), lines=lines,
            claims=[{"line": c.get("scene") if isinstance(c.get("scene"), int) else None, "claim": c.get("claim", ""),
                     "status": c.get("status", ""), "note": c.get("note", "")} for c in fc.get("claims") or []],
            sources=list(fc.get("sources") or []), keywords=list(s.get("search_keywords") or [])))
    for n, r in enumerate(studio.get("reels_vie", []), 1):
        out.append(_record("reel", n, r["titre"], hook_fr=r.get("accroche", ""), wave=r.get("vague"), season=r.get("duree", ""),
                           real_shot=r.get("preuve", ""), related_video=r.get("banque"),
                           category=cats.get(str(r.get("banque")), ""), lines=[_line(x, role="plan") for x in r["plans"]]))
    for e in studio.get("podcast", {}).get("episodes", []):
        out.append(_record("podcast", e["n"], e["titre"], real_shot="", production_note=e.get("invite", ""),
                           lines=[_line(x, role="partie") for x in e["plan"]] + [_line(x, role="extrait court") for x in e["clips"]]))
    link = studio.get("linkedin", {})
    for n, p in enumerate(link.get("posts", []), 1):
        out.append(_record("linkedin", n, p["titre"], hook_fr=p.get("accroche", ""), related_video=p.get("banque"),
                           category=cats.get(str(p.get("banque")), ""), to_validate=p.get("verification", ""), keywords=list(p.get("hashtags") or []),
                           lines=[_line(p.get("corps", ""), role="texte"), _line(p.get("cta", ""), role="fin")]))
    for n, c in enumerate(link.get("carrousels", []), 1):
        out.append(_record("carrousel", n, c["titre"], lines=[_line(x, role="page") for x in c["pages"]]))
    written = {r["idea_id"]: r["id"] for r in out if r["idea_id"]}
    ideas = [{"id": r["id"], "title": r["titre"], "hook": r.get("accroche", ""), "series": r.get("serie", ""), "category": r.get("categorie", ""),
              "fear": r.get("peur", ""), "wave": r.get("vague"), "real_shot": r.get("preuve", ""), "to_check": r.get("a_verifier", ""),
              "linkedin": r.get("linkedin", ""), "script_id": written.get(r["id"]), "keywords": list(r.get("mots_cles") or [])}
             for r in studio.get("idees_reserve", [])]
    ids = [r["id"] for r in out] + [r["id"] for r in ideas]
    double = sorted({i for i in ids if ids.count(i) > 1})
    if double:
        raise ValueError(f"duplicate ids in the database: {', '.join(double)}")
    return out, ideas


def _body(rec: dict) -> str:
    parts = [rec["title"], rec.get("hook_fr", ""), rec.get("hook_ary", rec.get("hook", "")), rec.get("category", ""), *rec.get("keywords", [])]
    parts += [x[k] for x in rec.get("lines", []) for k in ("text_fr", "text_ary", "on_screen")]
    parts += [rec.get("real_shot", ""), rec.get("to_check", "")]
    return " ".join(p for p in parts if p)


def _q(v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def _insert(table: str, row: dict) -> str:
    return f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join(_q(v) for v in row.values())});"


def to_sql(scripts: list[dict], ideas: list[dict]) -> str:
    """A full rebuild: drops the script tables only (never anything else in the same database)."""
    out = ["-- Generated by `saga db`. Do not edit: change the JSON sources and rebuild.",
           *(f"DROP TABLE IF EXISTS {t};" for t in TABLES), SCHEMA.strip()]
    for r in scripts:
        out.append(_insert("scripts", {k: v for k, v in r.items() if k not in ("lines", "claims", "sources", "keywords")}))
        for table, rows in (("lines", r["lines"]), ("claims", r["claims"]), ("sources", [{"url": u} for u in r["sources"]])):
            out += [_insert(table, {"script_id": r["id"], "n": n, **x}) for n, x in enumerate(rows, 1)]
    for r in ideas:
        out.append(_insert("ideas", {k: v for k, v in r.items() if k != "keywords"}))
    for r in [*scripts, *ideas]:
        out += [_insert("keywords", {"owner_id": r["id"], "word": w}) for w in r["keywords"]]
        out.append(_insert("search", {"id": r["id"], "body": _body(r)}))
    return "\n".join(out) + "\n"


def to_csv(scripts: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["id", "type", "numéro", "titre", "série", "catégorie", "accroche FR", "accroche darija", "vérification", "risque", "vague",
                "période", "texte FR", "texte darija", "plan réel à filmer", "à faire valider", "sources"])
    for r in scripts:
        w.writerow([r["id"], KINDS[r["kind"]], r["number"], r["title"], r["series"], r["category"], r["hook_fr"], r["hook_ary"],
                    VERDICTS.get(r["verdict"], r["verdict"]), r["risk"], r["wave"] or "", r["season"],
                    "\n".join(x["text_fr"] for x in r["lines"] if x["text_fr"]), "\n".join(x["text_ary"] for x in r["lines"] if x["text_ary"]),
                    r["real_shot"], r["to_validate"], " ".join(r["sources"])])
    return "\ufeff" + buf.getvalue()                       # BOM: Excel then reads the accents and the Arabic


def outputs(root: Path | None = None) -> dict[str, str]:
    """The committed files and their content (also used to check they are up to date)."""
    scripts, ideas = collect(root)
    site = [{**r, "kind_fr": KINDS[r["kind"]]} for r in scripts]
    return {"docs/bank/site/base.json": "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in site) + "\n]\n",
            "docs/bank/site/base.csv": to_csv(scripts),
            "docs/bank/base/scripts.sql": to_sql(scripts, ideas)}


def sqlite_file(sql: str, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    try:
        con.executescript(sql)
        con.commit()
    finally:
        con.close()
    return path


def build(root: Path | None = None) -> dict:
    root = Path(root or config.ROOT)
    files = outputs(root)
    for name, text in files.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    db = sqlite_file(files["docs/bank/base/scripts.sql"], config.OUTPUT_DIR / "scripts.db")
    scripts, ideas = collect(root)
    return {"scripts": {k: sum(1 for r in scripts if r["kind"] == k) for k in KINDS}, "ideas": len(ideas), "db": str(db), "files": list(files)}


def search(query: str, db: Path | None = None, limit: int = 20) -> list[tuple[str, str]]:
    db = Path(db or config.OUTPUT_DIR / "scripts.db")
    if not db.exists():
        raise SystemExit("no database yet: run `saga db` first")
    words = [w.replace('"', "") for w in query.split()]
    match = " ".join(f'"{w}"*' for w in words if w)
    con = sqlite3.connect(db)
    try:
        return con.execute("SELECT s.id, coalesce(c.title, i.title) FROM search s LEFT JOIN scripts c ON c.id = s.id "
                           "LEFT JOIN ideas i ON i.id = s.id WHERE search MATCH ? ORDER BY rank LIMIT ?", (match, limit)).fetchall()
    finally:
        con.close()
