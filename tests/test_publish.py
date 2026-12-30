"""Publishing rules found by the reel audit: AI label, French post pack, caption lint, publish log, precheck of a final MP4."""
import copy
import json
import subprocess

import pytest
from PIL import Image

from fakes import SCRIPT
from saga import captions, cli, config, package, render, script as scr, store

TAG = "#LeRéflexeDuChef"


def good_copy(**over):
    c = {"tiktok": {"caption": "Cumin : lis la liste. Envoie à ta famille.", "hashtags": [TAG, "#épices"], "pinned_comment": "Et toi ?"},
         "instagram": {"caption": "Cumin : lis la liste. Envoie à ta famille.", "hashtags": [TAG, "#épices"], "alt_text": "un pot"},
         "youtube": {"title": "Cumin : lis la liste", "description": "Lis la liste.\n#Shorts", "tags": ["cumin"]}}
    for plat, fields in over.items():
        c[plat].update(fields)
    return c


def ig(caption, hashtags=(TAG,)):
    return good_copy(instagram={"caption": caption, "hashtags": list(hashtags)})


@pytest.fixture
def handles(monkeypatch):
    brand = copy.deepcopy(config.brand())
    brand["persona"]["handles"] = {"instagram": "@jaouadsrecipes"}
    monkeypatch.setattr(config, "brand", lambda: brand)
    return brand["persona"]["handles"]


@pytest.fixture
def hook(monkeypatch):
    """Stand-in for captions.hook_ass: a big white bar of text at time 0."""
    def hook_ass(script, out):
        out.write_text("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\n"
                       "Format: Name, Fontname, Fontsize, PrimaryColour, Alignment\nStyle: H,Noto Sans,200,&H00FFFFFF,5\n\n"
                       "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
                       "Dialogue: 0,0:00:00.00,0:00:02.00,H,,0,0,0,,HHHHHH\n", encoding="utf-8")
        return out
    monkeypatch.setattr(captions, "hook_ass", hook_ass, raising=False)


def project(series="test_du_chef", real=False):
    proj = scr.import_script(copy.deepcopy(SCRIPT))
    s = proj.script
    s["series"] = series
    if real:
        for sc in s["scenes"]:
            sc.update(visual="broll", shot={"mode": "real", "film_note_fr": "le pot"})
    proj.save_script(s)
    Image.new("RGB", (1080, 1920), (40, 90, 40)).save(proj.path("cover_base.jpg"))
    return proj


# ------------------------------------------------------------------ 1) AI label
def test_label_required_unless_every_scene_is_filmed():
    real = {"visual": "broll", "shot": {"mode": "real"}}
    assert not package.needs_ai_label({"scenes": [real, real]})
    assert package.needs_ai_label({"scenes": [real, {"visual": "broll", "shot": {"mode": "i2v"}}]})
    assert package.needs_ai_label({"scenes": [real, {"visual": "broll"}]})           # avatar-free b-roll is AI too
    assert package.needs_ai_label({"scenes": [{"visual": "avatar"}]})


def test_platform_label_texts_name_the_toggle_and_cover_more_than_the_avatar():
    plat = config.platforms()
    assert "Add AI label" in plat["instagram_reels"]["ai_label"]
    assert all("IA" in plat[k]["ai_label"] and "personne" not in plat[k]["ai_label"] for k in ("tiktok", "instagram_reels", "youtube_shorts"))


# ------------------------------------------------------------------ 2) post.md + 6) cover
def test_post_md_is_french_with_copy_ready_blocks(hook):
    proj = project()
    package.build(proj, good_copy())
    md = proj.path("post.md").read_text(encoding="utf-8")
    block = f"```text\nCumin : lis la liste. Envoie à ta famille.\n\n{TAG} #épices\n```"
    assert md.count(block) == 2                                                       # TikTok + Instagram
    assert "```text\nLis la liste.\n#Shorts\n```" in md
    assert "livraison/miniature.jpg" in md and "Add AI label" in md and "Musique choisie" in md and "saga published" in md
    for english in ("BEFORE POSTING", "Suggested time", "Pinned comment", "Which file where", "After posting", "next free slot",
                    "captions burned", "Alt text", "Title:", "Tags:"):
        assert english not in md, english


def test_all_filmed_video_needs_no_label(hook):
    proj = project(real=True)
    post = package.build(proj, good_copy())
    assert post["ai_disclosure_required"] is False and post["ai_disclosure_steps"] == {}
    assert "Add AI label" not in proj.path("post.md").read_text(encoding="utf-8")


def test_cover_burns_the_hook_ass_onto_the_base_image(hook):
    proj = project()
    out = package.make_cover(proj)
    with Image.open(out) as im:
        assert im.size == (1080, 1920)
        row = [im.convert("L").getpixel((x, 960)) for x in range(0, 1080, 4)]
    assert max(row) > 200                                                             # white text on a dark green frame


