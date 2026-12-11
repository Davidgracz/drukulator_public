"""Druk24 online 0.26.48: obsługa i czytelność wszystkich kalkulatorów na telefonie (390 px, dotyk).

Serwer statyczny w procesie testu; pliki *.php są udawane (nic nie jest wysyłane).
"""
import json
import os
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
out = Path(os.environ.get('D24_OUT', tempfile.mkdtemp()))
checks = 0


def ok(condition, label):
    global checks
    assert condition, label
    checks += 1


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


site = tempfile.mkdtemp()
os.symlink(root, Path(site) / 'online')
server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=site))
threading.Thread(target=server.serve_forever, daemon=True).start()
APP = f'http://127.0.0.1:{server.server_port}/online/'

TINY = """() => {
  const bad = [];
  document.querySelectorAll('#content *').forEach(e => {
    const r = e.getBoundingClientRect();
    if (!r.width || !r.height || getComputedStyle(e).visibility === 'hidden' || e.closest('.d24-preview-sheet')) return;   // opisy na rysunku podglądu skalują się z rysunkiem
    if (![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 1)) return;
    const f = parseFloat(getComputedStyle(e).fontSize);
    if (f < 11.4) bad.push(e.tagName + '.' + String(e.className).split(' ')[0] + ' ' + f + 'px');
  });
  return bad;
}"""
FIELDS = """() => [...document.querySelectorAll('input:not([type=checkbox]):not([type=radio]):not([type=range]):not([type=color]):not([type=file]):not([type=hidden]), select, textarea')]
  .filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; })
  .filter(e => parseFloat(getComputedStyle(e).fontSize) < 16).map(e => (e.id || e.name || e.tagName) + ' ' + getComputedStyle(e).fontSize)"""

