import functools, http.server, json, pathlib, threading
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
    assert len(links) == 16
    for a in links:
        assert a.query_selector("svg.ic"), a.inner_text()
    assert page.query_selector(".logo") is None
    ctx.close()


def test_every_tab_mounts_without_errors(browser, base_url):
    ctx, page, errors = open_page(browser, base_url, 1280, 800)
    for sid in ("sources", "commentaires", "veille", "statistiques", "linkedin", "reels", "podcast", "marque", "atelier", "editeur", "outils", "plan", "fabrique", "aide"):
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
    assert visible == ["#aujourdhui", "#banque", "#commentaires", "#fabrique", "#reels", "#sources", "#aide"]
    page.goto(base_url + "/index.html#editeur")
    page.wait_for_selector("#aujourdhui.on")
    ctx.close()


# ---------- Chef Copilote ----------
import json as _json


def copilot_page(browser, base_url, role="operateur", w=1280, h=800, chat=None, budget=None):
    ctx = browser.new_context(viewport={"width": w, "height": h})
    page = ctx.new_page()
    errors, sent = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    ok = lambda body, status=200: dict(status=status, content_type="application/json", body=_json.dumps(body))
    page.route("**/api/me", lambda r: r.fulfill(**ok({"role": role})))
    page.route("**/api/state/suivi", lambda r: r.fulfill(**ok({})))
    page.route("**/api/chat/history", lambda r: r.fulfill(**ok({"messages": []})))
    page.route("**/api/chat/budget", lambda r: r.fulfill(**ok(budget or {"day": {"spent": 0.4, "cap": 2}, "month": {"spent": 3, "cap": 25}, "remaining": 1.6, "actif": True})))

    def on_chat(r):
        sent.append(_json.loads(r.request.post_data))
        status, body = chat or (200, {"text": "Réponse de test.", "statut": "brouillon_ia", "lint": {"ok": True, "problems": []}, "flagged": False, "label": None, "sources": [], "actions": [], "provider": "openai"})
        r.fulfill(**ok(body, status))
    page.route("**/api/chat", on_chat)
    page.goto(base_url + "/index.html")
    page.wait_for_selector("main > section.on")
    return ctx, page, errors, sent


def test_copilot_opens_with_keyboard_and_answers_as_plain_text(browser, base_url):
    evil = 'Voici <img src=x onerror="window.__pwned=1"> un brouillon.'
    chat = (200, {"text": evil, "statut": "brouillon_ia", "lint": {"ok": True, "problems": []}, "flagged": False, "label": "à vérifier",
                  "sources": [{"title": "Miel", "url": "https://exemple.org/source"}, {"title": "x", "url": "javascript:alert(1)"}], "actions": [], "provider": "claude"})
    ctx, page, errors, sent = copilot_page(browser, base_url, chat=chat)
    assert not page.is_visible("#cp")
    page.keyboard.press("Control+j")
    page.wait_for_selector("#cp.open")
    page.fill("#cp textarea", "Parle du miel")
    page.keyboard.press("Enter")
    page.wait_for_selector("#cp .cp-msg.bot .cp-acts")
    bot = page.inner_text("#cp .cp-msg.bot")
    assert "<img" in bot and "Brouillon IA" in bot and "à vérifier" in bot
    assert page.evaluate("window.__pwned") is None
    assert page.locator("#cp .cp-msg.bot img").count() == 0
    hrefs = page.eval_on_selector_all("#cp .cp-src a", "els => els.map(e => e.href)")
    assert hrefs == ["https://exemple.org/source"]
    assert sent[0]["task"] == "libre" and sent[0]["message"] == "Parle du miel"
    page.keyboard.press("Escape")
    page.wait_for_function("!document.querySelector('#cp').classList.contains('open')")
    assert errors == []
    ctx.close()


