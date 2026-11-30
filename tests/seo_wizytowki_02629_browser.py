"""Druk24 0.26.29: podstrona /drukulator/wizytowki/, adresy w pasku, ścieżki względne, zamówienie.

Serwer statyczny w procesie testu; pliki *.php są udawane (nic nie jest wysyłane).
"""
import json
import os
import re
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
home_html = (root / 'index.html').read_text()
sub_html = (root / 'wizytowki/index.html').read_text()
app_js = (root / 'js/app.js').read_text()
checks = 0


def ok(condition, label):
    global checks
    assert condition, label
    checks += 1


# ---- pliki: podstrona musi ładować dokładnie to samo co strona główna ----
assets = lambda h: re.findall(r'<(?:script[^>]*\bsrc|link rel="stylesheet" href)="([^"]+)"', re.sub(r'<!--.*?-->', '', h, flags=re.S))
ok(assets(home_html) == assets(sub_html), 'wizytowki/index.html ma inną listę plików niż index.html')
for html in (home_html, sub_html):
    title = re.search(r'<title>(.*?)</title>', html).group(1)
    ok(f'"{title}"' in app_js, f'tytuł z HTML nie zgadza się z app.js: {title}')
ok('rel="canonical" href="https://druk24.szczecin.pl/drukulator/"' in home_html, 'canonical strony głównej')
ok('rel="canonical" href="https://druk24.szczecin.pl/drukulator/wizytowki/"' in sub_html, 'canonical podstrony')
ok('href="/drukulator/wizytowki/"' in home_html, 'brak linku do podstrony')


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


site = tempfile.mkdtemp()
os.symlink(root, Path(site) / 'drukulator')
server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=site))
threading.Thread(target=server.serve_forever, daemon=True).start()
base = f'http://127.0.0.1:{server.server_port}'
APP = base + '/drukulator/'
SUB = APP + 'wizytowki/'

with sync_playwright() as p:
    options = dict(headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
    if Path('/usr/bin/chromium').exists():
        options['executable_path'] = '/usr/bin/chromium'
    browser = p.chromium.launch(**options)
    for width in (1440, 375):
        context = browser.new_context(viewport={'width': width, 'height': 900}, locale='pl-PL')
        page = context.new_page()
        errors, bad, php = [], [], []
        page.on('pageerror', lambda e: errors.append(str(e)))

        def handle(route):
            url = urlparse(route.request.url)
            if url.hostname != '127.0.0.1':
                return route.abort()
            if url.path.endswith('.php'):
                php.append(url.path)
                return route.fulfill(content_type='application/json', body=json.dumps(
                    {'success': True, 'orderId': 'TEST-1', 'confirmationSent': True, 'cart': []}))
            return route.continue_()

        page.route('**/*', handle)
        page.on('response', lambda r: bad.append(r.url) if r.status >= 400 and '/drukulator/' in r.url else None)
        intro = page.locator('.route-intro')
        nav = lambda name: page.evaluate('n => document.querySelector(`#navigation [data-page="${n}"]`).click()', name)

        # 1. wejście prosto na podstronę
        page.goto(SUB)
        page.wait_for_selector('#bcFormat')
        page.wait_for_selector('.d24cg-entry')
        page.wait_for_timeout(300)
        ok(page.url == SUB, f'adres po wejściu: {page.url}')
        ok(page.title().startswith('Wizytówki Szczecin'), page.title())
        ok(intro.is_visible(), 'brak tekstu opisowego')
        ok(page.evaluate('getComputedStyle(document.querySelector(".sidebar")).borderRightStyle') == 'solid', 'style się nie wczytały')
        ok(page.evaluate('document.documentElement.scrollWidth - innerWidth') <= 1, 'poziome przewijanie')

        # generator wizytówek otwiera się na podstronie (jego pliki też muszą się znaleźć)
        page.get_by_role('button', name='Zaprojektuj wizytówkę').click()
        page.wait_for_timeout(800)
        page.reload()
        page.wait_for_selector('#bcFormat')

        # skip link nie przeładowuje strony
        page.evaluate('window.__same = true; document.querySelector(".skip-link").click()')
        page.wait_for_timeout(200)
        ok(page.evaluate('window.__same === true') and urlparse(page.url).path == '/drukulator/wizytowki/', 'skip link')

        # 2. wycena -> koszyk -> zamówienie; send-order.php musi trafić do /drukulator/
        page.wait_for_function('document.querySelector("#calculate").innerText.includes("koszyk")')
        page.locator('#calculate').click()
        page.wait_for_selector('#orderName', state='attached')
        page.locator('#orderName').fill('Test Testowy')
        page.locator('#orderEmail').fill('test@example.com')
        page.locator('#orderPhone').fill('500600700')
        page.locator('#orderPrivacy').check()
        page.locator('#sendOrder').click()
        page.wait_for_selector('.order-success-card', timeout=15000)
        ok('/drukulator/send-order.php' in php, f'send-order: {php}')
        ok(not any('/wizytowki/' in path for path in php), f'php w złym folderze: {php}')

        # 3. inny produkt, Wstecz, Dalej
        nav('Ulotki 24h')
        page.wait_for_selector('#flyFormat')
        ok(page.url == APP, f'po wyjściu z wizytówek: {page.url}')
        ok(intro.is_hidden(), 'tekst o wizytówkach został na ulotkach')
        ok(page.title().startswith('Kalkulator druku online'), page.title())
        ok(page.evaluate('fetch("data/prices.json").then(r => r.ok)'), 'cennik po zmianie adresu')
        page.go_back()
        page.wait_for_selector('#bcFormat')
        ok(page.url.split('#')[0] == SUB and intro.is_visible(), f'wstecz po skip linku: {page.url}')
        page.go_forward()
        page.wait_for_selector('#flyFormat')
        ok(page.url == APP, f'dalej: {page.url}')

        # 4. przełącznik języka chowa polski tekst
        page.goto(SUB)
        page.wait_for_selector('#bcFormat')
        page.locator('#languageToggle').click()
        ok(intro.is_hidden(), 'EN: polski tekst nadal widoczny')
        page.locator('#languageToggle').click()
        ok(intro.is_visible(), 'PL: tekst nie wrócił')

        # 5. ze strony głównej: zmiana adresu, odświeżenie, ścieżki dalej działają
        for start in (APP, APP + 'index.html'):
            page.goto(start)
            page.wait_for_selector('#homeProductSearch')
            ok(intro.count() == 0, 'tekst podstrony na stronie głównej')
            nav('Wizytówki 24h')
            page.wait_for_selector('#bcFormat')
            ok(page.url == SUB, f'adres po kliknięciu: {page.url}')
            ok(page.evaluate('fetch("data/prices.json").then(r => r.url)') == APP + 'data/prices.json', 'ścieżka cennika')
            nav('Plakaty 24h')
            ok(page.url == start, f'adres po plakatach: {page.url}')
        page.reload()
        page.wait_for_selector('#homeProductSearch')

        # 6. link w stopce prowadzi na podstronę
        page.locator('.druk24-site-footer a[href="/drukulator/wizytowki/"]').click()
        page.wait_for_selector('#bcFormat')
        ok(page.url == SUB, 'link w stopce')

        # 7. link do zapisanego zamówienia zachowuje ?q=
        page.goto(APP + '?q=ABCDEF1234')
        page.wait_for_selector('#homeProductSearch')
        ok(page.url == APP + '?q=ABCDEF1234', f'?q= zgubione: {page.url}')

        ok(not errors, errors)
        ok(not bad, bad)
        context.close()
    browser.close()
server.shutdown()
print(f'OK: {checks} sprawdzeń')
