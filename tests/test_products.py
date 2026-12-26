"""The product catalogue (docs/products): real formats and sizes with their sources, and the search that feeds it."""
import json
import re
import shutil
from pathlib import Path

import pytest

from saga import config, products, shots, stills, store

SRC = Path(__file__).resolve().parent.parent
PROMPT = "Eye level close-up of one carton standing alone on a light wooden kitchen counter by the window"


@pytest.fixture(autouse=True)
def docs_in_test_home():
    for d in ("fiches", "studio", "products"):
        shutil.copytree(SRC / "docs" / d, config.ROOT / "docs" / d, dirs_exist_ok=True)


def brick(**over):
    f = {"id": "brique-1l", "label_fr": "brique 1 L", "pack": "brick", "net_value": 1, "net_unit": "L", "net_url": "https://example.org/n",
         "size_basis": "verified", "size_mm": {"height": 200, "width": 70, "depth": 70},
         "size_url": "https://example.org/s", "size_quote": "Dimensions: 70 x 70 x 200 mm"}
    return {**f, **over}


def category(*formats, slug="essai-lait", **over):
    c = {"slug": slug, "category_fr": "lait", "searched_on": "2026-12-26", "brands_seen": ["Marquetest"], "formats": list(formats or [brick()])}
    c.update(over)
    (config.ROOT / "docs" / "products").mkdir(parents=True, exist_ok=True)
    store.write_json(config.ROOT / "docs" / "products" / f"{slug}.json", c)
    return c


def test_every_shipped_catalogue_file_is_valid_and_has_the_hand_yardstick():
    files = [p for p in (SRC / "docs" / "products").glob("*.json")]
    assert len(files) > 10
    for p in files:
        c = json.loads(p.read_text(encoding="utf-8"))
        assert c["slug"] == p.stem and products.validate_category(c) == [], p
    assert products.longest(products.get(products.HAND)[1])


@pytest.mark.parametrize("word, change", [
    ("not written in the quote", {"size_mm": {"height": 230, "width": 70, "depth": 70}}),
    ("needs size_url", {"size_url": ""}),
    ("needs size_method", {"size_basis": "derived"}),
    ("carries no numbers", {"size_basis": "unverified"}),
    ("impossible", {"size_mm": {"height": 100, "width": 70, "depth": 70}, "size_quote": "70 x 70 x 100 mm"}),
    ("implausible", {"size_mm": {"height": 900, "width": 300, "depth": 300}, "size_quote": "300 300 900"}),
    ("size_basis must be", {"size_basis": "guessed"}),
    ("pack must be", {"pack": "thing"}),
])
def test_invented_or_impossible_sizes_are_refused(word, change):
    assert any(word in e for e in products.validate_format(brick(**change))), products.validate_format(brick(**change))


def test_a_size_quoted_in_centimetres_with_commas_counts():
    assert products.validate_format(brick(size_quote="H 20 cm, base 7,0 x 7 cm")) == []


def test_unknown_products_must_be_searched_first():
    with pytest.raises(SystemExit, match="search it first"):
        products.get("produit-inconnu/x")
    category()
    with pytest.raises(SystemExit, match="no format 'brique-2l'"):
        products.get("essai-lait/brique-2l")


def shot(**k):
    return {"mode": "still", "still_prompt": PROMPT, "fiche": "yaourt-et-dessert-lacte", "format": "essai-lait/brique-1l", **k}


def test_a_product_shot_needs_a_real_format_and_the_prompt_carries_its_size_without_digits():
    category()
    assert shots.lint_shot(shot()) == []
    assert any("real format" in e for e in shots.lint_shot({k: v for k, v in shot().items() if k != "format"}))
    assert any("search it first" in e for e in shots.lint_shot(shot(format="nulle-part/x")))
    assert any("brand named" in e for e in shots.lint_shot(shot(still_prompt=PROMPT + " next to a Marquetest bottle")))
    said = products.scale_sentence(["essai-lait/brique-1l"])
    assert "taller than it is wide" in said and "adult hand" in said and not re.search(r"\d", said)
    assert said in shots.still_prompt(shot())
    questions = " ".join(q["question"] for q in shots.checklist(shot(), "still"))
    assert "h 20 cm" in questions


def test_two_packs_are_compared_and_an_unsized_one_is_checked_by_eye():
    small = brick(id="pot", label_fr="pot", pack="cup", net_value=110, net_unit="g", size_mm={"height": 75, "width": 70, "depth": 70},
                  size_quote="70 x 70 x 75 mm")
    unknown = {"id": "sac", "label_fr": "sac sans taille", "pack": "bag", "size_basis": "unverified"}
    category(brick(), small, unknown)
    assert "far taller than" in products.scale_sentence(["essai-lait/brique-1l", "essai-lait/pot"])
    assert products.scale_sentence(["essai-lait/sac"]) == ""
    assert "taille non vérifiée" in products.size_fr("essai-lait/sac")
    assert any("No sourced size" in q["question"] for q in shots.checklist(shot(format="essai-lait/sac"), "still"))


