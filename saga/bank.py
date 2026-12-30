"""Idea bank: N ranked ideas, each with a complete fact-checked script, exported as a French document for Jaouad."""
from __future__ import annotations

import csv
import datetime as dt
import json
import math
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from . import config, ideas, script as scr, store

CALENDAR_THEMES = [
    ("Ramadan 2027 (≈ 8 février au 9 mars) : à publier AVANT et PENDANT. Courses, stockage, dattes, miel, chebakia, sellou, harira, briouates, "
     "gaspillage, hydratation, sécurité des plats préparés à l'avance, jus et boissons, sucre caché des pâtisseries.", 5),
    ("Aïd al-Adha (≈ 16 mai 2027) : hygiène et conservation de la viande, frigo/congélation, décongélation, brochettes et grillades sûres, "
     "abats et tripes, restes.", 3),
]


def quotas(n: int, reserve: int) -> dict[str, int]:
    ser = config.series()["series"]
    total_w = sum(v["weight"] for v in ser.values())
    raw = {k: (n - reserve) * v["weight"] / total_w for k, v in ser.items()}
    q = {k: int(x) for k, x in raw.items()}
    for k in sorted(raw, key=lambda k: raw[k] - q[k], reverse=True)[: (n - reserve) - sum(q.values())]:
        q[k] += 1
    return q


CURATE_SYSTEM = """You are the editor-in-chief of a Moroccan food-expert short-video channel (chef Jaouad: food safety, labels, terroir, kitchen craft).
From the candidate ideas, select EXACTLY {n} for the first big batch, the best possible set. Rules:
- NO overlap: never two ideas about the same product AND angle (e.g. three 'saffron water test'); at most 2 ideas per product, and then with clearly different angles.
- Prefer ideas with a strong, concrete Moroccan trigger (price pressure, fraud fear, family hygiene habit, Ramadan/Aid ritual, terroir pride), high WhatsApp shareability, a reliable factual basis, and a visual demonstration.
- Drop weak gimmicks (unreliable home tests, vague tips, ideas that blame a profession).
- Calendar: at least 6 ideas for 'avant Ramadan' / 'Ramadan', at least 3 for 'avant l'Aïd al-Adha', the rest winter or evergreen.
- Series balance roughly: {quotas}. Keep at most 8 'high' risk ideas.
Return ONLY JSON: {{"selected": ["<id>", ...], "dropped": [{{"id": "<id>", "why": "<short>"}}]}}"""


def curate(cands: list[dict], n: int, log=print) -> list[dict]:
    from . import llm
    reserve = sum(c for _, c in CALENDAR_THEMES)
    compact = [{"id": i["id"], "series": i["series"], "title": i["working_title"], "product": i.get("product", ""), "window": i.get("publish_window", ""),
                "risk": i.get("claim_risk"), "score": i.get("score"), "promise": (i.get("angle") or "")[:120],
                "why": (i.get("why_it_works") or "")[:120]} for i in cands]
    system = CURATE_SYSTEM.format(n=n, quotas=json.dumps(quotas(n, reserve) | {"calendar-bound (any series)": reserve}))
    res, _ = llm.ask_json("ideas", system, json.dumps(compact, ensure_ascii=False), max_tokens=6000)
    by_id = {i["id"]: i for i in cands}
    chosen = [by_id[x] for x in dict.fromkeys(res.get("selected", [])) if x in by_id]
    if len(chosen) < n:    # model returned too few: top up by score, skipping products already used twice
        used = {c["id"] for c in chosen}
        for i in sorted(cands, key=lambda i: -i["score"]):
            if len(chosen) >= n:
                break
            if i["id"] not in used and sum(1 for c in chosen if c.get("product") == i.get("product")) < 2:
                chosen.append(i)
    log(f"curation: kept {min(len(chosen), n)} of {len(cands)} candidates; dropped e.g. " + "; ".join(f"{d['id']}: {d['why']}" for d in res.get("dropped", [])[:5]))
    return sorted(chosen[:n], key=lambda i: -i["score"])


