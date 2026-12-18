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
MANUAL = Path("docs/MANUEL_JAOUAD.md")

# Les 16 pages du studio, dans l'ordre du menu (l'aide doit toutes les couvrir).
SECTION_IDS = ["aujourdhui", "banque", "commentaires", "fabrique", "reels", "linkedin", "podcast", "editeur",
               "statistiques", "veille", "sources", "plan", "marque", "atelier", "outils", "aide"]
POUR_QUI = {"jaouad": "Pour Jaouad", "operateur": "Pour l'équipe (Hamza)", "les_deux": "Pour Jaouad et l'équipe"}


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
    out += aide_texts(data.get("aide"))
    return out


def aide_texts(aide: dict | None) -> list[tuple[str, str]]:
    """Tous les textes de l'aide, pour le même contrôle (santé, unités, marques) que le reste du studio."""
    if not aide:
        return []
    out: list[tuple[str, str]] = []
    b = aide.get("bienvenue", {})
    out.append(("aide-bienvenue", " ".join([b.get("titre", ""), b.get("texte", "")])))
    for i, x in enumerate(aide.get("demarrage", []), 1):
        out.append((f"aide-demarrage-{i}", " ".join([x.get("titre", ""), x.get("texte", "")])))
    for i, x in enumerate(aide.get("journee_type", []), 1):
        out.append((f"aide-journee-{i}", " ".join([x.get("moment", ""), x.get("texte", "")])))
    for g in aide.get("groupes", []):
        out.append((f"aide-groupe-{g.get('id', '')}", g.get("titre", "")))
    for sid, sec in aide.get("sections", {}).items():
        out.append((f"aide-{sid}", " ".join([sec.get("titre", ""), sec.get("sert_a", ""), sec.get("temps", ""),
                                             *sec.get("etapes", []), *sec.get("astuces", []), *sec.get("a_eviter", [])])))
    for i, g in enumerate(aide.get("glossaire", []), 1):
        out.append((f"aide-glossaire-{i}", " ".join([g.get("terme", ""), g.get("definition", "")])))
    for i, f in enumerate(aide.get("faq", []), 1):
        out.append((f"aide-faq-{i}", " ".join([f.get("q", ""), f.get("r", "")])))
    out.append(("aide-regles-ia", " ".join(aide.get("regles_ia", []))))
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


def validate_aide(aide: dict) -> list[str]:
    """Structure de l'aide : tout est obligatoire, chaque page du menu a son guide, les renvois existent."""
    errs: list[str] = []
    ids = set(SECTION_IDS)
    for k in ("bienvenue", "demarrage", "journee_type", "groupes", "sections", "glossaire", "faq", "regles_ia"):
        if k not in aide:
            errs.append(f"aide : clé manquante « {k} »")
    if errs:
        return errs
    b = aide["bienvenue"]
    if not (b.get("titre", "").strip() and b.get("texte", "").strip()):
        errs.append("aide.bienvenue : titre et texte obligatoires")
    steps = aide["demarrage"]
    if len(steps) != 3:
        errs.append(f"aide.demarrage : exactement 3 étapes ({len(steps)} trouvées)")
    for i, x in enumerate(steps, 1):
        if not (x.get("titre", "").strip() and x.get("texte", "").strip()):
            errs.append(f"aide.demarrage {i} : titre et texte obligatoires")
        if "section" not in x or (x["section"] is not None and x["section"] not in ids):
            errs.append(f"aide.demarrage {i} : section inconnue « {x.get('section')} »")
    day = aide["journee_type"]
    if not 4 <= len(day) <= 6:
        errs.append(f"aide.journee_type : 4 à 6 moments ({len(day)} trouvés)")
    for i, x in enumerate(day, 1):
        if not (x.get("moment", "").strip() and x.get("texte", "").strip()):
            errs.append(f"aide.journee_type {i} : moment et texte obligatoires")
        if "section" not in x or (x["section"] is not None and x["section"] not in ids):
            errs.append(f"aide.journee_type {i} : section inconnue « {x.get('section')} »")
    seen: list[str] = []
    for g in aide["groupes"]:
        if not (g.get("id") and g.get("titre", "").strip()) or g["titre"].strip().endswith("?"):
            errs.append(f"aide.groupes : id et titre valides requis ({g.get('id')})")
        for sid in g.get("sections", []):
            if sid not in ids:
                errs.append(f"aide.groupes {g.get('id')} : section inconnue « {sid} »")
            seen.append(sid)
    errs += [f"aide.groupes : section présente plusieurs fois « {i} »" for i in sorted({i for i in seen if seen.count(i) > 1})]
    errs += [f"aide.groupes : section absente des groupes « {i} »" for i in SECTION_IDS if i not in seen]
    secs = aide["sections"]
    errs += [f"aide.sections : page manquante « {i} »" for i in SECTION_IDS if i not in secs]
    errs += [f"aide.sections : page inconnue « {i} »" for i in secs if i not in ids]
    for sid, sec in secs.items():
        w = f"aide.sections.{sid}"
        for k in ("titre", "sert_a", "temps"):
            if not str(sec.get(k, "")).strip():
                errs.append(f"{w} : « {k} » vide")
        for k in ("titre", "sert_a"):
            if str(sec.get(k, "")).strip().endswith("?"):
                errs.append(f"{w} : « {k} » ne doit pas finir par une question")
        if sec.get("pour_qui") not in POUR_QUI:
            errs.append(f"{w} : pour_qui invalide « {sec.get('pour_qui')} »")
        if not 3 <= len(sec.get("etapes", [])) <= 6:
            errs.append(f"{w} : 3 à 6 étapes ({len(sec.get('etapes', []))} trouvées)")
        for k in ("astuces", "a_eviter"):
            if not 1 <= len(sec.get(k, [])) <= 3:
                errs.append(f"{w} : 1 à 3 « {k} » ({len(sec.get(k, []))} trouvés)")
        if any(not str(t).strip() for k in ("etapes", "astuces", "a_eviter") for t in sec.get(k, [])):
            errs.append(f"{w} : texte vide dans les étapes, astuces ou points à éviter")
    gl = aide["glossaire"]
    if len(gl) < 12:
        errs.append(f"aide.glossaire : au moins 12 termes ({len(gl)} trouvés)")
    terms = [g.get("terme", "").strip().lower() for g in gl]
    errs += [f"aide.glossaire : terme en double « {t} »" for t in sorted({t for t in terms if terms.count(t) > 1})]
    if any(not (g.get("terme", "").strip() and g.get("definition", "").strip()) for g in gl):
        errs.append("aide.glossaire : terme et définition obligatoires")
    faq = aide["faq"]
    if len(faq) < 10:
        errs.append(f"aide.faq : au moins 10 questions ({len(faq)} trouvées)")
    if any(not (f.get("q", "").strip() and f.get("r", "").strip()) for f in faq):
        errs.append("aide.faq : question et réponse obligatoires")
    if not 5 <= len(aide["regles_ia"]) <= 8:
        errs.append(f"aide.regles_ia : 5 à 8 règles ({len(aide['regles_ia'])} trouvées)")
    if any(not str(r).strip() for r in aide["regles_ia"]):
        errs.append("aide.regles_ia : règle vide")
    return errs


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
    if "aide" in data:
        errs += validate_aide(data["aide"])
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