def test_search_reads_net_formats_and_puts_morocco_first():
    hits = [{"code": "6111000000001", "product_quantity": 500, "product_quantity_unit": "ml", "brands": ["xx:Marque A"]},
            {"code": "6111000000002", "product_quantity": "500", "product_quantity_unit": "ml", "brands": "Marque B,Marque C"},
            {"code": "3000000000003", "product_quantity": 1000, "product_quantity_unit": "ml"}, {"code": "3000000000004", "product_quantity": ""}]
    r = products.search_formats("lait", fetch=lambda q, page: {"count": 4, "hits": hits})
    assert r["moroccan"] == 2 and r["formats_morocco"] == [{"value": 500, "unit": "ml", "products": 2}]
    assert {"value": 1000, "unit": "ml", "products": 1} in r["formats_all"]
    assert r["brands"][:3] == ["Marque A", "Marque B", "Marque C"] and r["examples"][0].endswith("6111000000001")


def test_online_check_reports_a_missing_quote():
    c = category()
    ok = products.check_online(c, fetch=lambda url: "<p>Dimensions:  70 x 70 x 200 mm</p>")
    assert ok == ["brique-1l size: confirmed  https://example.org/s"]
    assert "QUOTE NOT FOUND" in products.check_online(c, fetch=lambda url: "nothing here")[0]
    cut = category(brick(size_quote="Dimensions: 70 x 70 [...] 200 mm"))
    assert "confirmed" in products.check_online(cut, fetch=lambda url: "Dimensions: 70 x 70 x other 200 mm")[0]

    def down(url):
        raise OSError("no network")
    assert "unreachable" in products.check_online(c, fetch=down)[0]


def test_sticks_compare_by_thickness_and_a_stick_against_a_glass_by_length():
    cinnamon = ["cannelle-batons/ceylan-12cm", "cannelle-batons/casse-chine-diametre"]
    assert "about twice as thick as" in products.scale_sentence(cinnamon)
    against_glass = products.scale_sentence(["cannelle-batons/ceylan-12cm", "reperes/beldi-15cl"])
    assert "a bit longer than the Moroccan tea glass" in against_glass and "thicker than" not in against_glass


def test_round_things_and_drawers_are_checked_by_their_shape():
    """A thing bigger than the drawer gap is refused; one that really fits is not."""
    flat = "Eye level close-up of one thing placed alone in an open shallow tray by the kitchen window today"
    def in_drawer(ref, pose="upright", prompt=flat):
        return shots.lint_shot({"mode": "still", "product": False, "still_prompt": prompt,
                                "objects": [{"id": "thing", "ref": ref}, {"id": "drawer", "ref": "reperes/tiroir-haut", "state": "open"}],
                                "containment": [{"item": "thing", "into": "drawer", "pose": pose}]})
    assert any("standing" in e for e in in_drawer("huile-olive-5l/bidon-pet-5l"))
    assert any("does not pass" in e for e in in_drawer("huile-olive-5l/bidon-pet-5l", pose="lying"))
    assert in_drawer("thon-conserve/boite-80g") == []
    assert any("standing" in e for e in in_drawer("huile-olive/bouteille-verre-750ml"))       # 27,6 cm tall, 7,6 cm gap
    lying = "Eye level close-up of one glass bottle lying on its side in an open shallow tray by the kitchen window"
    assert any("must say it lies" in e for e in in_drawer("huile-olive/bouteille-verre-750ml", pose="lying"))
    assert in_drawer("huile-olive/bouteille-verre-750ml", pose="lying", prompt=lying) == []       # lying flat it really does fit
    standing = "Eye level view of one glass bottle standing upright on its side in an open shallow kitchen drawer near the window"
    assert any("says it stands" in e for e in in_drawer("huile-olive/bouteille-verre-750ml", pose="lying", prompt=standing))


@pytest.mark.parametrize("prompt, hit", [
    ("Two sausages on a small plate next to one plain tray on a light wooden counter today", False),
    ("A small NEXT tray of sausages on a light wooden counter in the soft morning light", True),
    ("Close-up of a Koutoubia tray of sausages on a light wooden counter in the morning", True),
])
def test_everyday_words_that_are_also_brands_do_not_trip_the_linter(prompt, hit):
    brands = products.load("barquette-saucisses")["brands_seen"]
    assert bool(shots.brands_in(prompt, brands)) is hit


