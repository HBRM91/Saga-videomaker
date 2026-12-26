"""Pipeline v2 (docs/PIPELINE_V2.md): fiche, shot linter, stills gate, motion from stills, credit cap, stale outputs."""
import json
import shutil
from pathlib import Path

import pytest

from saga import config, credits, media, pipeline, script as scr, shots, stills, store, visuals

SRC = Path(__file__).resolve().parent.parent
PROMPT = "Eye level close-up of one small clear glass half filled with hot water on a light wooden counter"


@pytest.fixture(autouse=True)
def docs_in_test_home():
    for d in ("fiches", "shots", "studio", "products"):
        shutil.copytree(SRC / "docs" / d, config.ROOT / "docs" / d, dirs_exist_ok=True)


def still(prompt=PROMPT, **k):
    return {"mode": "still", "product": False, "still_prompt": prompt, **k}


def motion(action="bubbles", subject="glass of water", **k):
    return {**still(**k), "mode": "i2v", "action": action, "subject": subject}


def pour(src_state="open", ml=100):
    return motion("pour", objects=[{"id": "jug", "state": src_state}, {"id": "glass", "capacity_ml": 200}],
                  pour={"from": "jug", "to": "glass", "ml": ml})


# ---------------------------------------------------------------- linter
def test_every_shipped_shot_file_and_fiche_passes():
    for f in (SRC / "docs" / "fiches").glob("*.json"):
        assert shots.validate_fiche(json.loads(f.read_text(encoding="utf-8"))) == [], f
    files = list((SRC / "docs" / "shots").glob("*.json"))
    assert files
    for f in files:
        for n, shot in json.loads(f.read_text(encoding="utf-8"))["scenes"].items():
            assert shots.lint_shot(shot) == [], (f.name, n)


def bad(word, shot):
    assert any(word in e for e in shots.lint_shot(shot)), (word, shots.lint_shot(shot))


@pytest.mark.parametrize("word, shot", [
    ("remove motion_prompt", {**motion(), "motion_prompt": "The hand puts the bottle into the drawer"}),
    ("one action among", motion("open_the_lid")),
    ("plain English words", motion(subject="bottle that goes into the drawer and closes it")),
    ("declare containment", still("A tall one and a half litre water bottle standing upright inside a tiny closed kitchen drawer")),
    ("declare containment", still("A large glass bottle of oil lying flat in a small shallow wooden kitchen drawer by the window")),
    ("pour.from", still("Milk pours from the closed bottle into a clear glass standing on the light wooden kitchen counter")),
    ("written in English", still("La main ouvre le couvercle et pose la bouteille dans le tiroir de la cuisine avec soin")),
    ("carries writing", still("Macro close-up of one finger tracing the ingredient list on a plain packet on the counter", hands=1)),
    ("carries writing", still("A kitchen scale with a small blank dial and one small white cup resting on its tray")),
    ("carries writing", still("A plain glass jar with a colourful logo standing alone on a light wooden counter today")),
    ("brand named", still("Close-up of a Danone yogurt cup standing alone on a light wooden counter in the morning")),
    ("brand named", still("Close-up of an Aicha jam jar beside a Coca Cola bottle on a light wooden counter")),
    ("brand named", still("Close-up of an Idéal baking powder sachet beside a Sultan tea box on the counter")),
    ("declare hands", still("Close-up of a hand holding one small clear glass above a light wooden kitchen counter")),
    ("hands", motion(hands=2)),
    ("contents cannot be visible", still(objects=[{"id": "pack", "state": "closed", "opaque": True, "contents_visible": True}])),
    ("names its fiche", {**still(), "product": True}),
    ("no action", {**still(), "action": "pour"}),
    ("static camera", motion("camera", camera="static")),
    ("must be open", pour("closed")),
    ("overflow", pour(ml=500)),
])
def test_linter_refuses_impossible_shots(word, shot):
    bad(word, shot)


@pytest.mark.parametrize("prompt", [
    "A plain white jar without any label standing alone on a light wooden counter in soft daylight",
    "A kraft paper pouch with no label or writing standing on a light wooden counter in daylight",
    "A plain glass jar with no visible writing and a rubber band around its neck on the counter",
    "A French press coffee maker beside one small clear glass on a light wooden kitchen counter",
])
def test_linter_accepts_ordinary_shots(prompt):
    assert shots.lint_shot(still(prompt)) == []