def build_ideas(n: int = 50, workers: int = 4, reuse: bool = False, log=print) -> list[dict]:
    """Over-generates candidates in parallel (one LLM call per series / calendar theme), then an editor pass picks the best n."""
    if reuse:
        cands = [i for i in ideas.load_all() if i.get("status") == "new"]
        log(f"reusing {len(cands)} existing candidates")
        return curate(cands, n, log)
    reserve = sum(c for _, c in CALENDAR_THEMES)
    jobs: list[tuple[str, dict]] = []
    for series_key, quota in quotas(n, reserve).items():
        jobs.append((series_key, {"n": min(max(quota * 2, quota + 3), 18), "series_key": series_key}))
    for theme, count in CALENDAR_THEMES:
        jobs.append((theme[:18], {"n": count * 2 + 2, "theme": theme}))
    avoid = ideas._done_titles()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(ideas.propose, avoid=avoid, **kw) for _, kw in jobs]
        raws = []
        for (label, _), f in zip(jobs, futs):
            raws.append(f.result())
            log(f"ideas: {label} -> {len(raws[-1])} candidates")
    cands: list[dict] = []
    for raw in raws:                                       # fixed order so cross-call duplicates are dropped deterministically
        cands += ideas.register(raw)
    return curate(cands, n, log)


def _script_one(idea: dict, language: str | None) -> tuple[dict, str | None, str | None]:
    err = None
    for attempt in range(2):
        try:
            proj = scr.write(idea, language)
            try:
                scr.add_french_reference(proj)
            except Exception as e:      # reference is a convenience, never blocks the script
                err = f"french reference failed: {e}"
            return idea, proj.id, err
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
            time.sleep(3 + attempt * 5)
    return idea, None, err


def build_scripts(picked: list[dict], workers: int = 5, language: str | None = "ary", log=print) -> list[dict]:
    out, done = [], 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_script_one, i, language) for i in picked]
        for f in as_completed(futs):
            idea, pid, err = f.result()
            done += 1
            log(f"scripts {done}/{len(picked)}: {idea['working_title'][:60]} -> {pid or 'FAILED ' + str(err)[:80]}")
            out.append({"idea": idea, "project": pid, "error": err})
    by_id = {e["idea"]["id"]: e for e in out}
    for e in by_id.values():                                  # status updates in the main thread (the idea file is not thread-safe)
        if e["project"]:
            ideas.set_status(e["idea"]["id"], "scripted", e["project"])
    return [by_id[i["id"]] for i in picked]



# ------------------------------------------------------------------------------------------------ French-only rendering for Jaouad
import re as _re

RISK_FR = {"low": "faible", "medium": "moyen", "high": "élevé"}
WINDOW_FR = {"evergreen": "toute l'année"}
STATUS_FR = {"supported": "vérifié", "partly": "partiel", "unsupported": "non étayé", "false": "croyance fausse", "risky": "pratique risquée"}
VERDICT_FR = {"pass": "validé", "revise": "à revoir (corrigé)", "block": "bloqué : ne pas utiliser en l'état"}
AGENCIES = ["USDA", "FSIS", "CDC", "FDA", "FSA", "EFSA", "FSAI", "ONSSA", "Codex", "IOC", "COI", "FAO", "WHO", "OMS", "ISO 3632", "CPSC", "Tetra Pak", "McGee"]
_EN = {"the", "and", "of", "is", "that", "for", "with", "as", "are", "this", "which", "by", "from", "not", "can", "be", "it", "to", "in"}
LINT_FR = [(r"HEALTH-CLAIM wording detected.*", "formulation de type allégation santé détectée : à réécrire ou à faire valider"),
           (r"home test without an explicit limit.*", "test maison sans limite explicite (« indice, pas une analyse de laboratoire »)"),
           (r"fusha words detected.*", "mots d'arabe littéraire détectés dans un texte en darija"),
           (r"fusha words in a Darija script \((.*)\):.*", r"mots d'arabe littéraire dans un texte en darija (\1) : à dire en darija"),
           (r"hook_title\.(\w+): no caption font can draw '(.*)' \(.*", r"titre (\1) : le signe « \2 » manque dans les polices des sous-titres (risque de case vide à l'écran)"),
           (r"scene (\d+) on_screen: no caption font can draw '(.*)' \(.*", r"mot à l'écran de la scène \1 : le signe « \2 » manque dans les polices des sous-titres (risque de case vide à l'écran)"),
           (r"hook is long.*", "l'accroche est longue (idéalement moins de 14 mots)"),
           (r"scene (\d+): (\d+) words.*", r"scène \1 : \2 mots (long pour une scène)"),
           (r"scene (\d+): broll_prompt is long.*", r"scène \1 : description du plan trop longue")]


