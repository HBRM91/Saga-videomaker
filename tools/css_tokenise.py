"""Remplace les couleurs hex de app.css par des variables (var(--…)). Usage: python3 tools/css_tokenise.py docs/bank/site/app.css"""
import pathlib, re, sys

MAP = {
    "#fff": "surf", "#fdf0d5": "warn-bg", "#dcf3e6": "ok-bg", "#2a4a9b": "info", "#e8eefc": "info-bg",
    "#fde3e0": "bad-bg", "#f3e6f6": "violet-bg", "#eee": "line", "#6b2a86": "violet", "#1f7a4d": "ok",
    "#fff6e0": "note-bg", "#f7f4ee": "soft", "#f1ece2": "chip", "#f0dca8": "note-line", "#e9f6ef": "ok-bg",
    "#bfe3cf": "ok-line", "#555": "mute", "#ffd23f": "gold", "#fbf9f5": "soft", "#faf7f2": "bg",
    "#eef2ff": "info-bg", "#cfd8f6": "info-line", "#c8962b": "gold", "#c2410c": "warn", "#b7791f": "warn",
    "#b42318": "bad", "#8a6d00": "warn", "#7b1e3a": "acc", "#6b7280": "mute", "#4b4338": "ink",
    "#3a0f1c": "acc", "#1f2328": "ink", "#111": "ink", "#000": "ink", "#e7e1d6": "line",
}
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")

def convert(css: str) -> str:
    css = re.sub(r"(?<![-\w])(color|fill|stroke)\s*:\s*#fff\b", r"\1:var(--acc-ink)", css, flags=re.I)
    def sub(m):
        key = m.group(0).lower()
        if key not in MAP:
            raise SystemExit(f"couleur sans token: {m.group(0)}")
        return f"var(--{MAP[key]})"
    return HEX.sub(sub, css)

if __name__ == "__main__":
    p = pathlib.Path(sys.argv[1])
    p.write_text(convert(p.read_text(encoding="utf-8")), encoding="utf-8")
    print("ok", p)