def test_motion_text_comes_from_the_action_only():
    assert "bubbles" in shots.motion_for(motion()).lower()
    assert shots.motion_for(pour()).startswith("A thin steady stream pours from the open jug")
    assert shots.lint_shot(pour()) == []


def catalogue_sizes(item, box, basis="derived"):
    """A throwaway catalogue category holding one item and one container (sizes in mm)."""
    src = {"size_url": "https://example.org/spec", "size_quote": "drawing", "size_method": "test drawing"}
    fmt = lambda ident, size: {"id": ident, "label_fr": ident, "pack": "object", "size_basis": basis,
                               **({} if basis == "unverified" else {"size_mm": size, **src})}
    cat = {"slug": "test-tailles", "category_fr": "essai", "searched_on": "2026-12-26", "brands_seen": [],
           "formats": [fmt("item", {"width": item[0] * 10, "depth": item[1] * 10, "height": item[2] * 10}),
                       fmt("box", {"opening": box[0] * 10, "inner_depth": box[1] * 10})]}
    (config.ROOT / "docs" / "products").mkdir(parents=True, exist_ok=True)
    store.write_json(config.ROOT / "docs" / "products" / "test-tailles.json", cat)


@pytest.mark.parametrize("item, box, extra, ok", [
    ((8, 8, 30), (6, 40), {}, False),                                  # the user's example: bottle into a small drawer
    ((8, 8, 30), (15, 12), {}, False),
    ((1, 1, 12), (7, 15), {}, True),
    ((1, 1, 12), (7, 8), {"protrudes": True}, True),
    ((8, 8, 30), (15, 12), {"protrudes": True, "closed": True}, False),
    ((1, 1, 12), (7, 15), {"typed": True}, False),                     # sizes typed into the shot
    ((1, 1, 12), (7, 15), {"basis": "unverified"}, False),
])
def test_containment_is_checked_against_catalogue_sizes(item, box, extra, ok):
    catalogue_sizes(item, box, extra.get("basis", "derived"))
    objects = [{"id": "stick", "ref": "test-tailles/item"},
               {"id": "jar", "ref": "test-tailles/box", "state": "closed" if extra.get("closed") else "open"}]
    if extra.get("typed"):
        objects[0] = {"id": "stick", "size_cm": list(item), "basis": "derived", "source": "my guess"}
    shot = still(objects=objects, containment=[{"item": "stick", "into": "jar", "protrudes": extra.get("protrudes", False)}])
    assert (shots.lint_shot(shot) == []) is ok, shots.lint_shot(shot)


def test_fiche_needs_a_source_and_no_brand():
    f = json.loads((SRC / "docs" / "fiches" / "levure-chimique.json").read_text(encoding="utf-8"))
    assert any("source url" in e for e in shots.validate_fiche({**f, "sources": []}))
    assert any("brand" in e for e in shots.validate_fiche({**f, "prompt_block": "an Alsa sachet"}))
    assert any("brands_seen" in e for e in shots.validate_fiche({k: v for k, v in f.items() if k != "brands_seen"}))


# ---------------------------------------------------------------- credits
def test_engine_args_are_always_pinned_and_unknown_models_refused():
    a = credits.video_args(4)
    assert a["model"] == "kling-video-v3_0" and a["credits"] == 32
    assert a["arguments"] == {"duration": "4", "resolution": "1080p", "enable_audio": "false", "prefer_multi_shots": "false", "imageCount": "1"}
    cfg = config.settings()["visuals"]["kling"]
    old = cfg["video_model"]
    cfg["video_model"] = "kling-video-v4_5_preview"
    try:
        with pytest.raises(SystemExit, match="No credit price"):
            credits.video_args(4)
    finally:
        cfg["video_model"] = old
    with pytest.raises(SystemExit, match="exceeds the cap"):
        credits.check_cap(500)


# ---------------------------------------------------------------- gate, end to end
LINES = ["Yaourt et dessert lacté, ce n'est pas pareil.", "Regarde le nom devant.", "Yaourt : lait et ferments.",
         "Compare le sucre pour cent grammes.", "Et le prix au kilo.", "Nom, ingrédients, sucre.", "Envoie à ta famille."]