def manuel_markdown(data: dict) -> str:
    """Manuel à plat pour Jaouad (même contenu que l'onglet Aide et que les panneaux d'aide de chaque page)."""
    a = data["aide"]
    secs = a["sections"]
    lines = ["# Manuel du studio Chef Jaouad", "",
             "Généré par `saga studio` depuis `docs/studio/studio.json` (clé `aide`) : ne pas modifier à la main.", "",
             f"## {a['bienvenue']['titre']}", "", a["bienvenue"]["texte"], "",
             "## Démarrer en 3 minutes", ""]
    for i, x in enumerate(a["demarrage"], 1):
        ref = f" (page : {secs[x['section']]['titre']})" if x.get("section") else ""
        lines.append(f"{i}. **{x['titre']}.** {x['texte']}{ref}")
    lines += ["", "## Ta journée type", ""]
    for x in a["journee_type"]:
        ref = f" (page : {secs[x['section']]['titre']})" if x.get("section") else ""
        lines.append(f"- **{x['moment']}.** {x['texte']}{ref}")
    lines.append("")
    for g in a["groupes"]:
        lines += [f"## {g['titre']}", ""]
        for sid in g["sections"]:
            s = secs[sid]
            lines += [f"### {s['titre']}", "", f"{s['sert_a']}", "",
                      f"*{POUR_QUI[s['pour_qui']]}. {s['temps']}*", "", "Comment faire :", ""]
            lines += [f"{i}. {t}" for i, t in enumerate(s["etapes"], 1)]
            lines += ["", "Astuces :", ""] + [f"- {t}" for t in s["astuces"]]
            lines += ["", "À éviter :", ""] + [f"- {t}" for t in s["a_eviter"]] + [""]
    lines += ["## Glossaire", ""] + [f"- **{g['terme']}** : {g['definition']}" for g in a["glossaire"]]
    lines += ["", "## Questions fréquentes", ""]
    for f in a["faq"]:
        lines += [f"**{f['q']}**", "", f["r"], ""]
    lines += ["## Les règles de l'assistant", ""] + [f"{i}. {r}" for i, r in enumerate(a["regles_ia"], 1)] + [""]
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
        if "aide" in data:
            (Path(out).parent.parent / MANUAL.name).write_text(manuel_markdown(data), encoding="utf-8")
    return {"posts": len(data["linkedin"]["posts"]), "reels": len(data["reels_vie"]),
            "episodes": len(data["podcast"]["episodes"]), "reserve": len(data.get("idees_reserve", [])), "references": len(data.get("references_officielles", [])), "outils": len(data["outils"]),
            "aide_pages": len(data.get("aide", {}).get("sections", {})), "dir": str(out)}
