import functools, http.server, pathlib, threading
import pytest

pw = pytest.importorskip("playwright.sync_api")
ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "docs" / "bank" / "site"


@pytest.fixture(scope="module")
def base_url():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


def open_page(browser, base_url, w, h, scheme="light"):
    ctx = browser.new_context(viewport={"width": w, "height": h}, color_scheme=scheme)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base_url + "/index.html#banque")
    page.wait_for_selector("#list .card")
    return ctx, page, errors


@pytest.mark.parametrize("w,h", [(390, 844), (1280, 800)])
def test_no_horizontal_overflow_and_no_js_errors(browser, base_url, w, h):
    ctx, page, errors = open_page(browser, base_url, w, h)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert errors == []
    ctx.close()


def test_navigation_between_sections(browser, base_url):
    ctx, page, _ = open_page(browser, base_url, 1280, 800)
    page.click('#nav a[href="#sources"]')
    page.wait_for_selector("#sources.on")
    assert page.get_attribute('#nav a[href="#sources"]', "aria-current") == "page"
    assert page.get_attribute('#nav a[href="#banque"]', "aria-current") is None
    ctx.close()


def test_mobile_drawer_opens_and_closes(browser, base_url):
    ctx, page, _ = open_page(browser, base_url, 390, 844)
    assert not page.is_visible(".side")
    page.click("#menu-btn")
    assert page.is_visible(".side")
    page.click('#nav a[href="#plan"]')
    page.wait_for_selector("#plan.on")
    page.wait_for_function("!document.querySelector('.side').classList.contains('open')")
    ctx.close()


def test_dark_theme_follows_system_and_toggle(browser, base_url):
    ctx, page, _ = open_page(browser, base_url, 1280, 800, scheme="dark")
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    page.click("#theme-btn")
    assert page.evaluate("document.documentElement.dataset.theme") == "light"
    ctx.close()


def test_no_letter_icons_in_nav(browser, base_url):
    ctx, page, _ = open_page(browser, base_url, 1280, 800)
    links = page.query_selector_all("#nav a")
    assert len(links) == 10
    for a in links:
        assert a.query_selector("svg.ic"), a.inner_text()
    assert page.query_selector(".logo") is None
    ctx.close()


def test_every_tab_mounts_without_errors(browser, base_url):
    ctx, page, errors = open_page(browser, base_url, 1280, 800)
    for sid in ("sources", "linkedin", "reels", "podcast", "marque", "atelier", "editeur", "outils", "plan"):
        page.click(f'#nav a[href="#{sid}"]')
        page.wait_for_selector(f"#{sid}.on")
        page.wait_for_function(f"document.querySelector('#{sid}').children.length > 0")
    assert errors == []
    ctx.close()


def test_service_worker_registers_and_manifest_loads(browser, base_url):
    ctx, page, _ = open_page(browser, base_url, 390, 844)
    page.wait_for_function("navigator.serviceWorker.ready.then(()=>true)", timeout=10000)
    assert page.evaluate("fetch('manifest.webmanifest').then(r=>r.json()).then(j=>j.short_name)") == "Chef Jaouad"
    ctx.close()


def test_suivi_syncs_with_server_when_connected(browser, base_url):
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page()
    puts = []
    page.route("**/api/me", lambda r: r.fulfill(status=200, content_type="application/json", body='{"role":"jaouad"}'))
    page.route("**/api/state/suivi", lambda r: r.fulfill(status=200, content_type="application/json",
        body='{"1":{"s":"valide","updatedAt":9999999999999,"updatedBy":"operateur"}}'))
    def on_put(r):
        puts.append((r.request.url.rsplit("/", 1)[1], r.request.post_data))
        r.fulfill(status=200, content_type="application/json", body='{"ok":true}')
    page.route("**/api/state/suivi/*", on_put)
    page.goto(base_url + "/index.html#banque")
    page.wait_for_selector("#list .card")
    page.wait_for_function("JSON.parse(localStorage.getItem('studio.suivi')||'{}')['1']?.s === 'valide'")
    page.evaluate("SUIVI.set('2', {s:'filme'})")
    page.wait_for_timeout(1000)
    assert any(k == "2" and '"filme"' in body for k, body in puts), puts
    ctx.close()


def test_suivi_works_offline_when_not_connected(browser, base_url):
    ctx, page, errors = open_page(browser, base_url, 1280, 800)
    page.evaluate("SUIVI.set('3', {s:'a_tourner'})")
    assert page.evaluate("JSON.parse(localStorage.getItem('studio.suivi'))['3'].s") == "a_tourner"
    assert errors == []
    ctx.close()