# ------------------------------------------------------------------ 3) caption lint
def test_clean_copy_passes():
    assert package.lint_copy(good_copy(), "reflexe") == ([], [])


@pytest.mark.parametrize("c,word", [
    (ig(""), "vide"),
    (ig("#a #b", []), "vide"),
    (ig("ok", [TAG, "#a", "#b", "#c", "#d", "#e"]), "hashtags"),
    (ig("ok #a #b #c", [TAG, "#d", "#e"]), "hashtags"),
    (good_copy(tiktok={"hashtags": [TAG, "#a", "#b", "#c", "#d", "#e"]}), "hashtags"),
    (ig("ok", ["#épices"]), TAG),
    (ig("x" * 301), "300"),
])
def test_errors(c, word):
    err, _ = package.lint_copy(c, "reflexe")
    assert err and word in " ".join(err), err


def test_hashtags_given_as_one_string_are_counted():
    err, _ = package.lint_copy(good_copy(instagram={"hashtags": f"{TAG} #a #b #c #d #e"}), "reflexe")
    assert err == ["Instagram : 6 hashtags, maximum 5"]


def test_series_without_a_tag_does_not_ask_for_one():
    assert package.lint_copy(ig("ok", ["#lait"]), "vrai_faux")[0] == []


def test_only_the_configured_handle_is_accepted(handles):
    assert package.lint_copy(ig("Suis @jaouadsrecipes."), "reflexe")[0] == []
    assert any("@jaouads.recipes" in e for e in package.lint_copy(ig("Suis @jaouads.recipes"), "reflexe")[0])
    assert package.lint_copy(good_copy(tiktok={"pinned_comment": "@Jaouad_chef"}), "reflexe")[0]
    handles.clear()
    assert package.lint_copy(ig("Suis @jaouads.recipes"), "reflexe")[0] == []


@pytest.mark.parametrize("text", [
    "Commente OUI pour la recette", "Commentez « recette » et je l'envoie", "Commente 🔥 si tu aimes", "Écris OUI en commentaire",
    "Mets un 🔥 en commentaire", "Laisse un emoji en commentaire", "Tape 1 en commentaire", "Comment YES below",
    "Tague 3 amis", "Identifie deux personnes qui cuisinent", "Tag a friend", "Mentionne quelqu'un qui doit voir ça",
])
def test_engagement_bait_is_an_error(text):
    assert package.lint_copy(ig(text), "reflexe")[0], text


@pytest.mark.parametrize("text", [
    "Dis-moi en commentaire ce que tu trouves.", "Comment choisir son miel ? Lis l'étiquette.", "Envoie à ta famille.",
    "Lait UHT : lis la brique. Écris-moi en commentaire si tu as un doute.", "Mets le « cumin » dans un pot.",
    "Identifie un faux miel avec l'étiquette.", "كتبو ليا فالكومونتير.",
    "Comment « lire » la date ?",
    "Voici comment je mets 1 cuillère d'huile.", "Regarde comment faire : tape 2 fois sur la boîte.",   # "comment" = how
    "Comment « nectar » diffère d'un jus.",
])
def test_ordinary_sentences_are_not_bait(text):
    assert package.lint_copy(ig(text), "reflexe")[0] == [], text


@pytest.mark.parametrize("text,word", [
    ("a" * 100 + "\n" + "b" * 130, "220"),
    ("a" * 130, "125"),
    ("Envoie à ta famille et abonne-toi.", "appel"),
])
def test_warnings(text, word):
    err, warn = package.lint_copy(ig(text), "reflexe")
    assert err == [] and word in " ".join(warn), warn


def test_hashtags_do_not_count_in_the_caption_length():
    assert package.lint_copy(ig("a" * 100 + "\n" + "b" * 100 + "\n\n#" + "c" * 60, [TAG]), "reflexe") == ([], [])


def test_import_package_refuses_bad_copy_and_build_does_too(tmp_path, capsys, hook):
    proj = project("reflexe")
    bad = tmp_path / "copy.json"
    bad.write_text(json.dumps(ig("ok", ["#a"])), encoding="utf-8")
    with pytest.raises(SystemExit, match=TAG):
        cli.main(["import-package", proj.id, str(bad)])
    assert not proj.path("post_copy.json").exists()
    with pytest.raises(SystemExit, match=TAG):
        package.build(proj, ig("ok", ["#a"]))
    assert not proj.path("post.md").exists()
    bad.write_text(json.dumps(ig("a" * 130)), encoding="utf-8")
    cli.main(["import-package", proj.id, str(bad)])
    assert proj.path("post_copy.json").exists() and "125" in capsys.readouterr().out