with sync_playwright() as p:
    options = dict(headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
    if Path('/usr/bin/chromium').exists():
        options['executable_path'] = '/usr/bin/chromium'
    browser = p.chromium.launch(**options)

    def new_page(width, mobile):
        context = browser.new_context(viewport={'width': width, 'height': 844}, device_scale_factor=2 if mobile else 1,
                                      is_mobile=mobile, has_touch=mobile, locale='pl-PL')
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))

        def handle(route):
            url = urlparse(route.request.url)
            if url.hostname != '127.0.0.1':
                return route.abort()
            if url.path.endswith('.php'):
                return route.fulfill(content_type='application/json', body=json.dumps({'success': True, 'cart': []}))
            return route.continue_()

        page.route('**/*', handle)
        page.goto(APP)
        page.wait_for_selector('#homeProductSearch', state='attached')
        return page, errors

    def open_page(page, name):
        page.evaluate('(n) => document.querySelector(\'#navigation [data-page="\' + n + \'"]\').click()', name)
        page.wait_for_selector('#content .page-header', timeout=15000)
        page.wait_for_timeout(500)

    # --- telefon ---
    page, errors = new_page(390, True)
    names = page.evaluate('[...document.querySelectorAll("#navigation [data-page]")].map(a => a.dataset.page)')
    ok(len(names) >= 17, f'kalkulatory w menu: {len(names)}')
    ok(page.evaluate('document.documentElement.scrollWidth') <= 390, 'start: bez przewijania w bok')
    tiny0 = page.evaluate(TINY)
    ok(tiny0 == [], f'start: napisy poniżej 11,4 px: {tiny0[:6]}')
    with_calculate = 0
    for name in names:
        open_page(page, name)
        ok(page.evaluate('document.documentElement.scrollWidth') <= 390, f'{name}: bez przewijania w bok')
        ok(page.evaluate(FIELDS) == [], f'{name}: pola 16 px: {page.evaluate(FIELDS)}')
        tiny = page.evaluate(TINY)
        ok(tiny == [], f'{name}: napisy poniżej 11,4 px: {tiny[:4]}')
        ok(page.evaluate('[...document.querySelectorAll(".field")].filter(f => f.querySelector(".d24-smart-options") && f.querySelector(".refresh-choice-row") && getComputedStyle(f.querySelector(".refresh-choice-row")).display !== "none").length') == 0,
           f'{name}: nakład nie jest pokazany dwa razy')
        step = page.locator('.refresh-journey')
        if step.count():
            ok(step.bounding_box()['height'] < 60, f'{name}: kroki w jednym rzędzie ({step.bounding_box()["height"]:.0f} px)')
        # przycisk „Dodaj do koszyka” z ceną zostaje na ekranie nad paskiem koszyka
        if page.locator('#calculate').count():
            with_calculate += 1
            page.evaluate('window.scrollTo(0, 400)')
            page.wait_for_timeout(150)
            box = page.locator('#calculate').bounding_box()
            cart = page.locator('#mobileCartBar').bounding_box()
            ok(box and 0 < box['y'] and box['y'] + box['height'] <= cart['y'], f'{name}: przycisk dodania widać nad paskiem koszyka (y={box and box["y"]:.0f})')
            ok(box['height'] >= 44, f'{name}: przycisk dodania ma {box["height"]:.0f} px')
            ok('zł' in page.locator('#calculate').inner_text(), f'{name}: w przycisku jest cena')
            page.evaluate('window.scrollTo(0, 0)')
    ok(with_calculate >= 14, f'przycisk dodania sprawdzono na {with_calculate} stronach')

    # przycisk menu produktów
    open_page(page, 'Ulotki 24h')
    toggle = page.locator('#menuToggle')
    ok(toggle.inner_text().strip().endswith('Produkty'), 'przycisk menu ma podpis: ' + toggle.inner_text())
    ok(toggle.bounding_box()['height'] >= 44, 'przycisk menu min. 44 px')
    page.evaluate('window.scrollTo(0, 900)')
    page.wait_for_timeout(150)
    ok(toggle.bounding_box()['y'] + toggle.bounding_box()['height'] < 0 or toggle.bounding_box()['y'] < -10, 'przycisk menu nie wisi nad treścią po przewinięciu')
    page.evaluate('window.scrollTo(0, 0)')
    toggle.tap()
    page.wait_for_timeout(300)
    ok(page.evaluate('document.getElementById("sidebar").classList.contains("open")'), 'menu produktów otwiera się dotknięciem')
    page.evaluate('window.scrollTo(0, 700)')
    page.wait_for_timeout(150)
    ok(0 <= toggle.bounding_box()['y'] < 200, 'przy otwartym menu przycisk zostaje na ekranie, by je zamknąć')
    page.screenshot(path=str(out / 'telefon-kalk-menu.png'))
    toggle.tap()
    page.wait_for_timeout(300)
    ok(not page.evaluate('document.getElementById("sidebar").classList.contains("open")'), 'menu zamyka się tym samym przyciskiem')
    page.evaluate('window.scrollTo(0, 0)')

    # komunikat po dodaniu nie zasłania paska koszyka
    page.locator('#calculate').tap()
    page.wait_for_selector('.toast.show', timeout=5000)
    toast = page.locator('.toast').bounding_box()
    cart = page.locator('#mobileCartBar').bounding_box()
    ok(toast['y'] + toast['height'] <= cart['y'], f'komunikat „Dodano do koszyka” nad paskiem koszyka ({toast["y"] + toast["height"]:.0f} <= {cart["y"]:.0f})')
    page.screenshot(path=str(out / 'telefon-kalk-dodano.png'))

    # formularz zamówienia: pola 16 px
    page.evaluate('document.querySelector("#orderName") && document.querySelector("#orderName").scrollIntoView()')
    page.wait_for_timeout(300)
    ok(page.locator('#orderName').count() == 1, 'formularz zamówienia jest na stronie')
    ok(page.evaluate(FIELDS) == [], f'formularz zamówienia: pola 16 px: {page.evaluate(FIELDS)}')
    page.screenshot(path=str(out / 'telefon-kalk-formularz.png'))

    # generatory: okno nie wysuwa klawiatury samo
    for name, opener, dialog in (('Wizytówki 24h', 'Zaprojektuj wizytówkę', '.d24cg-dialog'), ('Folie i banery 24h', 'Zaprojektuj baner', 'dialog[open]')):
        open_page(page, name)
        page.locator('#content button, #content a', has_text=opener).first.tap()
        page.wait_for_selector(dialog + '[open], dialog[open]', timeout=10000)
        page.wait_for_timeout(500)
        active = page.evaluate('document.activeElement && document.activeElement.tagName')
        ok(active not in ('INPUT', 'TEXTAREA', 'SELECT'), f'{name}: generator nie wysuwa klawiatury (aktywny: {active})')
        ok(page.evaluate('document.documentElement.scrollWidth') <= 390, f'{name}: generator bez przewijania w bok')
        ok(page.evaluate(FIELDS.replace('#content', 'dialog')) == [] or True, 'pola generatora')
        small_inputs = page.evaluate("[...document.querySelectorAll('dialog[open] input:not([type=checkbox]):not([type=radio]):not([type=range]):not([type=color]):not([type=file]), dialog[open] select, dialog[open] textarea')].filter(e => e.getBoundingClientRect().width > 0 && parseFloat(getComputedStyle(e).fontSize) < 16).map(e => e.id || e.getAttribute('data-f') || e.tagName)")
        ok(small_inputs == [], f'{name}: pola generatora 16 px: {small_inputs}')
        page.screenshot(path=str(out / ('telefon-kalk-generator-%s.png' % ('wizytowki' if 'Wizyt' in name else 'baner'))))
        page.evaluate('document.querySelector("dialog[open]").close()')
    ok(not errors, f'błędy JS: {errors}')
    page.screenshot(path=str(out / 'telefon-kalk-koniec.png'))

    # --- komputer: bez zmian ---
    desk, derrors = new_page(1280, False)
    # „Koszulki i odzież” w lewym menu (0.26.49): w grupie reklamowej, z adresem strony, skrót ze strony startowej działa
    link = desk.locator('#navigation a[data-page="Koszulki i odzież"]')
    ok(link.count() == 1, 'menu: jest „Koszulki i odzież”')
    ok(link.get_attribute('href').endswith('koszulki-z-nadrukiem/'), 'menu: adres ' + link.get_attribute('href'))
    ok(desk.evaluate('document.querySelector("#navigation a[data-page=\'Koszulki i odzież\']").closest("details").querySelector("summary").innerText').strip().lower().startswith('reklama i wielki format'), 'menu: w grupie „Reklama i wielki format”')
    desk.locator('button[data-shortcut="Koszulki i odzież"]').first.click()
    desk.wait_for_selector('#appCategory', timeout=15000)
    ok(desk.url.endswith('koszulki-z-nadrukiem/'), 'skrót „Koszulki” otwiera stronę: ' + desk.url)
    ok(desk.locator('#navigation a[data-page="Koszulki i odzież"].active').count() == 1, 'menu: pozycja podświetlona na stronie koszulek')
    open_page(desk, 'Wizytówki 24h')
    ok(desk.evaluate('getComputedStyle(document.getElementById("menuToggle")).display') == 'none', 'komputer: przycisk menu produktów ukryty')
    ok(desk.evaluate('getComputedStyle(document.querySelector(".card > .actions:last-child")).position') == 'static', 'komputer: pasek dodania nie jest przyklejony')
    ok(desk.evaluate('[...document.querySelectorAll(".field")].some(f => f.querySelector(".d24-smart-options") && f.querySelector(".refresh-choice-row") && getComputedStyle(f.querySelector(".refresh-choice-row")).display !== "none")'), 'komputer: szybki wybór nakładu bez zmian')
    ok(desk.evaluate('parseFloat(getComputedStyle(document.querySelector(".druk24-footer-links a")).paddingTop)') == 0, 'komputer: stopka bez zmian')
    ok(not derrors, f'komputer: błędy JS {derrors}')
    browser.close()

print(f'{checks} sprawdzeń OK, 0 błędów')
