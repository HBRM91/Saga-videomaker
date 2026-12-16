"""Studio data: LinkedIn authority posts, real-life reels, podcast, brand kit, AI prompt packs.

Source of truth: docs/studio/studio.json (French, written in the Claude session). `export()` validates it,
merges the live persona and guardrails from config/brand.yaml and writes docs/bank/site/studio.json for the web studio.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import config

SOURCE = Path("docs/studio/studio.json")
BANK = Path("docs/bank/banque.json")
SITE = Path("docs/bank/site")


def load(path: Path = SOURCE) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def texts(data: dict) -> list[tuple[str, str]]:
    """Every publishable text, labelled (where, text), for the shared lint rules."""
    out: list[tuple[str, str]] = []
    for p in data["linkedin"]["posts"]:
        out.append((p["id"], " ".join([p["titre"], p["accroche"], p["corps"], p["cta"]])))
    for c in data["linkedin"]["carrousels"]:
        out.append((c["titre"], " ".join(c["pages"])))
    for r in data["reels_vie"]:
        out.append((r["id"], " ".join([r["titre"], r["accroche"], *r["plans"]])))
    for e in data["podcast"]["episodes"]:
        out.append((f"podcast-{e['n']}", " ".join([e["titre"], *e["plan"], *e["clips"]])))
    for r in data.get("idees_reserve", []):
        out.append((r["id"], " ".join([r["titre"], r.get("accroche", ""), r["preuve"], r["a_verifier"], r["linkedin"], *r.get("mots_cles", [])])))
    v = data.get("veille", {})
    for x in v.get("saisons", []):
        out.append((x["id"], " ".join([x["titre"], *x["angles"]])))
    out.append(("veille-regles", " ".join(v.get("regles_reaction", []))))
    return out


def check_text(text: str, rules: dict) -> list[str]:
    """Shared with the in-page checker (studio.js): health claims, units, named brands. Absolutes only warn there."""
    problems = []
    low = text.lower()
    for t in rules["termes_sante"]:
        if re.search(rf"(?<!\w){re.escape(t.lower())}(?!\w)", low):
            problems.append(f"promesse de santé : « {t} »")
    for u in rules["unites_interdites"]:
        if re.search(rf"(?<![\w]){re.escape(u.lower())}(?![\w])", low):
            problems.append(f"unité non marocaine : {u}")
    for b in rules["marques_a_eviter"]:
        if re.search(rf"(?<!\w){re.escape(b.lower())}(?!\w)", low):
            problems.append(f"marque nommée : {b}")
    return problems


def validate(data: dict, bank_ranks: set[int] | None = None) -> list[str]:
    rules = data["ia"]["regles_controle"]
    errs: list[str] = []
    for where, txt in texts(data):
        errs += [f"{where}: {p}" for p in check_text(txt, rules)]
    ids = [p["id"] for p in data["linkedin"]["posts"]] + [r["id"] for r in data["reels_vie"]]
    errs += [f"id en double : {i}" for i in {i for i in ids if ids.count(i) > 1}]
    for p in data["linkedin"]["posts"]:
        if p["accroche"].strip().endswith("?"):
            errs.append(f"{p['id']}: accroche en question")
        for k in ("corps", "cta", "hashtags", "verification", "visuel"):
            if not p.get(k):
                errs.append(f"{p['id']}: champ vide {k}")
    for r in data["reels_vie"]:
        if r["accroche"].strip().endswith("?"):
            errs.append(f"{r['id']}: accroche en question")
        if len(r["plans"]) < 2 or not r.get("preuve") or r.get("vague") not in (1, 2, 3, 4):
            errs.append(f"{r['id']}: plans, preuve ou vague manquants")
    series = set(config.series()["series"])
    rid = [r["id"] for r in data.get("idees_reserve", [])]
    errs += [f"id en double : {i}" for i in {i for i in rid if rid.count(i) > 1}]
    for r in data.get("idees_reserve", []):
        if r["serie"] not in series or r["vague"] not in (1, 2, 3, 4) or r["titre"].strip().endswith("?"):
            errs.append(f"{r['id']}: série, vague ou titre invalide")
        if not r.get("a_verifier") or not r.get("preuve", "").startswith("Filme"):
            errs.append(f"{r['id']}: « a_verifier » ou « preuve » (Filme…) manquant")
        if "accroche" in r and (not r["accroche"].strip() or r["accroche"].strip().endswith("?")):
            errs.append(f"{r['id']}: accroche vide ou en question")
    cats = data.get("categories_reserve", [])
    for r in data.get("idees_reserve", []):
        if r.get("categorie") not in cats or not (2 <= len(r.get("mots_cles", [])) <= 6):
            errs.append(f"{r['id']}: catégorie inconnue ou mots-clés (2 à 6) manquants")
    for rank, cat in data.get("classement_banque", {}).items():
        if cat not in cats:
            errs.append(f"banque n°{rank}: catégorie inconnue")
    if bank_ranks is not None and data.get("classement_banque") and {int(k) for k in data["classement_banque"]} != set(bank_ranks):
        errs.append("classement_banque : tous les rangs de la banque doivent être classés")
    for ref in data.get("references_officielles", []):
        if not ref["url"].startswith("https://"):
            errs.append(f"référence sans https : {ref['nom']}")
    for x in data.get("veille", {}).get("saisons", []):
        if not (re.fullmatch(r"\d{4}-\d{2}-\d{2}", x["debut"]) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", x["fin"]) and x["debut"] <= x["fin"]):
            errs.append(f"{x['id']}: dates invalides")
        if x.get("vague") not in (1, 2, 3, 4) or not x.get("angles"):
            errs.append(f"{x['id']}: vague ou angles manquants")
    for src in data.get("veille", {}).get("sources_a_surveiller", []):
        if not src["url"].startswith("https://"):
            errs.append(f"veille sans https : {src['nom']}")
    if bank_ranks is not None:
        for x in [*data["linkedin"]["posts"], *data["reels_vie"]]:
            if x.get("banque") and x["banque"] not in bank_ranks:
                errs.append(f"{x['id']}: banque n°{x['banque']} introuvable")
    return errs


def reserve_markdown(data: dict) -> str:
    """Lecture à plat de la réserve, classée par catégorie de mots-clés (même contenu que l'onglet Banque > Réserve)."""
    lines = ["# Réserve d'idées par catégorie de mots-clés", "",
             f"{len(data['idees_reserve'])} sujets à scripter, tous à sourcer avant d'écrire (colonne « À vérifier »). "
             "Généré par `saga studio` depuis `docs/studio/studio.json` : ne pas modifier à la main.", ""]
    for cat in data["categories_reserve"]:
        items = [r for r in data["idees_reserve"] if r["categorie"] == cat]
        kws = sorted({k.lower() for r in items for k in r["mots_cles"]})
        lines += [f"## {cat} ({len(items)})", "", "Mots-clés : " + ", ".join(kws), ""]
        for r in items:
            lines += [f"- **{r['id'].upper()} · {r['titre']}** (vague {r['vague']}, {r['peur']}) — mots-clés : {', '.join(r['mots_cles'])}"]
            if r.get("accroche"):
                lines.append(f"  - Accroche proposée : {r['accroche']}")
            lines += [f"  - Plan réel : {r['preuve']}", f"  - À vérifier : {r['a_verifier']}", f"  - LinkedIn : {r['linkedin']}"]
        lines.append("")
    return "\n".join(lines)


def export(out: Path = SITE, source: Path = SOURCE, bank: Path = BANK) -> dict:
    data = load(source)
    titles = {}
    ranks: set[int] = set()
    if Path(bank).exists():
        for e in json.loads(Path(bank).read_text(encoding="utf-8")):
            ranks.add(e["rank"]); titles[e["rank"]] = e["idea"]["working_title"]
    errs = validate(data, ranks or None)
    if errs:
        raise ValueError("studio.json invalide :\n- " + "\n- ".join(errs))
    b = config.brand()
    data["marque"]["persona"] = {k: b["persona"].get(k) for k in ("name", "handle", "one_liner", "expertise", "personality")}
    data["marque"]["garde_fous"] = {"jamais": b["guardrails"]["never"], "toujours": b["guardrails"]["always"]}
    data["banque_titres"] = {str(k): v for k, v in titles.items()}
    Path(out).mkdir(parents=True, exist_ok=True)
    (Path(out) / "studio.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if Path(out).name == "site":
        (Path(out).parent / "reserve_par_categorie.md").write_text(reserve_markdown(data), encoding="utf-8")
    return {"posts": len(data["linkedin"]["posts"]), "reels": len(data["reels_vie"]),
            "episodes": len(data["podcast"]["episodes"]), "reserve": len(data.get("idees_reserve", [])), "references": len(data.get("references_officielles", [])), "outils": len(data["outils"]), "dir": str(out)}