def test_copilot_action_needs_confirmation(browser, base_url):
    chat = (200, {"text": "Tourne celle-ci.", "statut": "brouillon_ia", "lint": {"ok": True, "problems": []}, "flagged": False, "label": None, "sources": [],
                  "actions": [{"type": "set_status", "rank": 7, "s": "a_tourner"}], "provider": "openai"})
    ctx, page, errors, sent = copilot_page(browser, base_url, chat=chat)
    page.click("#cp-fab")
    page.click("#cp .cp-sugg button[data-task=hooks]")
    page.fill("#cp textarea", "Le safran")
    page.click("#cp .cp-send")
    page.wait_for_selector("#cp .cp-action")
    assert sent[0]["task"] == "hooks"
    assert page.evaluate("(JSON.parse(localStorage.getItem('studio.suivi')||'{}')['7']||{}).s") is None
    page.click("#cp .cp-action .btn.pri")
    assert page.evaluate("JSON.parse(localStorage.getItem('studio.suivi'))['7'].s") == "a_tourner"
    assert errors == []
    ctx.close()


def test_copilot_not_active_and_flagged_messages(browser, base_url):
    ctx, page, errors, _ = copilot_page(browser, base_url, chat=(503, {"error": "assistant_indisponible", "message": "L’assistant n’est pas encore activé : il manque la clé du fournisseur côté serveur."}),
                                        budget={"day": {"spent": 0, "cap": 2}, "month": {"spent": 0, "cap": 25}, "remaining": 2, "actif": False})
    page.keyboard.press("Control+j")
    page.wait_for_selector("#cp .cp-banner:not([hidden])")
    assert "pas encore activé" in page.inner_text("#cp .cp-banner")
    page.fill("#cp textarea", "Salut"); page.keyboard.press("Enter")
    page.wait_for_selector("#cp .cp-msg.err")
    assert "pas encore activé" in page.inner_text("#cp .cp-msg.err")
    ctx.close()
    flagged = (200, {"text": "Ce miel guérit.", "statut": "brouillon_ia", "lint": {"ok": False, "problems": [{"level": "bad", "message": "Promesse de santé : « guérit »"}]},
                     "flagged": True, "label": "à vérifier", "sources": [], "actions": [], "provider": "claude"})
    ctx, page, errors, _ = copilot_page(browser, base_url, chat=flagged)
    page.keyboard.press("Control+j"); page.fill("#cp textarea", "Miel"); page.keyboard.press("Enter")
    page.wait_for_selector("#cp .cp-lint")
    assert "Promesse de santé" in page.inner_text("#cp .cp-lint")
    ctx.close()


def test_copilot_mobile_tab_and_jaouad_suggestions(browser, base_url):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    page = ctx.new_page()
    ok = lambda body: dict(status=200, content_type="application/json", body=_json.dumps(body))
    page.route("**/api/me", lambda r: r.fulfill(**ok({"role": "jaouad"})))
    page.route("**/api/state/suivi", lambda r: r.fulfill(**ok({})))
    page.route("**/api/chat/history", lambda r: r.fulfill(**ok({"messages": []})))
    page.route("**/api/chat/budget", lambda r: r.fulfill(**ok({"day": {"spent": 0, "cap": 2}, "month": {"spent": 0, "cap": 25}, "remaining": 2, "actif": True})))
    page.goto(base_url + "/index.html")
    page.wait_for_selector("#aujourdhui.on")
    assert not page.is_visible("#cp-fab")
    order = page.eval_on_selector_all(".tabbar > *", "els => els.map(e => e.id || e.getAttribute('href') || e.textContent.trim())")
    assert order[2] == "cp-tab", order
    page.click("#cp-tab")
    page.wait_for_selector("#cp.open")
    assert page.locator("#cp .cp-sugg button").count() == 4
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    box = page.eval_on_selector("#cp", "e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; }")
    assert box[0] >= 389 and box[1] >= 843
    ctx.close()


# ---------- Statistiques, commentaires, veille, cartes ----------
def plain_page(browser, base_url, hash_, role="operateur", w=1280, h=800, chat=None):
    ctx, page, errors, sent = copilot_page(browser, base_url, role=role, w=w, h=h, chat=chat)
    page.goto(base_url + "/index.html#" + hash_)
    page.wait_for_selector(f"#{hash_}.on")
    return ctx, page, errors, sent


