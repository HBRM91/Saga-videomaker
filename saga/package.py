"""Post-ready package: cover image, per-platform copy, hashtags, AI-disclosure checklist, schedule suggestion."""
from __future__ import annotations

import datetime as dt
import json
import re
import tempfile
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import captions, config, llm, media, render, store

FONT_LAT = config.ROOT / "assets" / "fonts" / "NotoSans-Bold.ttf"
PLATFORM_NAMES = {"tiktok": "TikTok", "instagram_reels": "Instagram Reels", "youtube_shorts": "YouTube Shorts"}

# caption lint (the published reels carried 6-10 hashtags and 450-824 characters)
MAX_HASHTAGS, CAPTION_WARN, CAPTION_MAX, FIRST_LINE_MAX = 5, 220, 300, 125
_HASHTAG = re.compile(r"#\w+")
# "comment this word / emoji": a quoted word, "le mot", an emoji, or a word in capitals right after the verb
_EMOJI = "[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B55]"
_OBJ = (r"""(?:[«"“'‘]\s*[^»"”'’\n]{1,25}[»"”'’]|(?i:(?:le|ce) mot|the word|this (?:word|emoji)|(?:l['’]|un |an )?[ée]moji)\b|"""
        + _EMOJI + r"""|\b[A-ZÀ-ÖØ-Þ]{2,}\b)""")
_FILL = r"(?:-(?i:moi|nous))?[\s:]*(?:(?i:juste|simplement|just)\s+)?(?:(?i:un|une|avec|with)\s+)?"
_BAIT_DIRECT = re.compile(r"\b(?:(?i:commente[zr]?)" + _FILL + r"(?:\d\b|" + _OBJ + r")"
                          # English "comment X below / and ...": alone, "comment" is the French "how"
                          r"|(?i:comment)\s+" + _OBJ + r"(?=[^.!?\n]*\b(?i:below|and|to get|for|if)\b)(?![^?]*\?))")
# these verbs are ordinary cooking/reading verbs: bait only when the same sentence is about the comment section
_IN_COMMENTS = re.compile(r"(?i)\bcommentaires?\b|\bin (?:the )?comments?\b|\bcomments? below\b|كومونتير|كومنتير")
_BAIT_IN_COMMENT = re.compile(r"\b(?i:écris|écrivez|tape[zr]?|mets|mettez|laisse[zr]?|balance[zr]?|type|drop|write)\b" + _FILL
                              + r"(?:\d\b|" + _OBJ + ")")
_BAIT_ANY = re.compile(
    r"(?i)\b(?:tag|tague[zr]?|identifie[zr]?|mentionne[zr]?)(?:-(?:moi|nous))?\s+(?:quelqu['’]un|(?:\d+|un|une|deux|trois|quatre|cinq|a|two|three|your|tes|ton|ta)\s+"
    r"(?:de\s+tes\s+|of\s+your\s+)?(?:ami|amie|pote|personne|proche|copain|copine|friend|people|budd))"
    r"|(?:طاڭي|طاگي|طاكي|تاڭي|تاگي|منشن)\S*\s.{0,20}?(?:صحاب|صاحب|حباب)"
    r"|(?:كتب|كتبو|حط|حطو)\s+(?:ليا\s+|لينا\s+)?(?:كلمة|إيموجي|ايموجي|«|\")")
_CTAS = [re.compile(rx, re.I) for rx in (
    r"\b(?:envoie|envoyez|partage|partagez|share)\b|صيفط|شارك|بارطاجي",
    r"\b(?:abonne|abonnez|suis-moi|suivez|follow|subscribe)\b|تبعني|تابعني",
    r"\b(?:enregistre|enregistrez|sauvegarde|sauvegardez|save)\b",
    r"\b(?:commente|commentez|en commentaires?|dis-(?:le-)?moi|dites-(?:le-)?moi)\b|كومونتير|كومنتير",
    r"\blike[zr]?\b",
    r"\blien en bio\b")]


def _bait(text: str) -> str | None:
    for sentence in re.split(r"(?<=[.!?؟\n])", text):
        m = _BAIT_DIRECT.search(sentence) or _BAIT_ANY.search(sentence)
        if not m and _IN_COMMENTS.search(sentence):
            m = _BAIT_IN_COMMENT.search(sentence)
        if m:
            return m.group(0).strip()
    return None


