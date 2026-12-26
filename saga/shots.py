"""Product fiches, shot specs, the physics linter and the yes/no checklist built from a shot.

A fiche is what we learned about a REAL product by reading about it (format, material, size, look, what not to copy).
Only its words reach the image model; no photo of a commercial product ever does.
Pack formats and sizes come from the catalogue (saga/products.py): a shot names a format, it never types a size.

What the linter can and cannot do: it checks what the spec declares and how the prompt is worded. It cannot see the
picture. The checklist and the human approval of the contact sheet are the real check.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from . import config, products, store

MODES = ("still", "i2v", "real")
CAMERAS = ("push_in", "pull_out", "pan_left", "pan_right", "static")
ACTIONS = ("camera", "steam", "flame", "bubbles", "pour", "slow_hand")
HAND_MOVES = {"turn": "turns", "slide": "slides", "lift": "lifts", "tilt": "tilts"}
BASIS = ("verified", "derived")          # anything else (or nothing) counts as unverified
NEGATIVE = "no text, no letters, no numbers, no logo, no brand marks, no faces"
MOTION_MAX_S = 5

# things that carry writing: the generator turns them into pseudo-text even when asked to blur them
TEXT_SURFACES = re.compile(
    r"\b(?:label(?:s|l?ed)?|ingredients? (?:list|panel)|nutrition(?:al)? (?:table|facts|panel)|printed|(?<!rubber )bands?|dials?|gauges?|screens?|"
    r"signs?(?! of\b)|price ?tags?|receipts?|newspapers?|magazines?|(?:recipe |cook)?books?|calendars?|packaging text|barcodes?|writing|words|lettering|"
    r"logos?|menus?|chalkboards?|blackboards?|whiteboards?|posters?|displays?|stickers?|thermometers?)\b", re.I)
# phrases that only say something is absent are removed before matching
NEGATED = re.compile(
    r"\b(?:no|without|never)\s+(?:(?:any|a|an|visible|readable|legible)\s+)*[\w-]+(?:\s+(?:text|marks?|names?|list))?"
    r"(?:\s*,?\s+(?:or|nor)\s+(?:(?:any|a|an)\s+)?[\w-]+)*|\bunlabell?ed\b|\blabel-free\b|\bunbranded\b", re.I)
POUR_WORDS = re.compile(r"\b(?:pour(?:s|ing|ed)?|streams?|flow(?:s|ing)?|drip(?:s|ping)?|drizzl\w+)\b", re.I)
# words that end a noun phrase; "(?![\w-])" so that "one-litre" or "two-door" do not count as "one" or "two"
_STOP = r"(?:beside|next|near|behind|with|of|and|on|to|from|by|under|above|a|an|the|one|two|three)(?![\w-])"
_WORD = r"(?:\s+(?!" + _STOP + r")[\w-]+)"
_DET = r"(?:a|an|the|its|one|two|three)(?![\w-])"
_CONTAINER = r"drawer|box|jar|bag|pouch|sachet|cupboard|cabinet|tin|container|fridge|freezer"
# greedy on purpose: in "the open cupboard drawer" the container is the drawer, the last word of the phrase
CONTAIN_WORDS = re.compile(r"\b(?:inside|into|stored in|fitted in)\b(?:\s+" + _DET + r")?(?P<after>" + _WORD + r"{0,6})"
                           r"|\b(?:in|within)\s+" + _DET + _WORD + r"{0,6}\s+(?P<noun>" + _CONTAINER + r")(?:s|es)?\b", re.I)
LYING_WORDS = re.compile(r"\b(?:lying|lies|laid|on (?:its|their) sides?)\b", re.I)
HAND_WORDS = re.compile(r"\b(?:hands?|fingers?|palms?|thumbs?)\b", re.I)
FRENCH = re.compile(r"\b(?:le|la|les|une|des|du|dans|avec|sur|sous|et|vers|puis)\b", re.I)
PLAIN = re.compile(r"^[a-z]+(?:[ -][a-z]+){0,3}$")      # a subject or object name: a few plain English words

BRANDS_EXTRA = ("Alsa", "Danette", "Danone", "Jaouda", "Chergui", "Copag", "Dari", "Aïcha", "Tetra Pak", "Nescafé", "Nestlé", "Yoplait", "Activia",
                "Coca-Cola", "Pepsi", "Nutella", "Lipton", "Kiri", "La Vache qui rit", "Oulmès", "Sidi Ali", "Sultan", "Idéal", "Lesieur", "Al Itkane",
                "Fandy", "Bimo", "Henry's", "Maggi", "Knorr", "Huilor", "Oued Souss", "Ferrero", "La Pâtelière")
CAPITALISED_ONLY = {"ideal", "sultan", "centrale", "tria"}     # ordinary words unless written with a capital
# brands that are also everyday words or places: matched only as written, and not as the first word of a sentence
EVERYDAY = {"next", "star", "national", "cook", "sol", "lion", "vital", "atlas", "viva", "massa", "victoria", "president",
            "mario", "princes", "marrakech", "doha", "caravane", "cristal", "la vache", "familia", "olivette"}


def _plain(text: str) -> str:
    """Accents, apostrophes, hyphens and repeated spaces removed (case kept)."""
    t = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return re.sub(r"[\s\-_.’']+", " ", t)


def brand_names(extra: list[str] | None = None) -> list[str]:
    studio = store.read_json(config.ROOT / "docs" / "studio" / "studio.json", {}) or {}
    found: list[str] = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "marques_a_eviter":
                    found.extend(v)
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(studio)
    return sorted(set(found) | set(BRANDS_EXTRA) | set(extra or []))


def brands_in(text: str, extra: list[str] | None = None) -> list[str]:
    hay, out = _plain(text), []
    for b in brand_names(extra):
        name = _plain(b).strip()
        flags = 0 if name.lower() in CAPITALISED_ONLY | EVERYDAY else re.I
        if flags == 0:
            name = name[:1].upper() + name[1:]
        start = r"(?<!^)(?<![.!?] )" if name.lower() in EVERYDAY else ""
        if name and re.search(rf"{start}(?<![A-Za-z0-9]){re.escape(name)}(?![A-Za-z0-9])", hay, flags):
            out.append(b)
    return out


def writing_surface(text: str) -> str | None:
    m = TEXT_SURFACES.search(NEGATED.sub(" ", text))
    return m.group(0) if m else None


# ------------------------------------------------------------------------------------------ fiches
def fiche_path(slug: str) -> Path:
    return config.ROOT / "docs" / "fiches" / f"{slug}.json"


def validate_fiche(f: dict) -> list[str]:
    err = [f"missing '{k}'" for k in ("slug", "category_fr", "format", "material", "content_look", "prompt_block", "sources", "searched_on") if not f.get(k)]
    if "brands_seen" not in f:
        err.append("missing 'brands_seen': list the brand names met while searching (empty list if none)")
    if not any(str(s.get("url", "")).startswith("http") for s in f.get("sources", []) if isinstance(s, dict)):
        err.append("needs at least one source url (search the real product first)")
    if f.get("dims_cm"):
        err.append("remove dims_cm: sizes live in the product catalogue (docs/products), one place only")
    block = f.get("prompt_block", "")
    brands = brands_in(block, f.get("brands_seen"))
    if brands:
        err.append(f"prompt_block names a brand: {', '.join(brands)}")
    if writing_surface(block):
        err.append("prompt_block describes a surface with writing on it")
    return err


def load_fiche(slug: str) -> dict:
    p = fiche_path(slug)
    if not p.exists():
        raise SystemExit(f"No fiche produit '{slug}' ({p}). Search the real product and write it first.")
    f = json.loads(p.read_text(encoding="utf-8"))
    err = validate_fiche(f)
    if err:
        raise SystemExit(f"fiche '{slug}' is invalid:\n  - " + "\n  - ".join(err))
    return f


# ------------------------------------------------------------------------------------------ formats
def formats_of(shot: dict) -> list[str]:
    f = shot.get("format") or []
    return [f] if isinstance(f, str) else list(f)


def _sized(obj: dict) -> tuple[dict, str | None]:
    """The object with sizes read from the catalogue entry named by `ref`. Returns (object, error)."""
    ident = obj.get("id")
    if any(k in obj for k in ("size_cm", "opening_cm", "depth_cm")):
        return obj, f"{ident}: sizes come from the product catalogue, not from the shot: give ref ('category/format')"
    if not obj.get("ref"):
        return obj, f"{ident}: give ref ('category/format' of the catalogue) so its size is known"
    try:
        _c, f = products.get(obj["ref"])
    except SystemExit as e:
        return obj, f"{ident}: {e}"
    size = {k: v / 10 for k, v in (f.get("size_mm") or {}).items()}
    if not size:
        return obj, f"{ident}: unverified size for {obj['ref']}: it cannot be put inside something"
    out = dict(obj, basis=f["size_basis"], source=f["size_url"])
    long = size.get("length") or size.get("height")
    if size.get("diameter") and long:
        out["size_cm"], out["round"] = [size["diameter"], size["diameter"], long], True
    else:
        three = [size[k] for k in ("length", "width", "depth", "height") if size.get(k)]
        if len(three) == 3:
            out["size_cm"] = three
    out["height_cm"] = size.get("height") or size.get("length")
    out["opening_cm"], out["depth_cm"] = size.get("opening"), size.get("inner_depth")
    out["width_cm"] = size.get("width") if size.get("opening") else None
    return out, None


# ------------------------------------------------------------------------------------------ linter
def _fits(item: dict, box: dict, protrudes: bool = False, pose: str = "upright") -> str | None:
    """None when the item fits, else why not. Item size_cm [a, b, c]; container opening_cm (diameter) and depth_cm."""
    size, opening, depth = item.get("size_cm"), box.get("opening_cm"), box.get("depth_cm")
    if not size or len(size) != 3 or not opening or not depth:
        lacks = ([f"three outer dimensions for {item.get('id')}"] if not size or len(size) != 3 else []) + (
            [f"an opening and an inner depth for {box.get('id')}"] if not opening or not depth else [])
        return f"cannot be checked: the catalogue has no {' and no '.join(lacks)}. Add the sourced figures, or show it outside"
    for name, o in (("item", item), ("container", box)):
        if o.get("basis") not in BASIS or not str(o.get("source", "")).strip():
            return f"unverified {name} size: set basis (verified or derived) and source (url, or how it was derived)"
        if o["basis"] == "verified" and not str(o["source"]).startswith("http"):
            return f"'verified' {name} size needs a source url"
    a, b, c = sorted(float(x) for x in size)
    wide = box.get("width_cm")                                 # a drawer or shelf: a rectangular gap, not a round mouth
    if wide and pose != "lying":                                # standing: its height must clear the drawer
        tall = float(item.get("height_cm") or c)
        rest = sorted([a, b, c])
        rest.remove(min(rest, key=lambda v: abs(v - tall)))
        if tall > float(opening):
            return f"standing, it is {tall:g} cm high and the gap is {opening:g} cm (pose: lying only if the picture shows it lying)"
        if rest[0] > min(float(wide), float(depth)) or rest[1] > max(float(wide), float(depth)):
            return f"footprint {rest[0]:g}x{rest[1]:g} cm does not fit {wide:g}x{depth:g} cm"
        return None
    if wide:
        if a > float(opening) or b > float(wide):
            return f"cross-section {a:g}x{b:g} cm does not pass a gap of {opening:g}x{wide:g} cm"
    else:
        across = max(a, b) if item.get("round") else (a * a + b * b) ** 0.5
        if across > float(opening):
            return f"cross-section {a:g}x{b:g} cm does not pass an opening of {opening:g} cm"
    if c > float(depth):
        if not (protrudes or item.get("protrudes")):
            return f"length {c} cm is more than the depth {depth} cm: it must stick out (protrudes: true) or use a bigger container"
        if box.get("state") == "closed":
            return f"it sticks out ({c} cm in {depth} cm), so the container cannot be closed"
    return None


def motion_for(shot: dict) -> str:
    """The video prompt is built from the action: free text is where impossible moves came from."""
    action, subject = shot.get("action"), shot.get("subject", "")
    still = "Camera static, nothing else moves."
    if action == "camera":
        move = {"push_in": "camera push-in", "pull_out": "camera pull-back", "pan_left": "camera pan to the left", "pan_right": "camera pan to the right"}
        text = f"Slow smooth {move[shot.get('camera', 'push_in')]}. Nothing in the scene moves."
    elif action == "steam":
        text = f"Thin steam rises gently from the {subject}. {still}"
    elif action == "flame":
        text = f"The small flame under the {subject} flickers gently. {still}"
    elif action == "bubbles":
        text = f"Small bubbles rise through the liquid in the {subject}. {still}"
    elif action == "pour":
        p = shot["pour"]
        text = f"A thin steady stream pours from the open {p['from']} into the {p['to']} and the level rises a little. Both keep their shape. {still}"
    else:
        text = f"The hand slowly {HAND_MOVES[shot['move']]} the {subject} a few centimetres. Camera static."
    return text + " One action only. Every object keeps its shape, size and count; nothing appears or disappears."


def lint_shot(shot: dict) -> list[str]:
    err: list[str] = []
    mode = shot.get("mode")
    if mode not in MODES:
        return [f"mode must be one of {', '.join(MODES)}"]
    if mode == "real":
        return [] if str(shot.get("film_note_fr", "")).strip() else ["a real shot needs film_note_fr (what Jaouad films)"]
    fiche = None
    if shot.get("fiche"):
        try:
            fiche = load_fiche(shot["fiche"])
        except SystemExit as e:
            err.append(str(e))
    elif shot.get("product", True):
        err.append("a product shot names its fiche (set product: false for a shot with no packaged product)")
    banned = list((fiche or {}).get("brands_seen") or [])
    for ref in formats_of(shot):
        try:
            banned += products.get(ref)[0].get("brands_seen") or []
        except SystemExit as e:
            err.append(str(e))
    if shot.get("product", True) and not formats_of(shot):
        err.append("a product shot names its real format: format 'category/id' from the catalogue (`saga product search`)")
    prompt = str(shot.get("still_prompt", ""))
    if len(prompt.split()) < 12:
        err.append("still_prompt is vague: name the exact vessel, material, count, camera and light (12 words or more)")
    if len(FRENCH.findall(prompt)) >= 2:
        err.append("still_prompt must be written in English (the rules below only read English)")
    if shot.get("camera", "push_in") not in CAMERAS:
        err.append(f"camera must be one of {', '.join(CAMERAS)}")
    if shot.get("motion_prompt"):
        err.append("remove motion_prompt: the motion is built from 'action' and 'subject'")
    objects = {o.get("id"): o for o in shot.get("objects", [])}
    names = [str(x) for x in (*objects, shot.get("subject", ""), shot.get("shows_fr", "")) if x]
    brands = brands_in(" ".join([prompt, *names]), banned)
    if brands:
        err.append(f"brand named in a prompt: {', '.join(brands)}")
    word = writing_surface(" ".join([prompt, str(shot.get("subject", "")), *map(str, objects)]))
    if word:
        err.append(f"'{word}' carries writing: use a caption or Jaouad's real footage instead")
    wording = NEGATED.sub(" ", prompt)
    hands = int(shot.get("hands", 0))
    if hands > (1 if mode == "i2v" else 2):
        err.append(f"{hands} hands (max {1 if mode == 'i2v' else 2} for a {mode} shot)")
    if HAND_WORDS.search(wording) and not hands:
        err.append("the prompt shows a hand: declare hands")
    for o in objects.values():
        if o.get("opaque") and o.get("state") == "closed" and o.get("contents_visible"):
            err.append(f"{o.get('id')} is opaque and closed: its contents cannot be visible")
    for c in shot.get("containment", []):
        item, box = objects.get(c.get("item")), objects.get(c.get("into"))
        if not item or not box:
            err.append(f"containment refers to an unknown object: {c}")
            continue
        (item, why_item), (box, why_box) = _sized(item), _sized(box)
        if why_item or why_box:
            err += [w for w in (why_item, why_box) if w]
            continue
        pose = c.get("pose", "upright")
        if pose not in ("upright", "lying"):
            err.append(f"containment pose must be 'upright' or 'lying', not '{pose}'")
            continue
        if pose == "lying" and re.search(r"\b(?:standing|upright)\b", wording, re.I):
            err.append(f"{item['id']}: the pose is 'lying' but the prompt says it stands")
        elif pose == "lying" and not LYING_WORDS.search(wording):
            err.append(f"{item['id']}: the pose is 'lying', so the prompt must say it lies (lying, laid, on its side)")
        if formats_of(shot) and objects[c["item"]].get("ref") not in formats_of(shot):
            err.append(f"{item['id']}: what goes inside must be one of the shot's own formats ({', '.join(formats_of(shot))})")
        why = _fits(item, box, c.get("protrudes", False), pose)
        if why:
            err.append(f"{item['id']} into {box['id']}: {why}")
    declared = []                                                    # one set of names per declared container
    for c in shot.get("containment", []):
        box = objects.get(c.get("into")) or {}
        name = ""
        if box.get("ref"):
            try:
                name = products.get(box["ref"])[1].get("name_en", "")
            except SystemExit:
                pass
        declared.append({str(box.get("id", "")).lower(), *name.lower().split()[-1:]} - {""})
    for m in CONTAIN_WORDS.finditer(wording):
        words = (m.group("noun") or m.group("after") or "").lower().split()
        named = [w for w in words if re.fullmatch(f"(?:{_CONTAINER})(?:s|es)?", w)]
        head = named[-1:] or words                                   # "into the glass": no listed word, try them all
        if not any(w.startswith(n) for heads in declared for n in heads for w in head):
            noun = head[-1] if head else "container"
            err.append(f"'{m.group(0)}' puts one thing inside another: declare containment into that {noun} "
                       "with catalogue sizes, or reword")
            break
    action = shot.get("action") if mode == "i2v" else None
    m = POUR_WORDS.search(wording)
    if action == "pour" or shot.get("pour") or m:
        p = shot.get("pour") or {}
        src, dst = objects.get(p.get("from")), objects.get(p.get("to"))
        if not src or not dst:
            err.append(f"'{m.group(0) if m else 'pour'}' needs pour.from and pour.to objects")
        else:
            if src.get("state") != "open":
                err.append(f"{src['id']} must be open to pour (state: open)")
            if not p.get("ml") or not dst.get("capacity_ml") or float(p["ml"]) > float(dst["capacity_ml"]):
                err.append("give pour.ml and the receiver's capacity_ml; the pour must not overflow")
            if not all(PLAIN.match(str(x)) for x in (p["from"], p["to"])):
                err.append("pour.from and pour.to are a few plain English words")
    if mode == "still":
        if shot.get("action"):
            err.append("a still shot has no action (ffmpeg moves the camera)")
        return err
    if action not in ACTIONS:
        err.append(f"i2v needs one action among {', '.join(ACTIONS)}")
    elif action == "camera" and shot.get("camera", "push_in") == "static":
        err.append("action 'camera' with a static camera moves nothing: use a still")
    elif action in ("steam", "flame", "bubbles", "slow_hand") and not PLAIN.match(str(shot.get("subject", ""))):
        err.append(f"action '{action}' needs a subject: up to four plain English words")
    elif action == "slow_hand" and (shot.get("move") not in HAND_MOVES or hands != 1):
        err.append(f"slow_hand needs hands: 1 and move among {', '.join(HAND_MOVES)}")
    return err


def lint_script(script: dict) -> list[str]:
    out = []
    for i, sc in enumerate(script.get("scenes", []), 1):
        if sc.get("shot"):
            out += [f"scene {i}: {e}" for e in lint_shot(sc["shot"])]
    return out


# ------------------------------------------------------------------------------------------ prompts and checklist
def still_prompt(shot: dict) -> str:
    parts = [shot["still_prompt"].strip().rstrip(".")]
    if shot.get("fiche"):
        parts.append(load_fiche(shot["fiche"])["prompt_block"].strip().rstrip("."))
    if formats_of(shot):
        size = products.scale_sentence(formats_of(shot))
        if size:
            parts.append(size)
    style = config.settings()["visuals"]["kling"]["style"]
    return ". ".join(parts + [style, NEGATIVE])


FIRST_IMAGE_Q = ("Son coupé et sans sous-titres, un seul grand sujet montre-t-il le problème lui-même (pas deux objets neutres "
                 "qui se ressemblent, ni un simple portrait) et, si le geste montré est faux ou dangereux, une croix ou « NON » "
                 "est-il prévu sur cette première image (oui s'il n'y a pas de tel geste) ?")


def checklist(shot: dict, stage: str, first: bool = False) -> list[dict]:
    """Yes/no questions; 'yes' is always the passing answer. stage: 'still' or 'clip'. first: the still of scene 1."""
    if shot.get("mode") == "real":
        q = ["Was this filmed with a real camera by Jaouad or the team (not generated by AI)?",
             f"Does it show what was asked: {shot.get('film_note_fr', '')}?",
             "Is no third-party brand put forward without a checked fact, and no private person or personal data readable?"]
        return [{"id": f"q{i}", "question": text} for i, text in enumerate(q, 1)]
    q = ["No readable or fake text, no logo, no brand mark and no recognisable brand colour scheme?",
         f"Does the picture show exactly this: {shot.get('still_prompt', '')}?",
         "Are all objects supported, solid, and in a believable size next to each other and to any hand?"]
    fiche = load_fiche(shot["fiche"]) if shot.get("fiche") else None
    if fiche:
        q.append(f"Without any caption, would a Moroccan viewer recognise: {shot.get('shows_fr') or fiche['category_fr']}?")
        q += [f"Is the picture free of this: {x}?" for x in fiche.get("forbidden", [])]
        q += list(fiche.get("qa", []))
    for ref in formats_of(shot):
        _c, f = products.get(ref)
        said = products.scale_sentence([ref])
        q.append(f"Is the pack the real format and size ({products.size_fr(ref)})? Expected: {said or 'as measured'}." if f.get("size_mm") else
                 f"No sourced size for {f['label_fr']}: does the pack shape and size look right next to the other things?")
    for o in shot.get("objects", []):
        if o.get("state") in ("open", "closed"):
            q.append(f"Is the {o['id']} clearly {o['state']}?")
        if o.get("opaque") and o.get("state") != "open":
            q.append(f"Is nothing visible through the opaque {o['id']}?")
    by_id = {o.get("id"): o for o in shot.get("objects", [])}
    for c in shot.get("containment", []):
        box = by_id.get(c.get("into")) or {}
        drawer = bool(box.get("ref")) and "width_cm" in _sized(box)[0]
        where = "partly inside the open" if c.get("protrudes") else "fully inside the"
        pose = ", lying on its side" if c.get("pose") == "lying" else ", standing upright" if drawer else ""
        q.append(f"Is the {c.get('item')} {where} {c.get('into')}{pose}?")
    if int(shot.get("hands", 0)):
        q.append("Do the hands have five fingers, natural joints, and no merging with objects?")
    if stage == "clip":
        q += ["Do the first and last frames show the same objects, same count, same shape?",
              "Does nothing pass through anything else, appear or disappear?"]
        if shot.get("action") == "pour":
            q.append("Does the liquid come only from the open source, and does the level rise accordingly?")
    if first and stage == "still":       # a hypothesis under test (docs/PIPELINE_V2.md); last, so other ids do not move
        q.append(FIRST_IMAGE_Q)
    return [{"id": f"q{i}", "question": text} for i, text in enumerate(q, 1)]
