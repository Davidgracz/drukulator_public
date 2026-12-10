"""Druk24 0.26.30: własny adres każdego produktu – pliki, adresy w pasku, linki, zamówienie.

Serwer statyczny w procesie testu; pliki *.php są udawane (nic nie jest wysyłane).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from functools import partial
from html import unescape
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
read = lambda name: (root / name).read_text(encoding='utf-8')
home_html = read('index.html')
app_js = read('js/app.js')
SITE = 'https://druk24.szczecin.pl/online/'
checks = 0


def ok(condition, label):
    global checks
    assert condition, label
    checks += 1


routes = {name: (path, title) for name, path, title in
          re.findall(r'"([^"]+)": \{ path: "([^"]+)", title: "([^"]+)" \}', read('js/seo-routes.js'))}

# element, który pojawia się dopiero na kalkulatorze danego produktu
READY = {
    'Wizytówki 24h': '#bcFormat', 'Ulotki 24h': '#flyFormat', 'Plakaty 24h': '#posterFormat',
    'Druk cyfrowy i ksero 24h': '#digService', 'Folie i banery 24h': '#bannerMaterial',
    'Naklejki, etykiety i magnesy': '#stickProduct', 'Roll-upy i X-banery': '#rollProduct', 'PCV i pianki': '#pvcProduct',
    'Koszulki i odzież': '#appCategory', 'Notesy i bloczki': '#noteType',
    'Koperty, teczki i papier firmowy': '#companyMaterialsType', 'Kalendarze': '#calendarType',
    'Restauracje, hotele': '#hospitalityType', 'Nieruchomości': '[data-realestate-action]', 'Oprawa prac': '#bindType',
    'Laminowanie': '#lamFormat', 'Obrazy na płótnie': '#canvasMode', 'Śluby, wesela i imprezy': '#weddingProduct',
    'Oferta': '.d24-offer', 'O nas': '.d24-info--text', 'Kontakt': '.d24-contact',
}
INFO = ('Oferta', 'O nas', 'Kontakt')  # strony sklepu bez tekstu SEO pod kalkulatorem

# ---- pliki ----
block = app_js[app_js.index('const pages = ['):app_js.index('const ADMIN_PAGE_NAMES')]
public = [n for n in re.findall(r'\["([^"]+)", render', block)
          if n not in ('Start', 'Edycja cen', 'Edycja wyszukiwarki', 'Statystyki')]
ok(sorted(public) == sorted(routes), f'brak adresu dla: {set(public) ^ set(routes)}')
ok(sorted(READY) == sorted(routes), 'test nie zna któregoś produktu')

strip = lambda h: re.sub(r'<!--.*?-->', '', h, flags=re.S)
assets = lambda h: re.findall(r'<(?:script[^>]*\bsrc|link rel="stylesheet" href)="([^"]+)"', strip(h))
meta = lambda h, rx: unescape(re.search(rx, h).group(1))
titles, descriptions, headings = [], [], []
ok(f'"{meta(home_html, r"<title>(.*?)</title>")}"' in app_js, 'tytuł strony głównej inny niż HOME_TITLE')
ok(f'rel="canonical" href="{SITE}"' in home_html, 'canonical strony głównej')
for src in [a for a in assets(home_html) if not a.startswith('http')]:
    ok((root / src.split('?')[0]).is_file(), f'brak pliku {src}')
for name, (path, title) in routes.items():
    html = read(path + 'index.html')
    ok(assets(html) == assets(home_html), f'{path}: inna lista plików niż index.html')
    ok(f'data-start-page="{name}"' in html, f'{path}: data-start-page')
    ok(f'rel="canonical" href="{SITE}{path}"' in html, f'{path}: canonical')
    ok(meta(html, r'<title>(.*?)</title>') == title, f'{path}: tytuł inny niż w seo-routes.js')
    ok(f'href="{path}"' in home_html, f'strona główna nie linkuje do {path}')
    titles.append(title)
    descriptions.append(meta(html, r'<meta name="description" content="([^"]*)"'))
    if name in INFO:
        ok('route-intro' not in html and '<body class="is-home-page is-info-page">' in html, f'{path}: układ strony informacyjnej')
        continue
    ok(html.count('<h1 id="routeIntroTitle"') == 1, f'{path}: nagłówek tekstu')
    headings.append(meta(html, r'<h1 id="routeIntroTitle">(.*?)</h1>'))
    intro_html = html[html.index('<section class="route-intro"'):html.index('<footer class="druk24-site-footer">')]
    # zasady dostawy (20 zł, od 300 zł) to nie cennik: akapit data-policy jest pominięty
    ok(not re.search(r'\d\s*zł', re.sub(r'<p data-policy=.*?</p>', '', intro_html, flags=re.S)), f'{path}: cena wpisana w tekst')
    ok('data-policy="dostawa"' in intro_html and 'Odbiór osobisty i dowóz na terenie Szczecina' in intro_html, f'{path}: blok odbioru i dowozu')
for values, what in ((titles, 'tytuły'), (descriptions, 'opisy'), (headings, 'nagłówki')):
    ok(len(set(values)) == len(values), f'powtórzone {what}')
ok(all(70 <= len(d) <= 170 for d in descriptions), [len(d) for d in descriptions])
for href, name in re.findall(r'<a href="([^"]+)" data-route-link="([^"]+)"', ''.join(read(p + 'index.html') for p, _ in routes.values())):
    ok(href == (routes[name][0] if name != 'Start' else './'), f'zły link: {href} -> {name}')
sitemap = re.findall(r'<loc>(.*?)</loc>', read('sitemap.xml'))
# od 0.26.31 po produktach są jeszcze podstrony generatorów (szczegóły: seo_links_02631_browser.py)
tools = re.findall(r'"[a-z]+": \{ page: "[^"]+", path: "([^"]+)"', read('js/seo-routes.js'))
ok(len(tools) == 2, f'generatory: {tools}')
ok(sitemap == [SITE] + [SITE + path for path, _ in routes.values()] + [SITE + path for path in tools], 'sitemap.xml')

# podstrony muszą być świeżo wygenerowane
with tempfile.TemporaryDirectory() as tmp:
    copy = Path(tmp) / 'app'
    (copy / 'js').mkdir(parents=True)
    (copy / 'tools').mkdir()
    shutil.copy(root / 'index.html', copy)
    shutil.copy(root / 'tools/build_seo_pages.py', copy / 'tools')
    subprocess.run([sys.executable, '-I', str(copy / 'tools/build_seo_pages.py')], check=True, capture_output=True)
    for name in ['index.html', 'sitemap.xml', 'js/seo-routes.js'] + [p + 'index.html' for p, _ in routes.values()] + [p + 'index.html' for p in tools]:
        ok((copy / name).read_bytes() == (root / name).read_bytes(), f'{name}: uruchom tools/build_seo_pages.py')


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


site = tempfile.mkdtemp()
os.symlink(root, Path(site) / 'online')
server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=site))
threading.Thread(target=server.serve_forever, daemon=True).start()
base = f'http://127.0.0.1:{server.server_port}'
APP = base + '/online/'
url_of = lambda name: APP + routes[name][0]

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
        # assets/malfini/*.webp to opcjonalne zapasowe zdjęcia (patrz README w tym folderze) – test blokuje te online
        page.on('response', lambda r: bad.append(r.url) if r.status >= 400 and '/online/' in r.url
                and '/assets/malfini/' not in r.url else None)
        intro = page.locator('.route-intro')
        nav = lambda name: page.evaluate('n => document.querySelector(`#navigation [data-page="${n}"]`).click()', name)
        h1 = lambda: page.locator('.route-intro h1').inner_text()

        # 1. wejście prosto na każdą podstronę
        for index, (name, (path, title)) in enumerate(routes.items()):
            page.goto(url_of(name))
            page.wait_for_selector('#content ' + READY[name], state='attached')
            page.wait_for_timeout(250)
            ok(page.url == url_of(name), f'{path}: adres po wejściu {page.url}')
            ok(page.title() == title, f'{path}: tytuł {page.title()}')
            ok(page.evaluate('document.documentElement.scrollWidth - innerWidth') <= 1, f'{path}: poziome przewijanie ({width})')
            if name in INFO:
                ok(intro.count() == 0 and page.locator('#content h1').is_visible(), f'{path}: nagłówek strony')
                continue
            ok(intro.is_visible() and h1() == headings[index], f'{path}: brak tekstu')
            ok(page.evaluate('getComputedStyle(document.querySelector(".route-intro")).lineHeight') != 'normal', f'{path}: brak stylów tekstu')

        # 2. z menu: każdy produkt dostaje swój adres; potem Wstecz i Dalej
        page.goto(APP)
        page.wait_for_selector('#homeProductSearch', state='attached')
        ok(intro.count() == 0, 'tekst podstrony na stronie głównej')
        menu = page.evaluate('[...document.querySelectorAll("#navigation [data-page]")].map(e => e.dataset.page).filter(n => n !== "Start")')
        walked = [n for n in menu if n in routes]
        ok(len(walked) >= 17, f'menu: {walked}')
        for name in walked:
            nav(name)
            page.wait_for_selector('#content ' + READY[name], state='attached')
            ok(page.url == url_of(name), f'menu {name}: {page.url}')
            ok(page.title() == routes[name][1], f'menu {name}: {page.title()}')
        ok(page.evaluate('fetch("data/prices.json").then(r => r.url)') == APP + 'data/prices.json', 'ścieżka cennika')
        for name in reversed(walked[-4:-1]):
            page.go_back()
            page.wait_for_selector('#content ' + READY[name], state='attached')
            ok(page.url == url_of(name), f'wstecz {name}: {page.url}')
        page.go_forward()
        page.wait_for_selector('#content ' + READY[walked[-3]], state='attached')
        ok(page.url == url_of(walked[-3]), f'dalej: {page.url}')

        # 3. lista w stopce i „Zobacz też” przełączają produkt bez przeładowania
        page.goto(APP)
        page.wait_for_selector('#homeProductSearch', state='attached')
        page.evaluate('window.__same = true')
        for name in ('Laminowanie', 'Koszulki i odzież', 'Wizytówki 24h'):
            page.locator(f'.druk24-footer-calculators a[data-route-link="{name}"]').click()
            page.wait_for_selector('#content ' + READY[name], state='attached')
            ok(page.url == url_of(name), f'stopka {name}: {page.url}')
            ok(page.evaluate('window.__same === true'), f'stopka {name}: przeładowanie')
        page.goto(url_of('Ulotki 24h'))
        page.wait_for_selector('#flyFormat')
        page.evaluate('window.__same = true')
        page.locator('.route-intro a[data-route-link="Plakaty 24h"]').click()
        page.wait_for_selector('#posterFormat', state='attached')
        ok(page.url == url_of('Plakaty 24h') and page.evaluate('window.__same === true'), 'Zobacz też')
        ok(intro.is_hidden(), 'tekst o ulotkach został na plakatach')
        page.go_back()
        page.wait_for_selector('#flyFormat')
        ok(page.url == url_of('Ulotki 24h') and intro.is_visible(), 'wstecz do tekstu')

        # 4. skip link, przełącznik języka
        page.evaluate('window.__same = true; document.querySelector(".skip-link").click()')
        page.wait_for_timeout(200)
        ok(page.evaluate('window.__same === true') and urlparse(page.url).path == '/online/ulotki/', 'skip link')
        page.locator('#languageToggle').click()
        page.wait_for_timeout(200)
        ok(intro.is_hidden(), 'EN: polski tekst nadal widoczny')
        footer = page.locator('.druk24-footer-calculators').inner_text()
        ok(not re.search(r'[ąćęłńśźż]', footer, re.I), f'EN: nieprzetłumaczona stopka: {footer}')
        page.locator('#languageToggle').click()
        ok(intro.is_visible(), 'PL: tekst nie wrócił')

        # 5. zamówienie z podstrony: send-order.php musi trafić do /online/
        for name in ('Wizytówki 24h', 'Ulotki 24h', 'Laminowanie'):
            page.goto(APP)
            page.evaluate('localStorage.clear()')
            php.clear()
            page.goto(url_of(name))
            page.wait_for_selector('#content ' + READY[name], state='attached')
            page.wait_for_function('document.querySelector("#calculate").innerText.includes("koszyk")')
            page.locator('#calculate').click()
            page.wait_for_selector('#orderName', state='attached')
            page.locator('#orderName').fill('Test Testowy')
            page.locator('#orderEmail').fill('test@example.com')
            page.locator('#orderPhone').fill('500600700')
            page.locator('#orderPrivacy').check()
            page.locator('#sendOrder').click()
            page.wait_for_selector('.order-success-card', timeout=15000)
            ok('/online/send-order.php' in php, f'{name}: send-order: {php}')
            ok(all(path.count('/') == 2 for path in php), f'{name}: php w złym folderze: {php}')

        # 6. index.html i link do zapisanego zamówienia
        page.goto(APP + 'index.html')
        page.wait_for_selector('#homeProductSearch', state='attached')
        nav('Plakaty 24h')
        page.evaluate('document.querySelector("[data-header-page=Start]").click()')
        ok(page.url == APP + 'index.html', f'index.html: {page.url}')
        page.goto(APP + '?q=ABCDEF1234')
        page.wait_for_selector('#homeProductSearch', state='attached')
        ok(page.url == APP + '?q=ABCDEF1234', f'?q= zgubione: {page.url}')

        ok(not errors, errors)
        ok(not bad, bad)
        context.close()
    browser.close()
server.shutdown()
print(f'OK: {checks} sprawdzeń')
