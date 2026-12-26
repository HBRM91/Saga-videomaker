"""Catalogue of REAL pack formats and sizes (docs/products/<category>.json) and the search that feeds it.

Every size says where it comes from. `verified` = a page states it and the quote is kept; `derived` = computed or
borrowed, with the method; `unverified` = nobody found it, so no number is written. The pipeline takes sizes only from
here: a shot cannot type its own.
"""
from __future__ import annotations

import collections
import html
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

from . import config, store

BASIS = ("verified", "derived", "unverified")
DIMS = ("height", "width", "depth", "diameter", "length", "opening", "inner_depth")
NOUNS = {"brick": "upright rectangular carton", "bottle": "bottle", "jerrycan": "jerrycan with a handle", "jar": "jar", "can": "round metal can",
         "cup": "small cup", "sachet": "flat small sachet", "pouch": "soft pouch", "box": "box", "block": "block", "ball": "round ball",
         "bag": "bag", "tray": "shallow tray", "object": "object"}
HAND = "reperes/main-adulte"                 # the yardstick the prompt and the checklist compare to
SEARCH_URL = "https://search.openfoodfacts.org/search"
AGENT = "saga-videomaker/1.0"


def folder() -> Path:
    return config.ROOT / "docs" / "products"


def categories() -> list[str]:
    return sorted(p.stem for p in folder().glob("*.json"))


