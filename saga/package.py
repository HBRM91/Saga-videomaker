"""Post-ready package: cover image, per-platform copy, hashtags, AI-disclosure checklist, schedule suggestion."""
from __future__ import annotations

import json
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import captions, config, llm, store

FONT_LAT = config.ROOT / "assets" / "fonts" / "NotoSans-Bold.ttf"
FONT_AR = config.ROOT / "assets" / "fonts" / "NotoSansArabic-Bold.ttf"


def _font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)


def make_cover(proj: store.Project) -> Path:
    base = proj.path("cover_base.jpg")
    if not base.exists():
        raise SystemExit("cover_base.jpg missing: run `saga render` first")
    im = Image.open(base).convert("RGB").resize((1080, 1920))
    # darken the top slightly so the title pops on any footage
    shade = Image.new("RGB", im.size, (0, 0, 0))
    mask = Image.linear_gradient("L").rotate(180).resize((1080, 760)).point(lambda v: int(v * 0.55))
    im.paste(shade.crop((0, 0, 1080, 760)), (0, 0), mask)
    d = ImageDraw.Draw(im)
    ht = proj.script.get("hook_title", {})
    cfg = config.settings()["captions"]
    # wrap each title language into lines, then centre the whole block on the chest line (never over the face)
    blocks: list[tuple[str, ImageFont.FreeTypeFont, str, str, int]] = []
    for lang, path, fill, size in (("fr", FONT_LAT, cfg["highlight"], 120), ("ary", FONT_AR, "#FFFFFF", 128)):
        text = (ht.get(lang) or "").strip()
        if not text:
            continue
        f = _font(path, size)
        lines, cur = [], ""
        for w in text.split():  # wrap at ~900px
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) > 900 and cur:
                lines.append(cur); cur = w
            else:
                cur = t
        lines.append(cur)
        for ln in lines:
            blocks.append((ln, f, fill, lang, int(size * 1.25)))
    avatar_first = proj.script["scenes"][0].get("visual") == "avatar"
    y = int(1920 * (cfg.get("face_safe_top", 0.47) if avatar_first else 0.19))   # starts below the collar
    for ln, f, fill, lang, lh in blocks:
        kw = {"direction": "rtl", "language": "ar"} if lang == "ary" else {}
        d.text((540, y + lh // 2), ln, font=f, fill=fill, anchor="mm", stroke_width=10, stroke_fill="black", **kw)
        y += lh
    out = proj.path("cover.jpg")
    im.save(out, quality=92)
    return out


def _schedule(proj: store.Project) -> str | None:
    plan = store.read_json(config.DATA_DIR / "plan.json", [])
    for e in plan:
        if e.get("project") == proj.id:
            return f"{e['date']} {e['time']} ({config.series()['cadence']['timezone']})"
    return None


def build(proj: store.Project) -> dict:
    s = proj.script
    system = llm.prompt("package", brand=llm.brand_context(), platforms=config.platforms())
    user = json.dumps({"script": {"title": s["title"], "series": s["series"], "language": s["language"],
                                  "scenes": [c["text"] for c in s["scenes"]], "hook_title": s.get("hook_title"),
                                  "search_keywords": s.get("search_keywords", []),
                                  "disclaimer": (s.get("factcheck") or {}).get("required_disclaimer", "")}},
                      ensure_ascii=False, indent=1)
    copy, _ = llm.ask_json("package", system, user, max_tokens=3000)
    plat = config.platforms()
    ai_flag = config.brand()["guardrails"]["disclosure"]["ai_avatar"]
    post = {"project": proj.id, "title": s["title"], "video": "final.mp4", "cover": "cover.jpg",
            "schedule": _schedule(proj), "copy": copy,
            "subtitles": sorted(x.stem for x in proj.path("subtitles").glob("*.srt")) if proj.path("subtitles").exists() else [], "ai_disclosure_required": ai_flag,
            "ai_disclosure_steps": {k: plat[k]["ai_label"] for k in ("tiktok", "instagram_reels", "youtube_shorts")} if ai_flag else {}}
    store.write_json(proj.path("post.json"), post)
    make_cover(proj)
    proj.path("post.md").write_text(_post_md(post), encoding="utf-8")
    proj.mark("package")
    return post


def _post_md(p: dict) -> str:
    c = p["copy"]
    tt, ig, yt = c.get("tiktok", {}), c.get("instagram", {}), c.get("youtube", {})
    L = [f"# POST PACK: {p['title']}", "", f"- Video: `{p['video']}`   Cover: `{p['cover']}`   Suggested time: **{p.get('schedule') or 'next free slot'}**", ""]
    if p["ai_disclosure_required"]:
        L += ["## 0. BEFORE POSTING: label the AI avatar (required by the platforms)"] + [f"- **{k}**: {v}" for k, v in p["ai_disclosure_steps"].items()] + [""]
    subs = p.get("subtitles") or []
    L += ["## Which file where",
          "- **TikTok / Instagram Reels**: `final.mp4` (captions burned in, primary language). Other languages: `final_<lang>.mp4` if present, ideally on a language-specific account.",
          "- **YouTube Shorts**: `final_clean.mp4` (NO burned captions) + upload the subtitle files in YouTube Studio -> Subtitles -> Add language -> Upload file: "
          + (", ".join(f"`subtitles/{x}.srt`" for x in subs) or "(run `saga subtitles`)")
          + ". Viewers then pick their language; you can also translate the title/description there.", ""]
    L += ["## TikTok", tt.get("caption", ""), " ".join(tt.get("hashtags", [])), f"Pinned comment: {tt.get('pinned_comment', '')}", "",
          "## Instagram Reels", ig.get("caption", ""), " ".join(ig.get("hashtags", [])), f"Alt text: {ig.get('alt_text', '')}", "",
          "## YouTube Shorts", f"Title: {yt.get('title', '')}", "", yt.get("description", ""), "", "Tags: " + ", ".join(yt.get("tags", [])), "",
          "## After posting (10 minutes that double the reach)",
          "- Reply to the first 10 comments within the hour (a question back works best).",
          "- Pin the comment above. Put any follower question into data/inbox.txt: it feeds the next ideas."]
    return "\n".join(L) + "\n"
