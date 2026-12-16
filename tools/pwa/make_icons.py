import pathlib
from playwright.sync_api import sync_playwright

site = pathlib.Path(__file__).resolve().parent.parent.parent / "docs" / "bank" / "site"
svg = (site / "logo.svg").read_text(encoding="utf-8")
(site / "pwa").mkdir(exist_ok=True)

def render(size, pad, name, page):
    inner = int(size * (1 - 2 * pad))
    page.set_viewport_size({"width": size, "height": size})
    page.set_content(f'<body style="margin:0;background:#7B1E3A;display:grid;place-items:center;width:{size}px;height:{size}px">'
                     f'<div style="width:{inner}px;height:{inner}px">{svg.replace("<svg ", "<svg width=%d height=%d " % (inner, inner), 1)}</div></body>')
    page.screenshot(path=str(site / "pwa" / name))

with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    render(192, 0.0, "icon-192.png", pg); render(512, 0.0, "icon-512.png", pg); render(512, 0.12, "icon-maskable-512.png", pg)
    b.close()
print("icônes PWA écrites")