def _text_errors(text: str, where: str) -> list[str]:
    """Rules for any published text: our own handle only, no engagement bait."""
    err = []
    handles = config.brand().get("persona", {}).get("handles") or {}
    ours = {str(h).lstrip("@").casefold() for h in handles.values() if h}
    if ours:
        for h in re.findall(r"(?<!\w)@(jaouad[\w.]*)", text, re.I):
            if h.rstrip(".").casefold() not in ours:
                mine = ", ".join(sorted("@" + x for x in ours))
                err.append(f"{where} : compte « @{h.rstrip('.')} » inconnu, nos comptes sont : {mine}")
    bait = _bait(text)
    if bait:
        err.append(f"{where} : appât à commentaires ou à identifications (« {bait} »), pénalisé par les plateformes")
    return err


def _tags(block: dict) -> list[str]:
    items = block.get("hashtags") or []
    return ["#" + t.lstrip("#") for item in ([items] if isinstance(items, str) else items) for t in str(item).split()]


def lint_caption(caption: str, hashtags: list[str], series: str | None, where: str) -> tuple[list[str], list[str]]:
    err, warn = [], []
    caption = unicodedata.normalize("NFC", caption or "")
    tags = _HASHTAG.findall(caption) + [unicodedata.normalize("NFC", t) for t in hashtags]
    if not _HASHTAG.sub("", caption).strip():
        err.append(f"{where} : légende vide")
    if len(tags) > MAX_HASHTAGS:
        err.append(f"{where} : {len(tags)} hashtags, maximum {MAX_HASHTAGS}")
    tag = (config.series()["series"].get(series) or {}).get("tag")
    if tag and tag.casefold() not in (t.casefold() for t in tags):
        err.append(f"{where} : le hashtag de la série manque ({tag})")
    body = re.sub(r"(?:\s*#\w+)+\s*$", "", caption).strip()        # what is read before the hashtags
    if len(body) > CAPTION_MAX:
        err.append(f"{where} : {len(body)} caractères avant les hashtags, maximum {CAPTION_MAX}")
    elif len(body) > CAPTION_WARN:
        warn.append(f"{where} : {len(body)} caractères avant les hashtags, viser {CAPTION_WARN} au plus")
    first = body.split("\n")[0]
    if len(first) > FIRST_LINE_MAX:
        warn.append(f"{where} : première ligne de {len(first)} caractères, coupée après {FIRST_LINE_MAX}")
    if sum(bool(c.search(body)) for c in _CTAS) > 1:
        warn.append(f"{where} : plus d'un appel à l'action, en garder un seul")
    return err + _text_errors(caption, where), warn


def lint_copy(copy: dict, series: str) -> tuple[list[str], list[str]]:
    """(errors, warnings) for the platform copy. Run by `saga import-package` and by build()."""
    err, warn = [], []
    for key, where in (("instagram", "Instagram"), ("tiktok", "TikTok")):
        block = copy.get(key) or {}
        e, w = lint_caption(block.get("caption", ""), _tags(block), series, where)
        err, warn = err + e, warn + w
    for key, block in copy.items():
        for field, value in (block.items() if isinstance(block, dict) else []):
            if isinstance(value, str) and field != "caption" and key != "cover_text":
                err += _text_errors(value, f"{key}.{field}")
    return err, warn


def needs_ai_label(script: dict) -> bool:
    """True unless every scene is a real filmed shot: AI b-roll and images count, not only the avatar."""
    return any((sc.get("shot") or {}).get("mode") != "real" for sc in script["scenes"])


