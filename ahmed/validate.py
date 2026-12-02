#!/usr/bin/env python3
"""Validate Radar Ahmed data. Usage: validate.py topics FILE...   |   validate.py news FILE [--min 10]"""
import json
import re
import sys
from pathlib import Path

AR = re.compile(r"[؀-ۿ]")
FUSHA = re.compile(r"(?<![؀-ۿ])(لأن|سوف|الذي|الذين|حيث أن|هل|يمكن أن|لكن)(?![؀-ۿ])")
ADVICE = re.compile(r"\b(achetez|vendez|garanti[es]?|rendement assuré|sans risque|100 ?% sûr)\b|(?<![؀-ۿ])(شري|بيع|مضمون)(?![؀-ۿ])", re.I)
BADUNIT = re.compile(r"°\s?F\b|\b\d+\s?(oz|lbs?)\b")
URL = re.compile(r"^https://[^\s]+\.[^\s]+$")
GROUPS = {"energie", "finance_verte", "economie_maroc", "marches", "monde_tech"}
CATS = {"maroc_eco", "marches", "energie_verte", "finance_verte", "tech", "recherche", "asie", "monde"}
err, warn = [], []


def bi(path, o, minw=0, maxw=10**6):
    """o must be {'fr','ary'}; ary must be Arabic script."""
    if not isinstance(o, dict) or not o.get("fr") or not o.get("ary"):
        err.append(f"{path}: needs non-empty fr and ary"); return
    fr, ary = o["fr"], o["ary"]
    if len(AR.findall(ary)) < 0.45 * len(re.sub(r"[\s\d\W]", "", ary)):
        err.append(f"{path}: ary is not mostly Arabic script")
    if FUSHA.search(ary):
        warn.append(f"{path}: fusha word in Darija ({FUSHA.search(ary).group(0)})")
    n = len(fr.split())
    if not minw <= n <= maxw:
        warn.append(f"{path}: {n} words in fr (expected {minw}-{maxw})")
    for t in (fr, ary):
        if BADUNIT.search(t):
            err.append(f"{path}: non-metric unit")
        if ADVICE.search(t):
            err.append(f"{path}: investment-advice wording ({ADVICE.search(t).group(0)})")


def topics(files):
    seen, ids = set(), set()
    for f in files:
        for t in json.loads(Path(f).read_text(encoding="utf-8")):
            p = t.get("id", "?")
            if p in ids:
                err.append(f"{p}: duplicate id")
            ids.add(p)
            if t.get("group") not in GROUPS:
                err.append(f"{p}: bad group {t.get('group')}")
            if not set(t.get("scope", [])) <= {"maroc", "global"} or not t.get("scope"):
                err.append(f"{p}: bad scope")
            for k in ("title", "hook"):
                bi(f"{p}.{k}", t.get(k), 1, 25)
            bi(f"{p}.explainer", t.get("explainer"), 90, 190)
            for k in ("morocco", "global", "watch"):
                bi(f"{p}.{k}", t.get(k), 8, 90)
            kf = t.get("key_facts", [])
            if not 3 <= len(kf) <= 5:
                err.append(f"{p}: key_facts must be 3-5 (got {len(kf)})")
            for i, x in enumerate(kf):
                bi(f"{p}.key_facts[{i}]", x.get("fact"), 3, 60)
                if not URL.match(x.get("source", "")):
                    err.append(f"{p}.key_facts[{i}]: source must be an https URL")
                if not x.get("as_of"):
                    err.append(f"{p}.key_facts[{i}]: as_of missing")
            if not 2 <= len(t.get("angles", [])) <= 4:
                err.append(f"{p}: angles must be 2-4")
            if t.get("risk") not in ("low", "medium", "high"):
                err.append(f"{p}: bad risk")
            src = t.get("sources", [])
            if len(src) < 3 or not all(URL.match(s.get("url", "")) for s in src):
                err.append(f"{p}: need >= 3 sources with https URLs")
            if not t.get("verify"):
                err.append(f"{p}: verify note missing")
            if t.get("title", {}).get("fr", "").lower() in seen:
                err.append(f"{p}: duplicate title")
            seen.add(t.get("title", {}).get("fr", "").lower())
    print(f"{len(ids)} topics checked")


def news(f, minimum=10):
    d = json.loads(Path(f).read_text(encoding="utf-8"))
    items = d.get("items", [])
    if not re.match(r"\d{4}-\d{2}-\d{2}$", d.get("date", "")):
        err.append("date missing/invalid")
    if len(items) < minimum:
        err.append(f"{len(items)} items, need {minimum}")
    urls, heads = set(), set()
    for it in items:
        p = it.get("id", "?")
        if it.get("category") not in CATS:
            err.append(f"{p}: bad category")
        if it.get("scope") not in ("maroc", "global"):
            err.append(f"{p}: bad scope")
        if it.get("kind") not in ("news", "research", "data"):
            err.append(f"{p}: bad kind")
        bi(f"{p}.headline", it.get("headline"), 3, 20)
        bi(f"{p}.summary", it.get("summary"), 18, 90)
        bi(f"{p}.why_it_matters", it.get("why_it_matters"), 8, 60)
        s = it.get("source", {})
        if not URL.match(s.get("url", "")) or not s.get("name") or not re.match(r"\d{4}-\d{2}(-\d{2})?$", s.get("published", "")):
            err.append(f"{p}: source needs name, https url, published date")
        if s.get("url") in urls:
            err.append(f"{p}: same source URL used twice")
        urls.add(s.get("url"))
        h = it.get("headline", {}).get("fr", "").lower()
        if h in heads:
            err.append(f"{p}: duplicate headline")
        heads.add(h)
        if not it.get("post_idea"):
            err.append(f"{p}: post_idea missing")
    cats = [i.get("category") for i in items]
    if sum(i.get("scope") == "maroc" for i in items) < 4:
        warn.append("fewer than 4 Morocco items")
    for need in ("recherche", "asie", "tech"):
        if need not in cats:
            warn.append(f"no '{need}' item in today's mix")
    print(f"{len(items)} news items checked")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("topics", "news"):
        sys.exit(__doc__)
    topics(sys.argv[2:]) if sys.argv[1] == "topics" else news(sys.argv[2], 10)
    for w in warn:
        print("warning", w)
    for e in err:
        print("ERROR  ", e)
    print("OK" if not err else f"{len(err)} error(s)")
    sys.exit(1 if err else 0)