def test_statistiques_import_and_interpretation(browser, base_url):
    ctx, page, errors, sent = plain_page(browser, base_url, "statistiques")
    page.wait_for_selector("#statistiques textarea")
    page.fill("#statistiques textarea", "Video title,Total views,Total shares,Total favorites\nA #1,100,5,2\nB #2,200,9,3\n")
    page.click("#statistiques .btn.pri")
    page.wait_for_selector("#stats-out [role=status]")
    assert "Pas assez de données" in page.inner_text("#stats-out")
    sample = page.evaluate("AL.SAMPLE_CSV")
    page.fill("#statistiques textarea", sample)
    page.click("#statistiques .btn.pri")
    page.wait_for_selector("#stats-out .stats-table")
    txt = page.inner_text("#stats-out")
    assert "TikTok" in txt and "Par série" in txt and "Par peur" in txt
    page.click("text=Interpréter avec le sous-chef")
    page.wait_for_selector("#cp.open")
    page.wait_for_selector("#cp .cp-msg.bot .cp-acts")
    assert sent[0]["task"] == "analyse_stats" and "Par série" in sent[0]["message"]
    assert errors == []
    ctx.close()


def test_commentaires_sort_and_draft(browser, base_url):
    ctx, page, errors, sent = plain_page(browser, base_url, "commentaires", role="jaouad")
    page.fill("#commentaires textarea", "Comment conserver le safran longtemps ?\nComment bien conserver le safran ?\nMerci chef\nAbonne-toi https://spam.co\nC’est faux, vous mentez")
    page.click("#commentaires .btn.pri")
    page.wait_for_selector("#com-out")
    txt = page.inner_text("#com-out")
    assert "Questions qui reviennent" in txt and "2 fois" in txt and "Spam probable" in txt and "Critiques" in txt
    page.click("#com-out .box:has-text('Questions qui reviennent') .btn.sm")
    assert page.evaluate("JSON.parse(localStorage.getItem('studio.reserve_ajout'))[0].titre").startswith("Comment conserver")
    page.locator("#com-out .box:has-text('Questions (') .btn.sm").first.click()
    page.wait_for_selector("#cp.open")
    for _ in range(50):
        if sent:
            break
        page.wait_for_timeout(100)
    assert sent[0]["task"] == "reponse_commentaire"
    assert errors == []
    ctx.close()


def test_veille_requires_official_source_then_asks(browser, base_url):
    ctx, page, errors, sent = plain_page(browser, base_url, "veille")
    assert "Ramadan" in page.inner_text("#veille")
    page.fill("#veille textarea", "Rappel d’un lot de produit laitier.")
    page.click("#veille .btn.pri")
    assert "lien officiel" in page.inner_text("#veille [role=status]")
    assert sent == []
    page.fill("#veille input[type=url]", "https://www.onssa.gov.ma/alerte")
    page.click("#veille .btn.pri")
    page.wait_for_selector("#cp .cp-msg.bot")
    assert sent[0]["task"] == "veille" and sent[0]["message"].startswith("Source : https://www.onssa.gov.ma/alerte")
    assert errors == []
    ctx.close()


def test_carte_whatsapp_blocked_without_source_and_downloadable_with_source(browser, base_url):
    ctx, page, errors, _ = plain_page(browser, base_url, "banque")
    page.wait_for_selector("#list .card")
    ranks = page.evaluate("BANQUE.then(b => ({ok: b.find(e => CARD.canShare(e)).rank, no: b.find(e => !CARD.canShare(e)).rank}))")
    page.evaluate(f"BANQUE.then(b => CARTE.open(b.find(e => e.rank === {ranks['no']})))")
    page.wait_for_selector(".carte-ov")
    assert "ne peut pas être partagée" in page.inner_text(".carte-ov [role=status]")
    assert page.is_disabled(".carte-ov .btn.pri")
    page.click(".carte-ov .btn.ghost")
    page.evaluate(f"BANQUE.then(b => CARTE.open(b.find(e => e.rank === {ranks['ok']})))")
    page.wait_for_selector(".carte-ov")
    page.wait_for_function("document.querySelector('.carte-ov [role=status]').textContent.startsWith('Prête')")
    with page.expect_download() as dl:
        page.click(".carte-ov .btn:not(.pri):not(.ghost)")
    assert dl.value.suggested_filename.startswith("carte-chef-jaouad-")
    page.fill(".carte-ov textarea", "Ce miel guérit tout")
    page.wait_for_function("document.querySelector('.carte-ov [role=status]').textContent.startsWith('À corriger')")
    assert page.is_disabled(".carte-ov .btn.pri")
    assert errors == []
    ctx.close()