_FR = {"le", "la", "les", "des", "du", "de", "et", "un", "une", "est", "que", "pour", "avec", "sur", "dans", "au", "aux", "ne", "pas", "tu", "ton", "ta", "il", "elle", "qui", "ce", "se"}


def is_english(text: str) -> bool:
    """True when the text reads as English (more English than French function words)."""
    words = _re.findall(r"[a-zA-Z']+", text.lower())
    if len(words) < 3:
        return False
    en = sum(1 for w in words if w in _EN)
    fr = sum(1 for w in words if w in _FR)
    if en == 0 and fr == 0:                      # no function words: fall back on ASCII-only and no French accents
        return not _re.search(r"[éèêàâçùûôîï]", text.lower()) and len(words) >= 5
    return en > fr


def note_fr(note: str | None) -> str:
    """Keep French notes; for English ones keep only the agencies they cite (Jaouad gets French only)."""
    if not note:
        return ""
    if not is_english(note):
        return note
    ag = [a for a in AGENCIES if _re.search(r"\b" + _re.escape(a) + r"\b", note)]
    return ("sources citées : " + ", ".join(ag)) if ag else ""


def window_fr(w: str | None) -> str:
    return WINDOW_FR.get((w or "evergreen").strip().lower(), w or "toute l'année")


def _claim_fr(c: dict, fr: list[str]) -> str:
    """Claim text for the French document: English claims are replaced by the French reference line of their scene."""
    cl = c.get("claim") or ""
    if is_english(cl) or _re.search(r"\([A-Za-z][^)]{8,}\)", cl):
        sc = c.get("scene")
        if isinstance(sc, int) and 1 <= sc <= len(fr):
            return f"scène {sc} : « {fr[sc - 1]} »"
        cl = _re.sub(r"\s*\([^)]*[A-Za-z]{4,}[^)]*\)", "", cl)
        if is_english(cl):
            return "(affirmation technique détaillée dans le script)"
    return cl


def lint_fr(msg: str) -> str:
    for pat, rep in LINT_FR:
        if _re.fullmatch(pat, msg):
            return _re.sub(pat, rep, msg)
    return msg

# ------------------------------------------------------------------------------------------------ export
WINDOW_ORDER = ["evergreen", "décembre-janvier", "avant ramadan", "ramadan", "aïd el-fitr", "avant l'aïd", "été", "rentrée", "automne"]


VAGUE_FR = {1: "1 · À tourner maintenant (saison)", 2: "2 · Avant le Ramadan", 3: "3 · Avant l'Aïd al-Adha", 4: "4 · En réserve (toute l'année)"}


def _window_key(w: str) -> int:
    w = (w or "").lower()
    for i, k in enumerate(WINDOW_ORDER):
        if k in w:
            return i
    return 0


def _entries(items: list[dict]) -> list[dict]:
    res = []
    for rank, e in enumerate(items, 1):
        proj = store.Project(config.OUTPUT_DIR / e["project"]) if e.get("project") else None
        script = proj.script if proj else e.get("script")          # inline script: used when re-exporting from banque.json
        res.append({"rank": rank, "idea": e["idea"], "project": e.get("project"), "script": script, "error": e.get("error")})
    return res