def _nums(text: str) -> set[float]:
    return {float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", str(text))}


def _quoted(value_mm: float, quote: str) -> bool:
    """Is this size written in the quote, in mm, cm or metres?"""
    found = _nums(quote)
    return any(abs(n - v) <= max(v * 0.005, 0.001) for v in (value_mm, value_mm / 10, value_mm / 1000) for n in found)


def _volume_ml(size: dict) -> float | None:
    h = size.get("height") or size.get("length")
    if size.get("diameter") and h:
        return size["diameter"] ** 2 * h / 1000
    if size.get("width") and size.get("depth") and h:
        return size["width"] * size["depth"] * h / 1000
    return None


def validate_format(f: dict) -> list[str]:
    err = []
    if f.get("pack") not in NOUNS:
        err.append(f"pack must be one of {', '.join(NOUNS)}")
    basis, size = f.get("size_basis"), f.get("size_mm") or {}
    if basis not in BASIS:
        return err + [f"size_basis must be one of {', '.join(BASIS)}"]
    if basis == "unverified":
        return err + (["an unverified size carries no numbers: remove size_mm"] if size else [])
    if not size or any(k not in DIMS or not isinstance(v, (int, float)) or v <= 0 for k, v in size.items()):
        return err + [f"size_mm needs positive numbers among {', '.join(DIMS)}"]
    if not str(f.get("size_url", "")).startswith("http") or not str(f.get("size_quote", "")).strip():
        err.append(f"'{basis}' size needs size_url and size_quote (copied from that page)")
    if basis == "derived" and not str(f.get("size_method", "")).strip():
        err.append("'derived' size needs size_method: how it was obtained")
    if basis == "verified":
        missing = [f"{k}={v}" for k, v in size.items() if not _quoted(v, f.get("size_quote", ""))]
        if missing:
            err.append(f"not written in the quote: {', '.join(missing)} mm (mark it derived and say how)")
    vol, net, unit = _volume_ml(size), f.get("net_value"), f.get("net_unit")
    if vol and net and unit in ("ml", "L", "g", "kg") and f.get("pack") != "object":
        net_ml = net * (1000 if unit in ("L", "kg") else 1)
        if vol < net_ml * (0.95 if unit in ("ml", "L") else 0.6):
            err.append(f"impossible: the outer size holds about {vol:.0f} ml, less than the {net} {unit} inside")
        if unit in ("ml", "L") and vol > net_ml * 6:
            err.append(f"implausible: outer size of {vol:.0f} ml for {net} {unit}")
    return err


def validate_category(c: dict) -> list[str]:
    err = [f"missing '{k}'" for k in ("slug", "category_fr", "formats", "searched_on") if not c.get(k)]
    if "brands_seen" not in c:
        err.append("missing 'brands_seen' (empty list if none)")
    seen = set()
    for f in c.get("formats", []):
        ident = f.get("id")
        if not ident or ident in seen or not f.get("label_fr"):
            err.append(f"format id/label_fr missing or repeated: {ident}")
        seen.add(ident)
        if f.get("net_value") and not str(f.get("net_url", "")).startswith("http"):
            err.append(f"{ident}: net content needs net_url")
        err += [f"{ident}: {e}" for e in validate_format(f)]
    return err


def load(slug: str) -> dict:
    p = folder() / f"{slug}.json"
    if not re.fullmatch(r"[a-z0-9-]+", str(slug)) or not p.exists():
        raise SystemExit(f"'{slug}' is not in the product catalogue: search it first (`saga product search`), "
                         f"then write {folder() / (str(slug) + '.json')}. Known: {', '.join(categories()) or 'none'}")
    c = json.loads(p.read_text(encoding="utf-8"))
    err = validate_category(c)
    if err:
        raise SystemExit(f"catalogue '{slug}' is invalid:\n  - " + "\n  - ".join(err))
    return c


def get(ref: str) -> tuple[dict, dict]:
    """'lait-uht/brique-1l' -> (category, format)."""
    slug, _, ident = str(ref).partition("/")
    c = load(slug)
    for f in c["formats"]:
        if f["id"] == ident:
            return c, f
    raise SystemExit(f"no format '{ident}' in {slug}: {', '.join(f['id'] for f in c['formats'])}")


OUTER = ("height", "width", "depth", "diameter", "length")        # `opening` and `inner_depth` are not how big it looks


def longest(f: dict) -> float | None:
    values = [v for k, v in (f.get("size_mm") or {}).items() if k in OUTER]
    return max(values) if values else None


def _against_hand(mm: float) -> str:
    try:
        hand = longest(get(HAND)[1])
    except SystemExit:
        return ""
    if not hand:
        return ""
    r = mm / hand
    for limit, words in ((0.2, "less than a quarter of the length of an adult hand"), (0.4, "about a third of the length of an adult hand"),
                         (0.65, "about half the length of an adult hand"), (0.85, "a little shorter than an adult hand"),
                         (1.15, "about as long as an adult hand"), (1.45, "a little longer than an adult hand"),
                         (1.8, "about one and a half times the length of an adult hand"), (2.3, "about twice the length of an adult hand")):
        if r <= limit:
            return words
    return "much bigger than an adult hand"


def _footprint(size: dict) -> float:
    return max(size.get(k, 0) for k in ("width", "depth", "diameter", "length"))


def shape_words(f: dict) -> str:
    size = f.get("size_mm") or {}
    h, w = size.get("height"), _footprint(size)
    if size.get("length") and size.get("diameter"):
        return "long and thin" if size["length"] >= 3 * size["diameter"] else ""
    if f.get("pack") in ("sachet", "pouch") and h and w and not size.get("depth"):
        # a flat pack can lie or stand: never call it tall
        return "a long flat rectangle" if max(h, w) >= 2.5 * min(h, w) else "a flat rectangle, a bit longer than it is wide" if max(h, w) >= 1.15 * min(h, w) else "a flat square"
    if not h or not w:
        return ""
    r = h / w
    return ("much taller than it is wide" if r >= 2.5 else "taller than it is wide" if r >= 1.3 else "about as tall as it is wide" if r >= 0.75
            else "lower than it is wide" if r >= 0.4 else "low and flat")


def _thickness(mm: float) -> str:
    return ("thinner than a pencil" if mm <= 8 else "about as thick as a pencil" if mm <= 13
            else "about as thick as a thumb" if mm <= 24 else "")


def _upright(size: dict) -> bool:
    """It stands, so its height is how big it looks (a plate, a board or a loaf does not)."""
    return bool(size.get("height")) and size["height"] >= 0.6 * _footprint(size)


def _compare(a: tuple[str, dict, dict], b: tuple[str, dict, dict]) -> str:
    """a, b = (name, format, category). Standing things by height, others by longest side; a stick seen end-on by thickness."""
    ends = [set(f["size_mm"]) == {"diameter"} and c["slug"] != "reperes" for _n, f, c in (a, b)]
    sizes = [a[1]["size_mm"], b[1]["size_mm"]]
    if any(ends):
        if not all(s.get("diameter") for s in sizes):
            return ""
        adj, more, values = "thick", "thicker", [s["diameter"] for s in sizes]
    elif all(_upright(s) for s in sizes):
        adj, more, values = "tall", "taller", [s["height"] for s in sizes]
    else:
        values = [longest(a[1]), longest(b[1])]
        adj, more = ("long", "longer") if any(s.get("length") for s in sizes) else ("big", "bigger")
    (p, big), (q, small) = sorted(zip(values, (a[0], b[0])), key=lambda v: -v[0])
    r = p / q
    how = (f"about as {adj} as" if r < 1.15 else f"a bit {more} than" if r < 1.4 else f"one and a half times as {adj} as" if r < 1.8
           else f"about twice as {adj} as" if r < 2.5 else f"far {more} than")
    return f"The {big} is {how} the {small}"


def scale_sentence(refs: list[str]) -> str:
    """Size in words only: digits in an image prompt tend to come back as painted measurements."""
    parts, sized = [], []
    for ref in refs:
        c, f = get(ref)
        size, big = f.get("size_mm") or {}, longest(f)
        if not big:
            continue
        name = f.get("name_en") or NOUNS[f["pack"]]
        product_stick = f["pack"] == "object" and c["slug"] != "reperes" and size.get("diameter")
        if product_stick and set(size) == {"diameter"}:
            said = [_thickness(size["diameter"])]        # the end of a stick in close-up: only its thickness means something
        else:
            hand = _against_hand(big)
            if hand and shape_words(f) and big != size.get("height") and not size.get("length"):
                hand = "its widest side " + hand
            said = [shape_words(f), hand] + ([_thickness(size["diameter"])] if product_stick else [])
        said = [x for x in said if x]
        if said:
            parts.append(f"The {name} is {', '.join(said)}")
        sized.append((name, f, c))
    if len(sized) == 2:
        parts.append(_compare(*sized))
    return ". ".join(x for x in parts if x)


def size_fr(ref: str) -> str:
    """For the person approving: the sourced size, or that there is none."""
    _c, f = get(ref)
    size = f.get("size_mm")
    if not size:
        return f"{f['label_fr']} : taille non vérifiée, à juger à l'œil"
    nom = {"height": "h", "width": "l", "depth": "p", "diameter": "Ø", "length": "long.", "opening": "ouverture", "inner_depth": "prof. utile"}
    dims = " × ".join(f"{nom[k]} {v / 10:g} cm".replace(".", ",") if k != "length" else f"{nom[k]} " + f"{v / 10:g} cm".replace(".", ",") for k, v in size.items())
    state = "vérifié" if f["size_basis"] == "verified" else "estimé, au plus" if f.get("upper_bound") else "estimé"
    return f"{f['label_fr']} : {dims} ({state})"


# ------------------------------------------------------------------------------------------ search
def _off(query: str, page: int) -> dict:
    url = SEARCH_URL + "?" + urllib.parse.urlencode({"q": query, "page": page, "page_size": 100,
                                                     "fields": "code,product_name,brands,quantity,product_quantity,product_quantity_unit"})
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=40) as r:
        return json.load(r)