def script_data(lines=LINES):
    return {"title": "Yaourt test", "series": "reflexe", "language": "fr", "hook_title": {"fr": "YAOURT ≠ DESSERT"},
            "scenes": [{"role": "hook" if i == 0 else "cta" if i == 6 else "step", "visual": "broll", "text": t,
                        "on_screen": "" if i == 0 else "MOT CLE", "broll_prompt": "one small white cup on a light wooden counter in soft daylight from the left"}
                       for i, t in enumerate(lines)]}


def make_project(approved=True, changes=None):
    proj = scr.import_script(script_data())
    specs = json.loads((SRC / "docs" / "shots" / "48-yaourt-dessert-lacte.json").read_text(encoding="utf-8"))["scenes"]
    specs.update(changes or {})
    scr.apply_shots(proj, specs)
    if approved:
        scr.approve(proj)
    return proj


def fake_image(path: Path, color="gray") -> Path:
    media.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={color}:s=720x1280:d=1", "-frames:v", "1", str(path)])
    return path


def answer_all(proj, value=True):
    return {x["id"]: {"stage": x["stage"], "answers": {q["id"]: value for q in x["checklist"]}} for x in stills.qa(proj)}


def approve_stills(proj):
    _sheet, code = stills.contact_sheet(proj)
    return stills.approve(proj, code, "Hamza")


def stills_done(proj, tmp_path, color="gray"):
    for j in stills.still_jobs(proj):
        stills.attach(proj, j["id"], fake_image(tmp_path / f"{j['id']}.png", color))
    stills.import_qa(proj, answer_all(proj))
    approve_stills(proj)


def clip(tmp_path, proj, seconds, name="c.mp4", color="gray"):
    out = tmp_path / name
    visuals.animate_still(fake_image(tmp_path / f"{name}.png", color), "static", seconds, out)
    return out


def test_a_scene_left_without_a_shot_spec_is_refused():
    proj = make_project()
    s = proj.script
    del s["scenes"][2]["shot"]
    assert any("no shot spec" in e for e in scr.lint(s)[0])


def test_an_older_too_long_script_can_still_get_shot_specs():
    proj = scr.import_script(script_data())
    s = proj.script
    s["scenes"][0]["text"] = "mot " * 60
    proj.save_script(s)
    specs = json.loads((SRC / "docs" / "shots" / "48-yaourt-dessert-lacte.json").read_text(encoding="utf-8"))["scenes"]
    assert any("already in the script" in w for w in scr.apply_shots(proj, specs))
    with pytest.raises(SystemExit, match="brand"):
        scr.apply_shots(proj, {"2": still("Close-up of a Danone yogurt cup standing alone on a light wooden counter in the morning")})


def test_gate_blocks_until_checked_and_approved_then_renders(tmp_path):
    proj = make_project()
    assert pipeline.make(proj) == "waiting-stills"
    assert not list(proj.path("clips").glob("*.mp4")), "nothing may be animated before approval"

    todo = stills.still_jobs(proj)
    assert len(todo) == 7 and todo[0]["engine_args"]["model"] == "kling-image-v3_0"
    for j in todo:
        stills.attach(proj, j["id"], fake_image(tmp_path / f"{j['id']}.png"))
    with pytest.raises(SystemExit, match="not answered"):
        approve_stills(proj)
    answers = answer_all(proj)
    answers["s03"]["answers"]["q1"] = False
    assert stills.import_qa(proj, answers)["s03"].startswith("fail")
    with pytest.raises(SystemExit, match="s03"):
        approve_stills(proj)
    stills.import_qa(proj, {"s03": answer_all(proj)["s03"]})
    with pytest.raises(SystemExit, match="sheet code"):
        stills.approve(proj, "000000", "Hamza")
    assert approve_stills(proj) == 7
    assert stills.ledger(proj)["s01"]["approved_by"] == "Hamza"

    plan = stills.credit_plan(proj, visuals.plan_jobs(proj))
    assert plan["spent"] == 7 and plan["total"] < 60, plan          # 7 stills + 1 short motion shot, not 7 video clips
    assert pipeline.make(proj) == "waiting"
    pend = json.loads(proj.path("jobs.json").read_text(encoding="utf-8"))["pending"]
    assert [j["id"] for j in pend] == ["s01"] and pend[0]["engine_args"]["arguments"]["enable_audio"] == "false"

    stills.attach(proj, "s01", clip(tmp_path, proj, 4, "s01.mp4"))
    assert pipeline.make(proj) == "waiting-qa"                      # fails closed until the clip is checked
    status = visuals.public(visuals.status(proj, visuals.plan_jobs(proj))[1])
    assert "engine_args" not in status[0], "an attached clip is not bought a second time"
    stills.import_qa(proj, answer_all(proj))
    assert pipeline.make(proj) == "waiting-text"                    # rendered; in session mode Claude still writes the copy
    assert proj.path("final.mp4").exists()