def test_reserve_categories_filter_and_keyword_chips(browser, base_url):
    ctx, page, errors = open_page(browser, base_url, 1280, 900)
    page.click('.subtabs button[data-v="reserve"]')
    assert page.inner_text("#count").endswith("sur 430")
    cats = page.evaluate("[...document.querySelectorAll('#fc option')].map(o=>o.value).filter(Boolean)")
    assert len(cats) == 14
    assert page.locator("#dash .catchip").count() == 14
    page.select_option("#fc", "Épices et aromates")
    n = int(page.inner_text("#count").split()[0])
    assert 28 <= n <= 36
    page.click("#list .card .head")
    chip = page.locator("#list .card.open .kwc").first
    word = chip.inner_text()
    chip.click()
    assert page.input_value("#q") == word
    assert int(page.inner_text("#count").split()[0]) >= 1
    page.fill("#q", "")
    page.select_option("#fc", "")
    page.click('.subtabs button[data-v="bank"]')
    page.select_option("#fc", "Huiles et matières grasses")
    assert 1 <= int(page.inner_text("#count").split()[0]) <= 50
    assert not errors
    ctx.close()


def test_every_script_is_listed_and_searchable(browser, base_url):
    ctx, page, errors = open_page(browser, base_url, 1280, 900)
    page.click('.subtabs button[data-v="base"]')
    page.wait_for_selector("#base-list .card")
    total = len(json.loads((SITE / "base.json").read_text(encoding="utf-8")))
    assert page.inner_text("#base-count").endswith(f"sur {total}")
    assert not page.is_visible("#list") and not page.is_visible("#dash")
    page.select_option("#base-kind", "podcast")
    assert int(page.inner_text("#base-count").split()[0]) == 12
    page.select_option("#base-kind", "")
    page.fill("#base-q", "cumin")
    page.click("#base-list .card .head")
    assert page.locator("#base-list .card.open .scene").count() >= 3
    labels = " ".join(page.locator("#base-list .card.open .scene .lab").all_inner_texts()).lower()
    assert "accroche" in labels and "hook" not in labels and "step" not in labels      # French only for Jaouad
    page.click('.subtabs button[data-v="bank"]')
    assert page.is_visible("#list") and not page.is_visible("#base-view")
    assert not errors
    ctx.close()


# ---------- Aide, menu groupé, Fabrique ----------
def role_page(browser, base_url, hash_, role="operateur", w=1280, h=800, extra=None):
    ctx = browser.new_context(viewport={"width": w, "height": h})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    ok = lambda body, status=200: dict(status=status, content_type="application/json", body=_json.dumps(body))
    page.route("**/api/me", lambda r: r.fulfill(**ok({"role": role})))
    page.route("**/api/state/suivi", lambda r: r.fulfill(**ok({})))
    page.route("**/api/chat/history", lambda r: r.fulfill(**ok({"messages": []})))
    page.route("**/api/chat/budget", lambda r: r.fulfill(**ok({"day": {"spent": 0, "cap": 2}, "month": {"spent": 0, "cap": 25}, "remaining": 2, "actif": True})))
    if extra:
        extra(page, ok)
    page.goto(base_url + "/index.html#" + hash_)
    page.wait_for_selector(f"#{hash_}.on")
    return ctx, page, errors


def test_nav_is_grouped_in_four_groups(browser, base_url):
    ctx, page, _ = open_page(browser, base_url, 1280, 800)
    labels = page.eval_on_selector_all("#nav .nav-label", "els => els.map(e => e.textContent)")
    assert labels == ["Le service", "La cuisine", "La salle", "La maison"]
    assert page.inner_text('#nav a[href="#atelier"]') == "Atelier de prompts"
    ctx.close()


def test_banque_hides_secondary_filters_in_details(browser, base_url):
    ctx, page, _ = open_page(browser, base_url, 1280, 800)
    assert page.is_visible("#q") and page.is_visible("#fc") and page.is_visible("#fst")
    assert not page.is_visible("#fv")
    page.click("details.more-filters > summary")
    assert page.is_visible("#fv") and page.is_visible("#so")
    page.select_option("#fv", "1")
    assert page.locator("#list .card").count() < 50
    ctx.close()


