"""Standing delivery model (user, 30 Dec 2026): every video leaves as a RAW file plus separate text and a thumbnail.

    livraison/video.mp4              no burned text at all, voice only (Jaouad or the editor picks the music)
    livraison/sous-titres_<lang>.srt what is said, the voice language first
    livraison/titres-ecran.srt       hook title + giant keywords (French), timed, to add in the editor
    livraison/miniature.jpg          1080x1920 thumbnail with the French title

Free and repeatable: it only reads what `render` already produced and never calls a text API.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from . import captions, config, media, package, render, store, visuals, voice

FOLDER = store.DELIVERY


def voice_lang() -> str:
    return config.settings()["delivery"]["voice_lang"]


def language_warning(script: dict) -> str | None:
    if script.get("language") == voice_lang():
        return None
    return (f"  ! voix en « {script.get('language')} » : le modèle de livraison demande une voix « {voice_lang()} » "
            "(pour la banque : `saga load-bank ... --rank N`, sans --lang)")


def voice_source(proj: store.Project) -> str:
    return str((store.read_json(proj.path("voice", "timeline.json"), {}) or {}).get("source", ""))


def rendered(proj: store.Project) -> bool:
    return all(proj.path(*x).exists() for x in (("base", "video.mp4"), ("voice", "timeline.json"), ("voice", "words.json")))


def blocked(proj: store.Project) -> str | None:
    """Why this project must not be handed over (None: it can)."""
    if not rendered(proj):
        return f"{proj.id} has no render yet: run `saga make {proj.id}` first"
    if voice_source(proj) == "native":
        return "coupe guide (voix du moteur vidéo, chiffres mal prononcés) : pas de livraison, ne pas publier"
    spoken = (store.read_json(proj.path("voice", "timeline.json"), {}) or {}).get("script")
    if spoken and spoken != voice.spoken_hash(proj.script):
        return (f"the spoken lines changed since the voice was made: redo the voice (`saga make {proj.id} --redo` for a synthetic one, "
                f"`saga voice-import` for a recording)")
    old = proj.state["stages"].get("render", {}).get("inputs")
    if old and old != render.fingerprint(proj, visuals.plan_jobs(proj)):
        return f"the voice, a clip or an on-screen text changed since the render: run `saga make {proj.id}`"
    return None


def discard(proj: store.Project) -> None:
    shutil.rmtree(proj.path(FOLDER), ignore_errors=True)


def refresh(proj: store.Project, log=print) -> None:
    """After subtitles change: rebuild the delivery if the video is current, otherwise remove it and say why."""
    if not rendered(proj):
        return
    reason = blocked(proj)
    if reason:
        discard(proj)
        log(f"delivery: {reason}")
    else:
        log(f"delivery: {build(proj)}")


def build(proj: store.Project) -> Path:
    reason = blocked(proj)
    if reason:
        discard(proj)
        raise SystemExit(reason)
    video = proj.path("base", "video.mp4")
    s = proj.script
    lang = s["language"]
    # translations already written by Claude are free to re-time; a missing one never blocks the delivery
    cached = store.read_json(proj.path("subtitles", "translations.json"), {})
    extras = [x for x in cached if x != lang]
    langs = captions.export_subtitles(proj, extras)

    out = proj.path(FOLDER)
    discard(proj)                                 # only this module writes here
    out.mkdir()
    for code in langs:
        shutil.copyfile(proj.path("subtitles", f"{code}.srt"), out / f"sous-titres_{code}.srt")
    timeline = store.read_json(proj.path("voice", "timeline.json"))
    (out / "titres-ecran.srt").write_text(captions.titles_srt(s, timeline), encoding="utf-8")

    audio = proj.path("base", "audio_voix.m4a")
    render._mix_audio(proj.path("voice", "master.wav"), media.duration(video), audio, music=False)
    media.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0",
               "-c", "copy", "-movflags", "+faststart", "-shortest", str(out / "video.mp4")])
    audio.unlink()
    shutil.copyfile(package.make_cover(proj), out / "miniature.jpg")
    proj.mark("delivery", folder=FOLDER, language=lang, subtitles=langs)
    return out