def export(items: list[dict], outdir: Path) -> dict:
    outdir.mkdir(parents=True, exist_ok=True)
    ent = _entries(items)
    store.write_json(outdir / "banque.json", [{"rank": e["rank"], "idea": e["idea"], "script": e["script"]} for e in ent if e["script"]])
    ser = config.series()["series"]
    # CSV overview
    with open(outdir / "banque.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["n°", "titre", "série", "risque", "période de publication", "score", "accroche FR", "accroche darija", "fact-check", "durée estimée (s)", "à valider", "peur ciblée", "vague de tournage"])
        for e in ent:
            i, s = e["idea"], e["script"]
            h = (i.get("hooks") or [{}])[0]
            w.writerow([e["rank"], i["working_title"], ser[i["series"]]["name_fr"], RISK_FR.get(i.get("claim_risk"), i.get("claim_risk")), window_fr(i.get("publish_window")), i.get("score", ""), h.get("fr", ""),
                        h.get("ary", ""), (s or {}).get("factcheck", {}).get("verdict", "—") if s else "ÉCHEC", scr.est_seconds(s) if s else "", i.get("verify", ""), i.get("peur", ""), VAGUE_FR.get(i.get("vague"), "")])
    # Markdown for Jaouad (French)
    L = [f"# Banque de {len(ent)} idées virales + scripts complets", "",
         f"Chef Jaouad · public marocain · généré le {dt.date.today():%d/%m/%Y}. **Brouillons à valider par Jaouad (contenu et formulation) avant tout enregistrement.**", "",
         "## Comment lire ce document",
         "- **Format sans avatar (6 déc. 2026)** : voix off + plans de coupe + **un mot-clé géant par plan** (écrit `à l'écran`), 18 à 26 secondes, **48 mots maximum**. Aucun avatar, aucune synchronisation des lèvres.",
         "- **La voix et la musique sont celles de Jaouad** : il enregistre lui-même et choisit sa musique. Notre vidéo « brouillon » n'a qu'une voix et un son provisoires, juste pour montrer l'idée et le rythme.",
         "- Chaque idée a un **script complet en darija** (mélange avec le français comme il parle), avec un **repère en français** sous chaque phrase (le repère français sert aussi de version française à enregistrer).",
         "- **Risque** : `faible` = sans danger · `moyen` = à vérifier · `élevé` = santé/sécurité, **validation par Jaouad obligatoire**.",
         "- **Vérification** : chaque phrase a été vérifiée par recherche web ; les sources sont listées. `validé` = OK · `à revoir (corrigé)` = corrigé, à relire · `bloqué` = ne pas utiliser en l'état.",
         "- Toutes les températures sont en °C, les unités métriques, les prix en dirhams (aucun prix n'est inventé).",
         "- Il peut **reformuler avec ses propres mots** : c'est son avis d'expert qui prime.",
         "- **Étude de marché (6 déc. 2026)** : les accroches sont des **affirmations ou des phrases entre guillemets** (jamais une question) ; chaque idée cible **une peur** (artificiel, santé, fraude, gaspillage…) et propose **un plan réel à filmer** (étiquette, produit, geste) : les images IA ne servent jamais de preuve.",
         "- **Fin de vidéo = partage WhatsApp** ; la question qui engageait la discussion est devenue le **commentaire à épingler**.",
         f"- **Origine des vérifications** : {sum(1 for e in ent if e['script'] and 'Rédigé et vérifié par Claude' not in ((e['script'].get('factcheck') or {}).get('note') or ''))} scripts ont passé le vérificateur automatique ; "
         f"{sum(1 for e in ent if e['script'] and 'Rédigé et vérifié par Claude' in ((e['script'].get('factcheck') or {}).get('note') or ''))} ont été rédigés et vérifiés par Claude avec recherche web. "
         "Les sources sont listées dans chaque fiche.",
         "- **⚠️ Points à vérifier en priorité** : affirmations marquées `partiel` / `non étayé` / `pratique risquée` (une « croyance fausse » dans une vidéo *Vrai ou Faux* est celle que la vidéo démonte).", ""]
    L += ["## Calendrier de publication", "", "| Fenêtre | Idées |", "|---|---|"]
    by_w: dict[str, list[int]] = {}
    for e in ent:
        by_w.setdefault(window_fr(e["idea"].get("publish_window")), []).append(e["rank"])
    for w_, nums in sorted(by_w.items(), key=lambda kv: _window_key(kv[0])):
        L.append(f"| {w_} | {', '.join('#%02d' % n for n in nums)} |")
    L += ["", "## Ordre de tournage conseillé", ""]
    for v, lab in VAGUE_FR.items():
        mine = [e for e in ent if e["idea"].get("vague") == v]
        if not mine:
            continue
        L += [f"**{lab}**", ""]
        for e in mine:
            L.append(f"- **#{e['rank']:02d}** {e['idea']['working_title']}  _({ser[e['idea']['series']]['name_fr']} · {e['idea'].get('peur', '')})_")
        L.append("")
    if not any(e["idea"].get("vague") for e in ent):      # banks without waves: best score first
        L += ["_(par score décroissant)_", ""]
        for e in ent[:10]:
            L.append(f"- **#{e['rank']:02d}** {e['idea']['working_title']}  _({ser[e['idea']['series']]['name_fr']}, {e['idea'].get('publish_window', '')})_")
        L.append("")
    for key, sdef in ser.items():
        mine = [e for e in ent if e["idea"]["series"] == key]
        if not mine:
            continue
        L += [f"## {sdef['name_fr']}  ({len(mine)} idées)", f"_{sdef['promise']}_", ""]
        for e in mine:
            L += _entry_md(e)
    (outdir / "banque.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    return {"entries": len(ent), "scripted": sum(1 for e in ent if e["script"]), "dir": str(outdir)}


def _entry_md(e: dict) -> list[str]:
    i, s = e["idea"], e["script"]
    L = [f"### #{e['rank']:02d} · {i['working_title']}", "",
         f"`risque : {RISK_FR.get(i.get('claim_risk'), i.get('claim_risk'))}` · `période : {window_fr(i.get('publish_window'))}`" + (f" · `score : {i['score']}`" if i.get("score") is not None else "")
         + (f" · `durée ≈ {scr.est_seconds(s)} s`" if s else ""), "",
         f"**Pourquoi ça marche au Maroc :** {i.get('why_it_works', '')}", "", f"**Promesse :** {i.get('angle', '')}", ""]
    if i.get("statut"):
        L += [f"**Statut :** {i['statut']}", ""]
    if i.get("peur"):
        L += [f"**Peur ciblée :** {i['peur']}" + (f" · **vague :** {VAGUE_FR.get(i.get('vague'), '')}" if i.get("vague") else ""), ""]
    if i.get("preuve_reelle"):
        L += [f"**Plan réel à filmer (1 plan) :** {i['preuve_reelle']}", ""]
    hooks = i.get("hooks") or []
    if hooks:
        L.append("**Anciennes accroches (avant l'étude de marché : souvent des questions, à reformuler en affirmation)**")
        for h in hooks:
            L.append(f"- FR : {h.get('fr', '')}  \n  DAR : {h.get('ary', '')}")
        L.append("")
    if not s:
        return L + [f"> ⚠️ Script non généré ({e.get('error')}).", ""]
    fc = s.get("factcheck") or {}
    ht = s.get("hook_title") or {}
    L += [f"**Titre à l'écran :** {ht.get('fr', '')} / {ht.get('ary', '')}", "", "**Script complet**", ""]
    fr = s.get("fr_reference") or []
    for n_, sc in enumerate(s["scenes"], 1):
        who = "avatar" if sc["visual"] == "avatar" else "plan"
        L.append(f"{n_}. _({who})_ {scr.strip_tags(sc['text'])}")
        if n_ - 1 < len(fr):
            L.append(f"   - repère FR : {fr[n_ - 1]}")
        if sc.get("on_screen"):
            L.append(f"   - à l'écran : `{sc['on_screen']}`")
    L += ["", f"**Vérification :** `{VERDICT_FR.get(fc.get('verdict'), 'non vérifié')}`" + (f" — {note_fr(fc['note'])}" if note_fr(fc.get("note")) else "")]
    for c in fc.get("claims", []):
        cl = _claim_fr(c, fr)
        nf = note_fr(c.get("note"))
        L.append(f"- [{STATUS_FR.get(c.get('status'), c.get('status'))}] {cl}" + (f" — {nf}" if nf else ""))
    weak = [c for c in fc.get("claims", []) if c.get("status") in ("partly", "unsupported", "risky", "false")]
    if weak:
        L += ["", f"⚠️ **{len(weak)} point(s) à vérifier en priorité** (voir les statuts ci-dessus)."]
    issues = [i for i in fc.get("issues", []) if not is_english(i)]
    if issues:
        L += ["", "Points relevés : " + " ; ".join(issues)]
    if fc.get("required_disclaimer"):
        L += ["", f"À ajouter en description : {fc['required_disclaimer']}"]
    if fc.get("sources"):
        L += ["", "Sources : " + " · ".join(fc["sources"][:4])]
    if i.get("commentaire_epingle"):
        L += ["", f"**Commentaire à épingler :** {i['commentaire_epingle']}"]
    if i.get("verify"):
        L += ["", f"**À faire valider par Jaouad :** {i['verify']}"]
    w = (s.get("lint") or {}).get("warnings") or []
    if w:
        L += ["", "Remarques automatiques : " + " ; ".join(lint_fr(x) for x in w)]
    return L + ["", "---", ""]


def load_bank(path: Path, lang: str | None = None, ranks: list[int] | None = None) -> int:
    """Recreate projects (pending approval) from banque.json: output/ is ephemeral, the bundle is what you keep.

    lang="fr": the spoken text becomes the French reference line of each scene (draft voice-over in French, subtitles stay language-neutral).
    ranks: only these bank numbers (default: all 50)."""
    n = 0
    for e in json.loads(Path(path).read_text(encoding="utf-8")):
        if ranks and e["rank"] not in ranks:
            continue
        s = e["script"]
        if lang == "fr":
            fr = s.get("fr_reference") or []
            if len(fr) != len(s["scenes"]):
                raise SystemExit(f"bank #{e['rank']:02d}: fr_reference has {len(fr)} lines for {len(s['scenes'])} scenes")
            s = json.loads(json.dumps(s))
            for sc, line in zip(s["scenes"], fr):
                sc["text"] = line
            s["language"] = "fr"
        proj = store.Project.create(s.get("title") or e["idea"]["working_title"])
        s["approval"] = "pending" if s.get("approval") != "blocked" else "blocked"
        proj.save_script(s)
        proj.mark("script")
        scr.review_file(proj)
        errors, _ = scr.lint(s)
        if errors:
            print(f"  ! bank #{e['rank']:02d} ({s['language']}) to fix before approval: " + "; ".join(errors))
        n += 1
    return n


def site_json(bundle: Path, out: Path) -> int:
    """Slim data file for the reading page (docs/bank/site): one record per line, no b-roll prompts."""
    ser = config.series()["series"]
    recs = []
    for e in json.loads(Path(bundle).read_text(encoding="utf-8")):
        i, s = dict(e["idea"]), e["script"]
        i["series_fr"] = ser[i["series"]]["name_fr"]
        i["publish_window"] = window_fr(i.get("publish_window"))
        keep = {k: s.get(k) for k in ("title", "hook_title", "fr_reference", "factcheck", "language")}
        keep["scenes"] = [{k: sc.get(k) for k in ("role", "visual", "text", "on_screen")} for sc in s["scenes"]]
        fc = keep.get("factcheck") or {}
        keep["factcheck"] = {k: fc.get(k) for k in ("verdict", "claims", "issues", "required_disclaimer", "sources", "note")}
        keep["factcheck"]["note"] = note_fr(fc.get("note"))
        keep["factcheck"]["issues"] = [i for i in (fc.get("issues") or []) if not is_english(i)]
        keep["factcheck"]["claims"] = [{"status": c.get("status"), "claim": _claim_fr(c, s.get("fr_reference") or []), "note": note_fr(c.get("note"))}
                                       for c in (fc.get("claims") or [])]
        recs.append({"rank": e["rank"], "idea": {k: i.get(k) for k in ("id", "series", "series_fr", "working_title", "angle", "why_it_works", "hooks",
                                                                          "claim_risk", "verify", "publish_window", "score", "peur", "preuve_reelle",
                                                                          "commentaire_epingle", "vague", "statut")}, "script": keep})
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in recs) + "\n]\n", encoding="utf-8")
    return len(recs)