def make_cover(proj: store.Project) -> Path:
    base = proj.path("cover_base.jpg")
    if not base.exists():
        raise SystemExit("cover_base.jpg missing: run `saga render` first")
    im = Image.open(base).convert("RGB").resize((1080, 1920))
    # darken the top slightly so the title pops on any footage
    shade = Image.new("RGB", im.size, (0, 0, 0))
    mask = Image.linear_gradient("L").rotate(180).resize((1080, 760)).point(lambda v: int(v * 0.55))
    im.paste(shade.crop((0, 0, 1080, 760)), (0, 0), mask)
    out = proj.path("cover.jpg")
    title = proj.script.get("hook_title") or {}
    wanted = {x: title[x] for x in config.settings()["delivery"]["cover_langs"] if title.get(x)}   # none: every language
    ass = captions.hook_ass(dict(proj.script, hook_title=wanted or title), proj.path("cover.ass"))     # libass: font fallback for '%' and French in Darija titles
    plain = proj.path("cover_plain.png")
    im.save(plain)
    media.run(["ffmpeg", "-y", "-v", "error", "-i", plain.name, "-vf",
               f"ass={ass.relative_to(proj.dir).as_posix()}:fontsdir={render._fonts_arg()}",
               "-frames:v", "1", "-update", "1", "-q:v", "2", out.name], cwd=proj.dir)
    plain.unlink()
    return out


def _schedule(proj: store.Project) -> str | None:
    plan = store.read_json(config.DATA_DIR / "plan.json", [])
    for e in plan:
        if e.get("project") == proj.id:
            return f"{e['date']} {e['time']} ({config.series()['cadence']['timezone']})"
    return None


def build(proj: store.Project, copy: dict | None = None) -> dict:
    """Post pack. `copy` = platform copy written by Claude in the session (tiktok/instagram/youtube); otherwise generated by an API model."""
    s = proj.script
    if copy is None:
        copy = store.read_json(proj.path("post_copy.json"))      # written by `saga import-package`
    if copy is None:
        system = llm.prompt("package", brand=llm.brand_context(), platforms=config.platforms())
        user = json.dumps({"script": {"title": s["title"], "series": s["series"], "language": s["language"],
                                  "scenes": [c["text"] for c in s["scenes"]], "hook_title": s.get("hook_title"),
                                  "search_keywords": s.get("search_keywords", []),
                                  "series_tag": config.series()["series"].get(s["series"], {}).get("tag", ""),
                                  "disclaimer": (s.get("factcheck") or {}).get("required_disclaimer", "")}},
                      ensure_ascii=False, indent=1)
        copy, _ = llm.ask_json("package", system, user, max_tokens=3000)
    errors, warnings = lint_copy(copy, s["series"])
    if errors:
        raise SystemExit("Texte de publication à corriger (puis `saga import-package`) :\n  - " + "\n  - ".join(errors))
    for w in warnings:
        print("  attention :", w)
    plat = config.platforms()
    ai_flag = needs_ai_label(s)
    voice_source = str((store.read_json(proj.path("voice", "timeline.json"), {}) or {}).get("source", ""))
    post = {"project": proj.id, "title": s["title"], "voice_source": voice_source, 
            "video": "final.mp4" if voice_source == "native" else "livraison/video.mp4",
            "cover": "cover.jpg" if voice_source == "native" else "livraison/miniature.jpg",
            "schedule": _schedule(proj), "copy": copy,
            "subtitles": sorted(x.stem for x in proj.path("subtitles").glob("*.srt")) if proj.path("subtitles").exists() else [], "ai_disclosure_required": ai_flag,
            "ai_disclosure_steps": {k: plat[k]["ai_label"] for k in ("tiktok", "instagram_reels", "youtube_shorts")} if ai_flag else {}}
    store.write_json(proj.path("post.json"), post)
    make_cover(proj)
    proj.path("post.md").write_text(_post_md(post), encoding="utf-8")
    proj.mark("package")
    return post


def _caption_block(block: dict) -> str:
    """Exactly what gets pasted: the caption, then the hashtags."""
    return "\n\n".join(x for x in (str(block.get("caption", "")).strip(), " ".join(_tags(block))) if x)


def _fence(text: str) -> list[str]:
    return ["```text", text, "```"]