def first_pixel(video: Path, tmp_path: Path) -> tuple:
    from PIL import Image
    png = tmp_path / "px.png"
    media.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-frames:v", "1", str(png)])
    with Image.open(png) as im:
        return im.convert("RGB").getpixel((100, 100))


FIRST_IMAGE = "Son coupé et sans sous-titres"


def test_only_the_first_still_is_asked_whether_it_shows_the_problem_without_sound(tmp_path):
    proj = make_project()
    jobs = stills.still_jobs(proj)
    asked = {j["id"]: [q["question"] for q in j["checklist"] if q["question"].startswith(FIRST_IMAGE)] for j in jobs}
    assert len(asked["s01"]) == 1 and not any(v for k, v in asked.items() if k != "s01"), asked
    assert "« NON »" in asked["s01"][0] and "croix" in asked["s01"][0]
    for j in jobs:
        stills.attach(proj, j["id"], fake_image(tmp_path / f"{j['id']}.png"))
    todo = {x["id"]: x["checklist"] for x in stills.qa(proj)}
    assert todo["s01"] == jobs[0]["checklist"] and not any(q["question"].startswith(FIRST_IMAGE) for q in todo["s02"])
    answers = answer_all(proj)
    answers["s01"]["answers"][todo["s01"][-1]["id"]] = False
    assert FIRST_IMAGE in stills.import_qa(proj, answers)["s01"]


def test_a_replaced_still_reaches_the_final_video(tmp_path):
    proj = make_project(changes={"1": still(PROMPT)})
    stills_done(proj, tmp_path, "red")
    pipeline.make(proj)
    assert first_pixel(proj.path("final_clean.mp4"), tmp_path)[0] > 150
    stills.attach(proj, "s01", fake_image(tmp_path / "new.png", "blue"))
    assert pipeline.make(proj) == "waiting-stills"
    stills.import_qa(proj, answer_all(proj))
    approve_stills(proj)
    pipeline.make(proj)
    assert first_pixel(proj.path("final_clean.mp4"), tmp_path)[2] > 150, "the rejected picture must not be published"


def test_nothing_paid_before_the_script_is_approved_or_past_the_cap(tmp_path):
    proj = make_project(approved=False)
    with pytest.raises(SystemExit, match="approved"):
        stills.still_jobs(proj)
    with pytest.raises(SystemExit, match="approved"):
        stills.attach(proj, "s01", fake_image(tmp_path / "a.png"))
    six = {str(i): motion(subject="glass of water") for i in range(1, 7)}
    with pytest.raises(SystemExit, match="exceeds the cap"):
        make_project(changes=six)


def test_rerolls_count_towards_the_cap(tmp_path):
    proj = make_project()
    for i, color in enumerate(["red", "blue", "green"]):
        stills.attach(proj, "s02", fake_image(tmp_path / f"{i}.png", color))
    stills.attach(proj, "s02", tmp_path / "2.png")                  # the same file again costs nothing
    plan = stills.credit_plan(proj, visuals.plan_jobs(proj))
    assert plan["spent"] == 3