# ------------------------------------------------------------------ 4) published
def test_published_writes_the_record_and_status_flags_it(tmp_path, capsys, hook):
    proj = project("reflexe")
    package.build(proj, good_copy())
    cap = tmp_path / "legende.txt"
    cap.write_text(f"Cumin : lis la liste. Envoie à ta famille.\n\n{TAG} #épices\n", encoding="utf-8")
    cli.main(["published", proj.id, "--url", "https://www.instagram.com/reel/abc/", "--ai-label", "oui",
              "--caption-file", str(cap), "--music", "Oud doux"])
    rec = store.read_json(proj.path("publish.json"))["instagram"]
    assert rec["ai_label"] is True and rec["music"] == "Oud doux" and rec["url"].endswith("abc/")
    capsys.readouterr()
    cli.main(["status"])
    assert "!" not in capsys.readouterr().out

    cap.write_text("Autre texte\n#a #b #c #d #e #f", encoding="utf-8")
    cli.main(["published", proj.id, "--url", "https://www.tiktok.com/@x/video/1", "--ai-label", "non", "--caption-file", str(cap)])
    assert set(store.read_json(proj.path("publish.json"))) == {"instagram", "tiktok"}   # one record per platform
    capsys.readouterr()
    cli.main(["status"])
    out = capsys.readouterr().out
    assert "sans étiquette IA (tiktok)" in out and "différente du pack (tiktok)" in out and "(instagram)" not in out


def test_published_without_label_is_fine_when_everything_was_filmed(tmp_path, capsys):
    proj = project(real=True)
    cap = tmp_path / "c.txt"
    cap.write_text("x", encoding="utf-8")
    cli.main(["published", proj.id, "--url", "https://youtu.be/1", "--ai-label", "non", "--caption-file", str(cap)])
    capsys.readouterr()
    cli.main(["status"])
    assert "!" not in capsys.readouterr().out                                          # no label needed, no pack to compare with


# ------------------------------------------------------------------ 5) precheck
def video(path, parts):
    """1080x1920 test MP4 with one flat colour per (colour, seconds) part and a tone."""
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for colour, secs in parts:
        cmd += ["-f", "lavfi", "-i", f"color=c={colour}:s=1080x1920:r=5:d={secs}"]
    total = sum(s for _c, s in parts)
    cmd += ["-f", "lavfi", "-i", f"sine=frequency=200:duration={total}",
            "-filter_complex", "".join(f"[{i}:v]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=1[v]",
            "-map", "[v]", "-map", f"{len(parts)}:a", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path)]
    subprocess.run(cmd, check=True)
    return path


def test_first_cut(tmp_path):
    assert 3.5 < render.first_cut(video(tmp_path / "a.mp4", [("red", 4), ("blue", 5)])) < 4.5
    assert render.first_cut(video(tmp_path / "b.mp4", [("red", 9)])) is None


def test_precheck_good_video_with_numbered_captions(tmp_path):
    v = video(tmp_path / "montage.mp4", [("red", 2), ("blue", 7)])
    ev = "Dialogue: 1,0:00:0{a},0:00:0{b},CapLat,,0,0,0,,{{\\an5}}{t}"
    (tmp_path / "captions.ass").write_text("\n".join([
        ev.format(a="4.00", b="5.00", t="{\\c&H1&}0,8 %\\Nd'acidité"), ev.format(a="5.00", b="6.00", t="0,8 {\\c&H1&}%\\Nd'acidité"),
        ev.format(a="6.50", b="7.00", t="rien"), ev.format(a="7.00", b="8.00", t="135 °C"),
        "Dialogue: 3,0:00:00.00,0:00:09.00,Guide,,0,0,0,,BROUILLON 1"]), encoding="utf-8")
    res = package.precheck(v)
    assert res["errors"] == [] and res["warnings"] == []
    assert res["frames"] == [0.0, 1.0, 3.0, 5.0, 7.5]
    assert res["sheet"] == tmp_path / "montage_precheck.jpg" and res["sheet"].stat().st_size > 10_000


def test_precheck_warns_lints_and_prints_french_questions(tmp_path, capsys):
    v = video(tmp_path / "long.mp4", [("red", 4), ("blue", 27)])
    cap = tmp_path / "c.txt"
    cap.write_text("Texte\n#a #b #c #d #e #f", encoding="utf-8")
    with pytest.raises(SystemExit):
        cli.main(["precheck", str(v), "--caption", str(cap)])
    out = capsys.readouterr().out
    assert "30 s" in out and "premier changement de plan" in out and "hashtags" in out
    for q in ("image 0", "téléphone", "mot coupé", "fausse écriture", "ouverture", "étiquette IA"):
        assert q in out, q
    assert v.with_name("long_precheck.jpg").exists()


def test_precheck_missing_file(tmp_path):
    with pytest.raises(SystemExit, match="introuvable"):
        package.precheck(tmp_path / "rien.mp4")


def test_each_platform_handle_of_ours_is_accepted(handles):
    from saga import package
    handles["tiktok"] = "@jaouads.recipes"
    assert not package._text_errors("Suivez @jaouads.recipes", "tiktok")
    assert not package._text_errors("Suivez @jaouadsrecipes.", "instagram")
    assert package._text_errors("Suivez @jaouad.cuisine", "instagram")
