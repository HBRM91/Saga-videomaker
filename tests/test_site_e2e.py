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
        b = p.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])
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
    assert len(links) == 11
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


def mobile_ctx(browser, **kw):
    return browser.new_context(viewport={"width": 390, "height": 844}, permissions=["microphone"], **kw)


def test_mobile_default_route_is_aujourdhui_with_tabbar(browser, base_url):
    ctx = mobile_ctx(browser)
    page = ctx.new_page()
    page.goto(base_url + "/index.html")
    page.wait_for_selector("#aujourdhui.on")
    assert page.is_visible(".tabbar")
    assert page.get_attribute('.tabbar a[href="#aujourdhui"]', "aria-current") == "page"
    assert page.is_visible("text=Je commence")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    ctx.close()


def test_jaouad_full_journey(browser, base_url):
    ctx = mobile_ctx(browser)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base_url + "/index.html#aujourdhui")
    page.click("text=Je commence")
    page.wait_for_selector(".jcheck")
    assert page.is_disabled("text=C’est filmé")
    page.check(".jcheck input >> nth=0")
    page.click("text=C’est filmé")
    rank = page.evaluate("Object.keys(JSON.parse(localStorage.getItem('studio.suivi')))[0]")
    assert page.evaluate(f"JSON.parse(localStorage.getItem('studio.suivi'))['{rank}'].s") == "filme"
    page.wait_for_selector(".prompt")
    assert page.inner_text(".pline .ar") != ""
    page.click("text=Repère FR")
    assert page.is_visible(".pline .fr")
    page.click("text=Défiler")
    page.wait_for_timeout(700)
    assert page.evaluate("document.querySelector('.prompt').scrollTop") > 0
    page.click("text=Pause")
    page.click("text=J’ai lu, je m’enregistre")
    page.get_by_role("button", name="Enregistrer", exact=True).click()
    page.wait_for_timeout(1200)
    page.get_by_role("button", name="Arrêter", exact=True).click()
    page.wait_for_selector("audio.jaudio")
    assert page.get_attribute("a:has-text('Télécharger ma voix')", "download").startswith(f"voix_{rank}.")
    page.click("text=C’est bon, je passe à la validation")
    assert page.is_disabled("text=À corriger")
    page.fill("textarea", "Refaire la fin")
    page.click("text=À corriger")
    st = page.evaluate(f"JSON.parse(localStorage.getItem('studio.suivi'))['{rank}']")
    assert st["s"] == "monte" and st["note"] == "À corriger : Refaire la fin"
    assert errors == []
    ctx.close()


def test_validate_button_sets_valide(browser, base_url):
    ctx = mobile_ctx(browser)
    page = ctx.new_page()
    page.goto(base_url + "/index.html#aujourdhui")
    page.click("text=Je commence")
    page.click(".jstep:has-text('Valider')")
    page.click("button:has-text('Je valide')")
    rank = page.evaluate("Object.keys(JSON.parse(localStorage.getItem('studio.suivi')))[0]")
    assert page.evaluate(f"JSON.parse(localStorage.getItem('studio.suivi'))['{rank}'].s") == "valide"
    ctx.close()


def test_role_jaouad_reduces_navigation(browser, base_url):
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page()
    page.route("**/api/me", lambda r: r.fulfill(status=200, content_type="application/json", body='{"role":"jaouad"}'))
    page.route("**/api/state/suivi", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
    page.goto(base_url + "/index.html")
    page.wait_for_selector("#aujourdhui.on")
    visible = [a.get_attribute("href") for a in page.query_selector_all("#nav a") if a.is_visible()]
    assert visible == ["#aujourdhui", "#banque", "#sources", "#reels"]
    page.goto(base_url + "/index.html#editeur")
    page.wait_for_selector("#aujourdhui.on")
    ctx.close()