def test_failed_rerolls_stop_at_the_cap_and_a_finished_video_is_never_blocked(tmp_path):
    proj = make_project()
    stills_done(proj, tmp_path)
    cfg = config.settings()["visuals"]["kling"]
    old = cfg["max_credits_per_video"]
    cfg["max_credits_per_video"] = 60
    try:
        assert pipeline.make(proj) == "waiting"                                       # builds the voice
        stills.attach(proj, "s01", clip(tmp_path, proj, 4, "a.mp4", "red"))           # 7 + 40
        answers = answer_all(proj)
        answers["s01"]["answers"]["q1"] = False
        stills.import_qa(proj, answers)
        jobs = visuals.plan_jobs(proj)
        assert stills.credit_plan(proj, jobs)["total"] == 7 + 40 + 40
        with pytest.raises(SystemExit, match="exceeds the cap"):
            stills.check_cap(proj, jobs)
        stills.attach(proj, "s01", clip(tmp_path, proj, 4, "b.mp4", "blue"))          # spent 87, over the cap
        stills.import_qa(proj, answer_all(proj))
        assert stills.check_cap(proj, visuals.plan_jobs(proj))["total"] == 87         # nothing left to buy
        assert pipeline.make(proj) == "waiting-text"
    finally:
        cfg["max_credits_per_video"] = old


def test_a_motion_shot_can_become_a_still_for_free(tmp_path):
    proj = make_project()
    stills_done(proj, tmp_path)
    scr.apply_shots(proj, {"1": {"mode": "still", "product": False, "still_prompt": PROMPT}})
    stills.attach(proj, "s01", proj.path("stills", "s01.png"))
    assert stills.credit_plan(proj, visuals.plan_jobs(proj))["spent"] == 7


def test_a_draft_timeline_does_not_unlock_paid_motion_when_the_voice_is_human(tmp_path):
    proj = make_project()
    stills_done(proj, tmp_path)
    proj.path("voice").mkdir(exist_ok=True)
    store.write_json(proj.path("voice", "timeline.json"), {"gap": 0.12, "source": "tts", "scenes": [{"n": i, "dur": 2.0} for i in range(1, 8)]})
    cfg = config.settings()["voice"]
    old = cfg["provider"]
    cfg["provider"] = "human"
    try:
        assert "record the voice" in visuals.plan_jobs(proj)[0]["blocked"]
    finally:
        cfg["provider"] = old


def test_editing_the_spec_is_linted_and_voids_the_approval(tmp_path):
    proj = make_project()
    stills_done(proj, tmp_path)
    s = proj.script
    s["scenes"][1]["shot"]["still_prompt"] += " next to a Danone cup with its printed label"
    proj.save_script(s)
    with pytest.raises(SystemExit, match="brand"):
        stills.still_jobs(proj)
    s["scenes"][1]["shot"]["still_prompt"] = PROMPT
    s["scenes"][0]["shot"]["move"] = "lift"
    proj.save_script(s)
    assert stills.approved_still(proj, 2, s["scenes"][1]["shot"]) is None
    assert stills.approved_still(proj, 1, s["scenes"][0]["shot"]) is None


def test_paid_motion_waits_for_the_recorded_voice(tmp_path):
    proj = make_project()
    stills_done(proj, tmp_path)
    cfg = config.settings()["voice"]
    old = cfg["provider"]
    cfg["provider"] = "human"
    try:
        job = visuals.plan_jobs(proj)[0]
        assert "record the voice" in job["blocked"] and "engine_args" not in job
        with pytest.raises(SystemExit, match="record the voice"):
            stills.attach(proj, "s01", clip(tmp_path, proj, 4, "s01.mp4"))
    finally:
        cfg["provider"] = old


def test_a_clip_dropped_by_hand_or_replaced_after_its_check_is_not_used(tmp_path):
    proj = make_project()
    stills_done(proj, tmp_path)
    pipeline.make(proj)
    proj.path("clips").mkdir(exist_ok=True)
    shutil.copy(clip(tmp_path, proj, 4, "hand.mp4"), proj.path("clips", "s01.mp4"))
    assert stills.qa(proj) == []
    assert "saga attach" in visuals.status(proj, visuals.plan_jobs(proj))[1][0]["why"]
    stills.attach(proj, "s01", proj.path("clips", "s01.mp4"))        # attaching the file where it lies works
    stills.import_qa(proj, answer_all(proj))
    assert not visuals.status(proj, visuals.plan_jobs(proj))[1]
    shutil.copy(clip(tmp_path, proj, 4, "other.mp4", "red"), proj.path("clips", "s01.mp4"))
    shutil.rmtree(config.CACHE_DIR / "clips")
    assert visuals.status(proj, visuals.plan_jobs(proj))[1], "a replaced file loses its verdict"
    with pytest.raises(SystemExit, match="needs"):
        stills.attach(proj, "s01", clip(tmp_path, proj, 1, "short.mp4"))