def _post_md(p: dict) -> str:
    c = p["copy"]
    tt, ig, yt = c.get("tiktok", {}), c.get("instagram", {}), c.get("youtube", {})
    L = [f"# KIT DE PUBLICATION : {p['title']}", "",
         f"- Vidéo : `{p['video']}`   Couverture : `{p['cover']}`   Heure conseillée : **{p.get('schedule') or 'prochain créneau libre'}**", ""]
    if p["ai_disclosure_required"]:
        L += ["## 0. AVANT DE PUBLIER : activer l'étiquette IA (images, vidéo ou son générés par IA)"]
        L += [f"- **{PLATFORM_NAMES[k]}** : {v}" for k, v in p["ai_disclosure_steps"].items()] + [""]
    else:
        L += ["## 0. Étiquette IA", "Pas nécessaire pour les images (tous les plans sont filmés). L'activer quand même si la voix est générée par IA.", ""]
    subs = p.get("subtitles") or []
    L += ["## Musique", "Musique choisie : ______________________ (à noter après publication avec `--music`)", ""]
    if p.get("voice_source") == "native":
        L += ["## COUPE GUIDE : NE PAS PUBLIER",
              "La voix vient du moteur vidéo et peut se tromper sur les chiffres. Il n'y a pas de dossier de livraison : "
              "enregistrer la voix, puis `saga voice-import` et `saga make`.", ""]
    else:
        if p.get("voice_source") == "tts":
            L += ["## Voix provisoire",
                  "La voix est une synthèse. La remplacer par la voix de Jaouad avant publication (`saga voice-import`, puis `saga make`).", ""]
        L += ["## Fichiers livrés (dossier `livraison/`)",
              "- `video.mp4` : vidéo brute, sans aucun texte, avec la voix seule (la musique est à ajouter).",
              "- Sous-titres : " + (", ".join(f"`sous-titres_{x}.srt`" for x in subs) or "(dans `livraison/`)") + ".",
              "- `titres-ecran.srt` : le titre et les mots-clés géants, avec leur minutage.",
              "- `miniature.jpg` : la couverture du reel.", "",
              "**Avant de publier :** ajouter le titre dès la première image et les mots-clés (fichier `titres-ecran.srt`), puis la musique.",
              "Sur YouTube, les fichiers de sous-titres s'importent dans YouTube Studio -> Sous-titres.", ""]
    L += ["## TikTok", *_fence(_caption_block(tt)), f"Commentaire épinglé : {tt.get('pinned_comment', '')}", "",
          "## Instagram Reels", *_fence(_caption_block(ig)), f"Texte alternatif : {ig.get('alt_text', '')}", "",
          "## YouTube Shorts", "Titre :", *_fence(yt.get("title", "")), "Description :", *_fence(yt.get("description", "")),
          "Mots-clés : " + ", ".join(yt.get("tags", [])), "",
          "## Après publication",
          f"- Noter la publication : `saga published {p['project']} --url <lien> --ai-label oui|non --caption-file <légende.txt> --music \"<titre>\"`",
          "- Répondre aux 10 premiers commentaires dans l'heure (une question en retour marche le mieux).",
          "- Épingler le commentaire ci-dessus. Noter chaque question d'abonné dans `data/inbox.txt` : elle nourrit les prochaines idées."]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ what was really published
def publish(proj: store.Project, url: str, ai_label: bool, caption: str, music: str | None = None) -> dict:
    """publish.json: one record per platform, compared with the post pack at the time of publication."""
    platform = next((v for k, v in (("instagram.com", "instagram"), ("tiktok.com", "tiktok"), ("youtu", "youtube")) if k in url), "autre")
    pack = (store.read_json(proj.path("post.json"), {}) or {}).get("copy")
    differs = None
    if pack:
        texts = {k: _caption_block(pack.get(k) or {}) for k in ("instagram", "tiktok")}
        texts["youtube"] = (pack.get("youtube") or {}).get("description", "")

        def norm(t: str) -> str:
            return " ".join(unicodedata.normalize("NFC", t).split())
        differs = norm(caption) not in [norm(texts[k]) for k in ([platform] if platform in texts else texts)]
    entry = {"url": url, "published_at": dt.datetime.now().isoformat(timespec="seconds"), "ai_label": ai_label,
             "ai_label_required": needs_ai_label(proj.script), "caption": caption.strip(), "caption_differs": differs, "music": music}
    data = store.read_json(proj.path("publish.json"), {})
    data[platform] = entry
    store.write_json(proj.path("publish.json"), data)
    return entry


def publish_flags(proj: store.Project) -> list[str]:
    out = []
    for platform, e in store.read_json(proj.path("publish.json"), {}).items():
        if e.get("ai_label_required") and not e.get("ai_label"):
            out.append(f"publié sans étiquette IA ({platform}) : {e.get('url')}")
        if e.get("caption_differs"):
            out.append(f"légende publiée différente du pack ({platform}) : {e.get('url')}")
    return out