def search_formats(query: str, pages: int = 3, fetch=_off) -> dict:
    """Net contents sold, from Open Food Facts. Moroccan barcodes (611) come first. Dimensions are NOT in that database."""
    hits, total = [], 0
    for page in range(1, pages + 1):
        data = fetch(query, page)
        total, batch = data.get("count", 0), data.get("hits", [])
        hits += batch
        if len(batch) < 100:
            break
    morocco = [h for h in hits if str(h.get("code", "")).startswith("611")]

    def nets(rows):
        c = collections.Counter((round(float(h["product_quantity"])), h.get("product_quantity_unit") or "g")
                                for h in rows if str(h.get("product_quantity") or "").replace(".", "", 1).isdigit())
        return [{"value": v, "unit": u, "products": n} for (v, u), n in c.most_common(8)]

    brands = collections.Counter(b.split(":")[-1].strip() for h in (morocco or hits)
                                 for b in (h.get("brands") if isinstance(h.get("brands"), list) else str(h.get("brands") or "").split(",")) if b)
    return {"query": query, "total": total, "read": len(hits), "moroccan": len(morocco),
            "formats_morocco": nets(morocco), "formats_all": nets(hits), "brands": [b for b, _n in brands.most_common(25) if b],
            "source": SEARCH_URL + "?" + urllib.parse.urlencode({"q": query}),
            "examples": [f"https://world.openfoodfacts.org/product/{h['code']}" for h in (morocco or hits)[:5] if h.get("code")]}


def save_search(slug: str, result: dict) -> Path:
    out = folder() / "_search" / f"{slug}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    store.write_json(out, result)
    return out


# ------------------------------------------------------------------------------------------ check the sources
def _text_of(url: str) -> str:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=30) as r:
        kind, body = r.headers.get("Content-Type", ""), r.read(3_000_000)
    if "html" not in kind and "text" not in kind and "json" not in kind:
        raise ValueError(f"not a text page ({kind or 'unknown type'})")
    text = body.decode("utf-8", "replace")
    return html.unescape(re.sub(r"<[^>]+>", " ", text))


def _norm(t: str) -> str:
    return re.sub(r"[^0-9a-zàâäçéèêëîïôöùûü]+", " ", t.lower()).strip()


def check_online(c: dict, fetch=_text_of) -> list[str]:
    """Open each cited page and look for the quote. A report, not a gate: many shops render pages in the browser."""
    out, cache = [], {}
    for f in c.get("formats", []):
        for kind in ("net", "size"):
            url, quote = f.get(f"{kind}_url"), f.get(f"{kind}_quote")
            if not url or not quote:
                continue
            try:
                if url not in cache:
                    cache[url] = _norm(fetch(url))
                pieces = [_norm(x) for x in re.split(r"\[?(?:\.\.\.|…)\]?", quote) if _norm(x)]     # "..." marks a cut
                state = "confirmed" if pieces and all(x in cache[url] for x in pieces) else "QUOTE NOT FOUND"
            except Exception as e:                                        # noqa: BLE001 - any failure is only reported
                state = f"unreachable ({type(e).__name__})"
            out.append(f"{f['id']} {kind}: {state}  {url}")
    return out