def test_real_footage_needs_a_check_and_a_human(tmp_path):
    proj = make_project(changes={"1": {"mode": "real", "film_note_fr": "le devant du pot, filmé par Jaouad"}})
    stills_done(proj, tmp_path)
    assert pipeline.make(proj) == "waiting"                          # footage not there yet
    stills.attach(proj, "s01", clip(tmp_path, proj, 4, "real.mp4"))
    stills.import_qa(proj, answer_all(proj))
    assert pipeline.make(proj) == "waiting-stills"                   # checked, but nobody approved the footage
    assert approve_stills(proj) == 7
    assert pipeline.make(proj) == "waiting-text"


def test_localize_keeps_stills_clips_and_spend(tmp_path, monkeypatch):
    proj = make_project()
    stills_done(proj, tmp_path)
    reply = script_data(["Yogurt and dairy dessert differ.", "Read the front name.", "Yogurt: milk and cultures.",
                         "Compare sugar per hundred grams.", "And the price per kilo.", "Name, ingredients, sugar.", "Send it to family."])
    monkeypatch.setattr(scr.llm, "ask_json", lambda *a, **k: (reply, {}))
    out = scr.localize(proj, "en")
    scr.approve(out)
    assert stills.still_jobs(out) == []
    assert stills.credit_plan(out, visuals.plan_jobs(out))["spent"] == 7


def test_new_paid_broll_needs_a_shot_spec_but_existing_files_still_count(tmp_path):
    proj = scr.import_script(script_data())
    scr.approve(proj)
    config.settings()["visuals"]["broll"]["provider"] = "external"
    try:
        assert pipeline.make(proj) == "waiting-shots"
        pend = json.loads(proj.path("jobs.json").read_text(encoding="utf-8"))["pending"]
        assert all("prompt" not in j and "gen_seconds" not in j for j in pend)
        for j in pend:                                               # clips made before this rule are still usable
            proj.path("clips").mkdir(exist_ok=True)
            shutil.copy(clip(tmp_path, proj, 4, f"{j['id']}.mp4"), proj.path(j["out"]))
        assert pipeline.make(proj) == "waiting-text"
        scr.approve(proj, legacy_broll=True)
        assert not any(j.get("needs_shot_spec") for j in visuals.plan_jobs(proj))
    finally:
        config.settings()["visuals"]["broll"]["provider"] = "mock"


def test_motion_from_a_landscape_still_has_exact_frames_and_no_stretch(tmp_path):
    src = tmp_path / "wide.png"
    media.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=1600x900:d=1", "-frames:v", "1", str(src)])
    out = tmp_path / "m.mp4"
    visuals.animate_still(src, "push_in", 2, out)
    v = next(s for s in media.probe(out)["streams"] if s["codec_type"] == "video")
    assert (v["width"], v["height"], int(v["nb_frames"])) == (1080, 1920, 60)


def test_legacy_scripts_keep_their_cache_key_and_write_no_sidecar():
    proj = store.Project.create("legacy")
    proj.save_script({"series": "reflexe", "language": "fr", "scenes": [
        {"role": "hook", "visual": "broll", "text": "un deux trois", "broll_prompt": "a cup on a table"}]})
    with pytest.raises(SystemExit, match="no voice yet"):
        visuals.plan_jobs(proj)
    proj.path("voice").mkdir()
    store.write_json(proj.path("voice", "timeline.json"), {"gap": 0.12, "scenes": [{"n": 1, "dur": 1.2}]})
    cfg = config.settings()["visuals"]["broll"]
    j = visuals.plan_jobs(proj)[0]
    assert j["key"] == visuals._hash("broll", cfg["provider"], cfg["model"], cfg["resolution"], "a cup on a table", cfg["style"])
    assert j["mode"] == "broll" and "engine_args" not in j and "needs_shot_spec" not in j
    visuals.fulfil(proj, log=lambda *_: None)
    assert proj.path("clips", "s01.mp4").exists() and not proj.path("clips", "s01.json").exists()