@pytest.mark.parametrize("sid", ["banque", "statistiques", "editeur", "plan", "fabrique", "commentaires"])
def test_every_page_has_help_panel(browser, base_url, sid):
    ctx, page, errors = role_page(browser, base_url, sid)
    page.wait_for_selector("#page-help:not([hidden]) button")
    page.click("#page-help button")
    page.wait_for_selector("#hp.open")
    assert page.locator("#hp .hp-block li").count() >= 3
    assert page.locator("#hp .hp-block li").first.is_visible()
    assert page.inner_text("#hp-title").strip()
    page.keyboard.press("Escape")
    page.wait_for_function("!document.querySelector('#hp').classList.contains('open')")
    assert errors == []
    ctx.close()


def test_help_first_visit_tip_disappears_after_reading(browser, base_url):
    ctx, page, _ = role_page(browser, base_url, "plan")
    page.wait_for_selector("#page-help.new")
    page.click("#page-help button.pri")
    page.wait_for_selector("#hp.open")
    page.keyboard.press("Escape")
    page.wait_for_selector("#page-help:not(.new)")
    ctx.close()


def test_aide_section_is_role_aware_and_searchable(browser, base_url):
    ctx, page, errors = role_page(browser, base_url, "aide", role="jaouad", w=390, h=844)
    page.wait_for_selector(".aide .aide-page")
    ids = page.eval_on_selector_all(".aide .aide-page", "els => els.map(e => e.id)")
    assert "aide-editeur" not in ids and "aide-aujourdhui" in ids and "aide-fabrique" in ids
    assert page.locator(".aide-gl-row").count() >= 12 and page.locator(".aide-faq").count() >= 10
    page.fill(".aide-tools input", "enregistrer")
    assert page.locator(".aide-page:not([hidden])").count() >= 1
    page.fill(".aide-tools input", "zzzqqq")
    page.wait_for_selector(".aide .empty:not([hidden])")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert errors == []
    ctx.close()


def test_jaouad_sees_premiers_pas_once(browser, base_url):
    ctx, page, _ = role_page(browser, base_url, "aujourdhui", role="jaouad", w=390, h=844)
    page.wait_for_selector(".premiers-pas")
    page.click(".premiers-pas button")
    assert page.locator(".premiers-pas").count() == 0
    page.reload()
    page.wait_for_selector("text=Je commence")
    assert page.locator(".premiers-pas").count() == 0
    ctx.close()


def test_mobile_tabbar_has_fabrique_after_copilot(browser, base_url):
    ctx, page, _ = role_page(browser, base_url, "aujourdhui", role="jaouad", w=390, h=844)
    order = page.eval_on_selector_all(".tabbar > *", "els => els.map(e => e.id || e.getAttribute('href') || e.textContent.trim())")
    assert order == ["#aujourdhui", "#banque", "cp-tab", "#fabrique", "Menu"], order
    ctx.close()


ETAPES = [("lecture", "Lecture"), ("redaction", "Rédaction"), ("controle", "Contrôle"), ("revision", "Révision"), ("assemblage", "Assemblage")]


def fake_run(n):
    done = n >= len(ETAPES)
    run = {"id": "run1", "recipe": "dossier_tournage", "role": "operateur", "titre": "Dossier test", "statut": "termine" if done else "en_cours",
           "created": 1, "updated": 2, "sujet": {"type": "banque", "rank": 1, "titre": "Miel"},
           "etapes": [{"id": i, "label": l, "etat": "fait" if k < n else "attente"} for k, (i, l) in enumerate(ETAPES)]}
    if done:
        run["artefact"] = {"titre": "Dossier de tournage : miel", "statut": "brouillon_ia", "label": "à vérifier", "flagged": False, "provider": "openai",
                           "usage": {"input": 1, "output": 1, "usd": 0.0004}, "revisions": 0, "lint": {"ok": True, "problems": []},
                           "sections": [{"id": "accroches", "titre": "Accroches", "type": "liste", "contenu": ["Un miel chauffé change de nature"]},
                                        {"id": "plans", "titre": "Plans", "type": "tableau", "contenu": {"colonnes": ["Plan", "Image"], "lignes": [["1", "Pot kraft"]]}},
                                        {"id": "check", "titre": "Checklist", "type": "checklist", "contenu": ["Filmer l’étiquette"]}],
                           "sources": [{"title": "ONSSA", "url": "https://www.onssa.gov.ma"}, {"title": "mauvais", "url": "javascript:alert(1)"}]}
    return run