def test_no_big_thing_is_ever_described_as_small_and_flat_things_are_not_compared_by_thickness():
    hand = products.longest(products.get(products.HAND)[1])
    for slug in products.categories():
        for f in products.load(slug)["formats"]:
            big = products.longest(f)
            said = products.scale_sentence([f"{slug}/{f['id']}"])
            if big and big > hand * 0.65 and set(f["size_mm"]) != {"diameter"}:
                assert "about half" not in said and "a third" not in said and "quarter" not in said, (slug, f["id"], said)
    assert "low and flat" in products.scale_sentence(["reperes/planche-45x28"])
    assert "cutting board is far longer than the teaspoon" in products.scale_sentence(["reperes/planche-45x28", "reperes/cuillere-cafe-13cm"])
    assert "round Moroccan bread is" in products.scale_sentence(["reperes/khobz-courant", "reperes/beldi-15cl"]).split(". ")[-1]
    cup = products.scale_sentence(["pot-dessert-lacte/pot-80g"])
    assert "lower than it is wide" in cup and "widest side" in cup
    assert "flat rectangle" in products.scale_sentence(["levure-chimique/sachet-8g"])


def test_the_item_put_inside_must_be_the_shot_product_and_the_named_container():
    prompt = "Eye level view of one large oil jerrycan inside a small open kitchen drawer on a light wooden counter"
    objects = [{"id": "jerrycan", "ref": "reperes/oeuf-moyen"}, {"id": "drawer", "ref": "reperes/tiroir-haut", "state": "open"}]
    shot = {"mode": "still", "still_prompt": prompt, "fiche": "yaourt-et-dessert-lacte", "format": "huile-olive-5l/bidon-pet-5l",
            "objects": objects, "containment": [{"item": "jerrycan", "into": "drawer"}]}
    assert any("own formats" in e for e in shots.lint_shot(shot))
    jar = still_in("a small closed glass jar", containment=True)
    assert any("into that jar" in e for e in shots.lint_shot(jar))


def still_in(where, containment=False):
    s = {"mode": "still", "product": False, "still_prompt": f"Eye level view of one small tuna can standing upright in {where} on a light wooden counter"}
    if containment:
        s["objects"] = [{"id": "can", "ref": "thon-conserve/boite-80g"}, {"id": "drawer", "ref": "reperes/tiroir-haut", "state": "open"}]
        s["containment"] = [{"item": "can", "into": "drawer"}]
    return s


@pytest.mark.parametrize("where, refused", [
    ("the foreground a small closed glass jar stands", False),
    ("the drawers below", True),
    ("a row, within a small shallow kitchen drawer", True),
])
def test_containment_wording(where, refused):
    prompt = ("Warm side light, in the foreground a small closed glass jar stands on a light wooden table by the window" if where.startswith("the foreground")
              else f"Eye level view of two small tuna cans standing upright in {where} of a light wooden kitchen")
    assert any("inside another" in e for e in shots.lint_shot({"mode": "still", "product": False, "still_prompt": prompt})) is refused


def test_correcting_a_catalogue_size_voids_an_approved_still():
    category()
    before = stills.spec_hash(shot())
    category(brick(size_mm={"height": 205, "width": 70, "depth": 70}, size_quote="70 x 70 x 205 mm"))
    assert stills.spec_hash(shot()) != before


CAN_IN_DRAWER = {"objects": [{"id": "can", "ref": "thon-conserve/boite-80g"}, {"id": "drawer", "ref": "reperes/tiroir-bas", "state": "open"}],
                 "containment": [{"item": "can", "into": "drawer"}]}


@pytest.mark.parametrize("words, refused", [
    ("sitting in the open kitchen drawer", False), ("sitting in the open cupboard drawer", False),
    ("sitting in the fridge drawer", False), ("standing inside the drawer", False), ("going into one open drawer", False),
    ("in an open drawer and a second can inside a closed glass jar", True), ("that drops into the small paper bag", True),
    ("stored in the closed cupboard above the counter", True), ("sitting in the kitchen sink and into the kitchen sink", True),
])
def test_every_containment_phrase_is_tied_to_a_declared_container(words, refused):
    shot = {"mode": "still", "product": False, "still_prompt": f"Top view of one round tuna can {words} in soft window daylight", **CAN_IN_DRAWER}
    assert any("inside another" in e for e in shots.lint_shot(shot)) is refused, shots.lint_shot(shot)


@pytest.mark.parametrize("where", ["in a one-litre glass jar", "in a two-door fridge", "in a two-tier kitchen drawer"])
def test_hyphenated_words_do_not_hide_containment(where):
    shot = {"mode": "still", "product": False, "still_prompt": f"Eye level view of a small flat paper sachet {where} on a light wooden counter"}
    assert any("inside another" in e for e in shots.lint_shot(shot))


def test_the_approver_is_asked_where_the_contained_thing_is():
    shot = {"mode": "still", "product": False, "still_prompt": PROMPT, **CAN_IN_DRAWER}
    asked = [q["question"] for q in shots.checklist(shot, "still")]
    assert "Is the can fully inside the drawer, standing upright?" in asked
    shot["containment"][0]["pose"] = "lying"
    assert "Is the can fully inside the drawer, lying on its side?" in [q["question"] for q in shots.checklist(shot, "still")]
