import json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "docs" / "bank" / "site"
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")


def lum(h):
    h = h.lstrip("#"); r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def tokens(block):
    return dict(re.findall(r"--([a-z-]+):\s*(#[0-9A-Fa-f]{6})", block))


def blocks():
    css = (SITE / "tokens.css").read_text(encoding="utf-8")
    light = css.split(":root", 1)[1].split("}", 1)[0]
    dark = css.split('[data-theme="dark"]', 1)[1].split("}", 1)[0]
    return tokens(light), tokens(dark)


PAIRS = [("ink", "bg"), ("ink", "surf"), ("mute", "bg"), ("mute", "surf"), ("acc", "bg"), ("acc", "surf"),
         ("acc-ink", "acc"), ("gold-ink", "bg"), ("gold-ink", "surf"), ("ok", "ok-bg"), ("warn", "warn-bg"),
         ("bad", "bad-bg"), ("info", "info-bg"), ("violet", "violet-bg"), ("ink", "note-bg"), ("ink", "chip"),
         ("acc", "acc-soft"), ("mute", "chip"),
         ("rail-ink", "rail"), ("rail-mute", "rail"), ("brass-lt", "rail"), ("rail", "brass-lt"), ("rail-ink", "rail-hi"),
         ("brass-ink", "bg"), ("brass-ink", "surf"), ("brass-ink", "soft"), ("act-ink", "act")]


def test_contrast_aa_light_and_dark():
    light, dark = blocks()
    bad = []
    for name, theme in (("clair", light), ("sombre", dark)):
        for fg, bg in PAIRS:
            assert fg in theme and bg in theme, (name, fg, bg)
            r = ratio(theme[fg], theme[bg])
            if r < 4.5:
                bad.append((name, fg, bg, round(r, 2)))
    assert not bad, bad


def test_spec_palette_values():
    light, dark = blocks()
    assert light["bg"].upper() == "#FAF7F2" and light["acc"].upper() == "#7B1E3A" and light["ink"].upper() == "#1F2328"
    assert dark["bg"].upper() == "#16120F" and dark["acc"].upper() == "#D4728F"


def test_no_hex_outside_tokens():
    for name in ("app.css", "shell.css", "jaouad.css", "copilot.css", "premium.css"):
        p = SITE / name
        if p.exists():
            assert not HEX.findall(p.read_text(encoding="utf-8")), f"hex en dur dans {name}"


def test_fonts_selfhosted_no_google():
    for f in ("inter-latin-wght-normal.woff2", "source-serif-4-latin-wght-normal.woff2",
              "noto-naskh-arabic-400.woff2", "noto-naskh-arabic-600.woff2",
              "bodoni-moda-latin-opsz-normal.woff2", "bodoni-moda-latin-opsz-italic.woff2"):
        assert (SITE / "fonts" / f).stat().st_size > 5000, f
    for p in SITE.glob("*.html"):
        assert "googleapis" not in p.read_text(encoding="utf-8")


EMOJI = re.compile("[←-⇿⏩-⏿■-➿⬀-⯿\U0001F000-\U0001FFFF＋]")


def test_no_emoji_or_glyph_icons_in_ui_sources():
    for name in ("index.html", "app.js", "banque.js", "sources.js", "studio.js", "editor.js", "ui.js", "api.js", "shell.css", "jaouad.js", "jaouad-logic.js", "jaouad.css", "copilot.js", "copilot.css", "analytics.js", "analytics-logic.js", "commentaires.js", "commentaires-logic.js", "veille.js", "cartes.js", "cartes-logic.js"):
        p = SITE / name
        if p.exists():
            hits = EMOJI.findall(p.read_text(encoding="utf-8"))
            assert not hits, (name, hits[:5])


def sprite_ids():
    return set(re.findall(r'<symbol id="([a-z0-9-]+)"', (SITE / "icons.svg").read_text(encoding="utf-8")))


def test_icon_sprite_has_every_used_icon():
    used = set(json.loads((ROOT / "tools" / "icons" / "used.json").read_text()))
    assert used <= sprite_ids(), used - sprite_ids()
    assert (SITE / "icons.LICENSE.txt").exists()


def test_icons_referenced_in_code_exist():
    ref = set()
    for p in SITE.glob("*.js"):
        ref |= set(re.findall(r"(?:icon|iconEl)\('([a-z0-9-]+)'", p.read_text(encoding="utf-8")))
        ref |= set(re.findall(r"withIcon\((?:[^()]|\([^()]*\))*?,\s*'([a-z0-9-]+)'\s*[,)]", p.read_text(encoding="utf-8")))
        ref |= set(re.findall(r"'@([a-z0-9-]+)[ ']", p.read_text(encoding="utf-8")))
    ref |= set(re.findall(r'data-icon="([a-z0-9-]+)"', (SITE / "index.html").read_text(encoding="utf-8")))
    assert ref <= sprite_ids(), ref - sprite_ids()


def test_logo_has_no_letter():
    for n in ("logo.svg", "favicon.svg"):
        assert "<text" not in (SITE / n).read_text(encoding="utf-8")


def test_images_credited_and_light():
    credits = json.loads((SITE / "img" / "CREDITS.json").read_text(encoding="utf-8"))
    assert credits
    for c in credits:
        for k in ("slug", "id", "photographe", "url_photo", "alt_fr"):
            assert c.get(k), (c.get("slug"), k)
        for w in (480, 960, 1400):
            assert (SITE / "img" / f'{c["slug"]}-{w}.webp').exists()
    imgs = {p.name for p in (SITE / "img").glob("*.webp")}
    used = set(re.findall(r'img/([a-z0-9-]+-\d+\.webp)', (SITE / "index.html").read_text(encoding="utf-8")))
    assert used <= imgs, used - imgs
    for n in used:
        assert (SITE / "img" / n).stat().st_size <= 600_000, n
    slugs = {c["slug"] for c in credits}
    for n in imgs:
        assert n.rsplit("-", 1)[0] in slugs, n


def test_manifest_valid_and_icons_exist():
    m = json.loads((SITE / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert m["display"] == "standalone" and m["lang"] == "fr"
    assert {i["sizes"] for i in m["icons"]} >= {"192x192", "512x512"}
    assert any(i.get("purpose") == "maskable" for i in m["icons"])
    for i in m["icons"]:
        assert (SITE / i["src"]).stat().st_size > 500