def fabrique_mocks(posted):
    counter = {"n": 0}

    def extra(page, ok):
        page.route("**/api/agent/recipes", lambda r: r.fulfill(**ok({"actif": True, "recipes": [
            {"id": "dossier_tournage", "titre": "Dossier de tournage", "description": "Tout pour tourner.", "roles": ["operateur", "jaouad"], "etapes": [e[1] for e in ETAPES],
             "champs": [{"id": "idee", "label": "Idée", "type": "idee", "requis": False}, {"id": "input", "label": "Sujet", "type": "texte", "requis": False}]}]})))

        def runs(r):
            if r.request.method == "POST":
                posted.append(_json.loads(r.request.post_data))
                r.fulfill(**ok({"run": fake_run(0)}, 201))
            else:
                r.fulfill(**ok({"runs": []}))
        page.route("**/api/agent/runs", runs)

        def step(r):
            counter["n"] += 1
            r.fulfill(**ok({"run": fake_run(counter["n"]), "step": {"id": "x", "label": "x", "etat": "fait"}, "done": counter["n"] >= len(ETAPES)}))
        page.route("**/api/agent/runs/*/step", step)
    return extra


def test_fabrique_runs_steps_and_shows_safe_artifact(browser, base_url):
    posted = []
    ctx, page, errors = role_page(browser, base_url, "fabrique", extra=fabrique_mocks(posted))
    page.wait_for_selector(".fab-recipe")
    page.click(".fab-recipe button")
    page.wait_for_selector(".fab-form")
    page.select_option(".fab-pick select", index=0)
    page.fill(".fab-form textarea", "notes de test")
    page.click(".fab-form button[type=submit]")
    page.wait_for_selector("#fab-art", timeout=15000)
    assert posted and posted[0]["recipe"] == "dossier_tournage" and posted[0]["rank"] == 1 and posted[0]["input"] == "notes de test"
    assert page.locator(".cp-tag.draft").count() == 1 and page.locator(".cp-tag.verif").count() == 1
    assert page.locator(".fab-sec").count() == 4
    assert page.locator(".fab-srcs a").count() == 1 and page.get_attribute(".fab-srcs a", "href").startswith("https://")
    assert page.locator(".fab-tw table td").count() == 2
    page.click(".fab-check input")
    assert page.evaluate("Object.keys(localStorage).some(k => k.startsWith('studio.fabrique.check.run1'))")
    assert errors == []
    ctx.close()


def test_fabrique_banque_button_prefills_subject(browser, base_url):
    posted = []
    ctx, page, errors = role_page(browser, base_url, "banque", extra=fabrique_mocks(posted))
    page.wait_for_selector("#list .card")
    page.click("#list .card .head")
    page.click("#list .card.open button:has-text('Créer le dossier de tournage')")
    page.wait_for_selector("#fabrique.on .fab-form")
    assert page.input_value(".fab-pick select").startswith("rank:")
    assert errors == []
    ctx.close()


def test_fabrique_without_api_explains_itself(browser, base_url):
    ctx, page, errors = open_page(browser, base_url, 390, 844)
    page.goto(base_url + "/index.html#fabrique")
    page.wait_for_selector(".fab-banner")
    assert "adresse privée" in page.inner_text(".fab-banner")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert errors == []
    ctx.close()


def test_fabrique_inactive_assistant_disables_buttons(browser, base_url):
    def extra(page, ok):
        page.route("**/api/agent/recipes", lambda r: r.fulfill(**ok({"actif": False, "recipes": [{"id": "dossier_tournage", "titre": "Dossier", "description": "d", "roles": ["operateur"], "etapes": [], "champs": []}]})))
        page.route("**/api/agent/runs", lambda r: r.fulfill(**ok({"runs": []})))
    ctx, page, _ = role_page(browser, base_url, "fabrique", extra=extra)
    page.wait_for_selector(".fab-recipe")
    assert page.is_disabled(".fab-recipe button")
    assert "pas encore activé" in page.inner_text(".fab-banner")
    ctx.close()