# ------------------------------------------------------------------ last check of any final MP4
QUESTIONS = ["Le titre est-il complet dès l'image 0 ?",
             "Les chiffres sont-ils lisibles sur un téléphone ?",
             "Aucun mot coupé à l'écran ?",
             "Aucun cadre vide, logo ou fausse écriture ?",
             "Le liquide sort-il seulement d'une ouverture ouverte ?",
             "L'étiquette IA est-elle activée ?"]


def _numbered_captions(ass: Path) -> list[float]:
    """Middle of each on-screen caption holding a number or % (the word-by-word events of one caption are merged)."""
    def secs(t: str) -> float:
        h, m, s = t.split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)

    spans: list[list] = []
    for line in ass.read_text(encoding="utf-8").splitlines():
        f = line.split(",", 9)
        if not line.startswith("Dialogue:") or len(f) < 10 or f[3] == "Guide":
            continue
        text = re.sub(r"\{[^}]*\}", "", f[9]).replace(r"\N", " ")
        if not re.search(r"[\d%٪]", text):
            continue
        words, t0, t1 = sorted(text.split()), secs(f[1]), secs(f[2])
        if spans and spans[-1][0] == words and t0 - spans[-1][2] < 0.1:
            spans[-1][2] = t1
        else:
            spans.append([words, t0, t1])
    return [round((t0 + t1) / 2, 2) for _w, t0, t1 in spans]


def _sheet(video: Path, times: list[float], length: float, out: Path) -> None:
    w, h, bar, cols = 360, 640, 40, 4
    rows = (len(times) + cols - 1) // cols
    sheet = Image.new("RGB", (w * cols, (h + bar) * rows + 40 * len(QUESTIONS) + 20), "black")
    draw, font = ImageDraw.Draw(sheet), ImageFont.truetype(str(FONT_LAT), 24)
    with tempfile.TemporaryDirectory() as tmp:
        for k, t in enumerate(times):
            x, y = (k % cols) * w, (k // cols) * (h + bar)
            draw.text((x + 10, y + 6), f"{t:.1f} s", fill="white", font=font)
            frame = Path(tmp) / f"{k}.png"
            media.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{max(min(t, length - 0.25), 0):.3f}", "-i", str(video),
                       "-frames:v", "1", "-update", "1", str(frame)])
            if not frame.exists():
                continue
            with Image.open(frame) as im:
                im = im.convert("RGB")
                im.thumbnail((w, h))
                sheet.paste(im, (x + (w - im.width) // 2, y + bar + (h - im.height) // 2))
    for k, q in enumerate(QUESTIONS):
        draw.text((10, rows * (h + bar) + 10 + 40 * k), f"{q}   oui / non", fill="white", font=font)
    sheet.save(out, quality=90)


def precheck(video: Path, caption_file: Path | None = None) -> dict:
    """Checks a final MP4, even one edited outside the pipeline, and draws the contact sheet a person answers."""
    video = Path(video)
    for f in (video, caption_file):
        if f and not Path(f).is_file():
            raise SystemExit(f"Fichier introuvable : {f}")
    media.need_ffmpeg()
    errors, warnings = render.verify(video), []
    folder = video.resolve().parent
    project = folder.parent if folder.name == store.DELIVERY else folder
    length = media.duration(video)
    if length > 30:
        warnings.append(f"la vidéo dure {length:.1f} s : plus de 30 s")
    cut = render.first_cut(video)
    if cut is None:
        warnings.append("aucun premier changement de plan détecté (attendu avant 3 s)")
    elif cut > 3.0:
        warnings.append(f"premier changement de plan à {cut:.1f} s : après 3 s")
    if caption_file:
        series = (store.read_json(project / "script.json", {}) or {}).get("series")
        e, w = lint_caption(Path(caption_file).read_text(encoding="utf-8-sig"), [], series, "Légende")
        errors, warnings = errors + e, warnings + w
    ass = project / "captions.ass"
    times = [0.0, 1.0, 3.0] + (_numbered_captions(ass) if ass.exists() else [])
    sheet = (project if folder.name == store.DELIVERY else video.parent) / f"{video.stem}_precheck.jpg"
    _sheet(video, times, length, sheet)
    return {"errors": errors, "warnings": warnings, "frames": times, "sheet": sheet}
