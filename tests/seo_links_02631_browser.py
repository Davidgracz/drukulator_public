"""Druk24 0.26.31: menu i kafelki jako zwykłe linki oraz adresy generatorów banera i wizytówek.

Serwer statyczny w procesie testu; pliki *.php są udawane (nic nie jest wysyłane).
"""
import json
import os
import re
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
SITE = 'https://druk24.szczecin.pl/drukulator/'
checks = 0


def ok(condition, label):
    global checks
    assert condition, label
    checks += 1


routes_js = read('js/seo-routes.js')
routes = {name: (path, title) for name, path, title in
          re.findall(r'"([^"]+)": \{ path: "([^"]+)", title: "([^"]+)" \}', routes_js)}
tools = {key: (page, path, title) for key, page, path, title in
         re.findall(r'"([a-z]+)": \{ page: "([^"]+)", path: "([^"]+)", title: "([^"]+)" \}', routes_js)}
ok(sorted(tools) == ['baner', 'wizytowka'], f'generatory: {sorted(tools)}')

DIALOG = {'baner': 'dialog.d24bgs-dialog', 'wizytowka': 'dialog.d24cg-dialog'}
READY = {'baner': '#bannerMaterial', 'wizytowka': '#bcFormat'}

# ---- pliki ----
strip = lambda h: re.sub(r'<!--.*?-->', '', h, flags=re.S)
assets = lambda h: re.findall(r'<(?:script[^>]*\bsrc|link rel="stylesheet" href)="([^"]+)"', strip(h))
meta = lambda h, rx: unescape(re.search(rx, h).group(1))
every = [read(path + 'index.html') for path, _ in routes.values()]
product_titles = [title for _, title in routes.values()]
product_descriptions = [meta(h, r'<meta name="description" content="([^"]*)"') for h in every]
for key, (name, path, title) in tools.items():
    html = read(path + 'index.html')
    ok(assets(html) == assets(home_html), f'{path}: inna lista plików niż index.html')
    ok(f'data-start-page="{name}" data-start-tool="{key}"' in html, f'{path}: data-start-*')
    ok(f'rel="canonical" href="{SITE}{path}"' in html, f'{path}: canonical')
    ok(meta(html, r'<title>(.*?)</title>') == title and title not in product_titles, f'{path}: tytuł')
    description = meta(html, r'<meta name="description" content="([^"]*)"')
    ok(70 <= len(description) <= 170 and description not in product_descriptions, f'{path}: opis ({len(description)})')
    ok(f'data-route-intro="tool:{key}"' in html and html.count('<h1 id="routeIntroTitle"') == 1, f'{path}: tekst')
    ok(f'href="/drukulator/{path}" data-route-tool="{key}"' in home_html, f'strona główna nie linkuje do {path}')
    ok(f'{SITE}{path}</loc>' in read('sitemap.xml'), f'{path}: brak w sitemap.xml')
    ok(not re.search(r'\d\s*zł', re.sub(r'<p data-policy=.*?</p>', '', html[html.index('<section class="route-intro"'):html.index('<footer class="druk24-site-footer">')], flags=re.S)), f'{path}: cena w tekście')
for h in every + [read(p + 'index.html') for _, p, _ in tools.values()]:
    for href, key in re.findall(r'<a href="([^"]+)" data-route-tool="([^"]+)"', h):
        ok(href == '/drukulator/' + tools[key][1], f'zły link do generatora: {href}')


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


site = tempfile.mkdtemp()
os.symlink(root, Path(site) / 'drukulator')
server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=site))
threading.Thread(target=server.serve_forever, daemon=True).start()
base = f'http://127.0.0.1:{server.server_port}'
APP = base + '/drukulator/'

with sync_playwright() as p:
    options = dict(headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
    if Path('/usr/bin/chromium').exists():
        options['executable_path'] = '/usr/bin/chromium'
    browser = p.chromium.launch(**options)
    for width in (1440, 375):
        context = browser.new_context(viewport={'width': width, 'height': 900}, locale='pl-PL')
        errors, bad = [], []

        def handle(route):
            url = urlparse(route.request.url)
            if url.hostname != '127.0.0.1':
                return route.abort()
            if url.path.endswith('.php'):
                return route.fulfill(content_type='application/json', body=json.dumps({'success': True, 'cart': []}))
            return route.continue_()

        context.route('**/*', handle)
        page = context.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('response', lambda r: bad.append(r.url) if r.status >= 400 and '/drukulator/' in r.url
                and '/assets/malfini/' not in r.url else None)
        dialogs = lambda: page.evaluate('[...document.querySelectorAll("dialog[open]")].map(d => d.className)')
        path = lambda: urlparse(page.url).path
        nav = lambda name: page.evaluate('n => document.querySelector(`#navigation [data-page="${n}"]`).click()', name)

        # 1. menu i kafelki to linki z prawdziwymi adresami
        page.goto(APP)
        page.wait_for_selector('#homeProductSearch')
        links = page.evaluate('[...document.querySelectorAll("#navigation [data-page], [data-home-page]")]'
                              '.map(e => [e.tagName, e.dataset.page || e.dataset.homePage, e.getAttribute("href")])')
        ok(len(links) > 30, f'za mało linków: {len(links)}')
        for tag, name, href in links:
            expected = '/drukulator/' + (routes[name][0] if name in routes else '')
            ok(tag == 'A' and href == expected, f'{name}: <{tag.lower()} href={href}>')
        ok(page.evaluate('[...document.querySelectorAll("#navigation a, .home-product-tile")]'
                         '.every(e => getComputedStyle(e).textDecorationLine === "none")'), 'podkreślone linki w menu/kafelkach')
        ok(page.evaluate('[...document.querySelectorAll("#navigation button, button.home-product-tile")].length') == 0, 'zostały przyciski')

        # 2. zwykłe kliknięcie kafelka: bez przeładowania, adres produktu, aria-current
        page.evaluate('window.__same = true')
        page.locator('[data-home-page="Ulotki 24h"]').first.click()
        page.wait_for_selector('#flyFormat', state='attached')
        ok(path() == '/drukulator/ulotki/' and page.evaluate('window.__same === true'), f'kafelek: {path()}')
        ok(page.evaluate('[...document.querySelectorAll("#navigation [aria-current=page]")].map(e => e.dataset.page).join()') == 'Ulotki 24h', 'aria-current')

        # 3. Ctrl+kliknięcie i środkowy przycisk otwierają nową kartę, bieżąca zostaje
        if width == 1440:
            for extra in (dict(modifiers=['Control']), dict(button='middle')):
                with context.expect_page() as opened:
                    page.locator('#navigation [data-page="Plakaty 24h"]').click(**extra)
                tab = opened.value
                tab.wait_for_load_state()
                ok(urlparse(tab.url).path == '/drukulator/plakaty/' and path() == '/drukulator/ulotki/', f'nowa karta {extra}: {tab.url} / {path()}')
                tab.close()

        # 4. wejście prosto na adres generatora: okno otwarte, po zamknięciu zwykły kalkulator i tekst
        for key, (name, slug, title) in tools.items():
            page.goto(APP)
            page.evaluate('localStorage.clear()')
            page.goto(APP + slug)
            page.wait_for_selector(DIALOG[key] + '[open]')
            ok(path() == '/drukulator/' + slug and page.title() == title, f'{slug}: {path()} {page.title()}')
            ok(page.locator('#content ' + READY[key]).count() == 1, f'{slug}: brak kalkulatora')
            ok(page.evaluate('document.documentElement.scrollWidth - innerWidth') <= 1, f'{slug}: poziome przewijanie')
            page.keyboard.press('Escape')
            page.wait_for_timeout(300)
            ok(not dialogs(), f'{slug}: okno się nie zamknęło')
            ok(path() == '/drukulator/' + slug and page.locator('.route-intro').is_visible(), f'{slug}: po zamknięciu')
            ok(page.locator('#content .d24bg-entry:visible').count() == 1, f'{slug}: brak panelu generatora')
            # menu przełącza na adres produktu, Wstecz wraca na adres generatora (bez wyskakującego okna)
            nav(name)
            page.wait_for_timeout(400)
            ok(path() == '/drukulator/' + routes[name][0] and page.title() == routes[name][1], f'{slug} -> menu: {path()}')
            ok(page.locator('.route-intro').is_hidden(), f'{slug}: tekst generatora został na produkcie')
            page.go_back()
            page.wait_for_timeout(500)
            ok(path() == '/drukulator/' + slug and page.title() == title and not dialogs(), f'{slug} wstecz: {path()} {dialogs()}')
            ok(page.locator('.route-intro').is_visible(), f'{slug} wstecz: tekst')

        # 5. link do generatora w stopce; Wstecz zamyka okno
        for key, (name, slug, title) in tools.items():
            page.goto(APP)
            page.wait_for_selector('#homeProductSearch')
            page.evaluate('window.__same = true')
            page.locator(f'.druk24-footer-calculators a[data-route-tool="{key}"]').click()
            page.wait_for_selector(DIALOG[key] + '[open]')
            ok(path() == '/drukulator/' + slug and page.title() == title, f'stopka {key}: {path()}')
            ok(page.evaluate('window.__same === true'), f'stopka {key}: przeładowanie')
            page.go_back()
            page.wait_for_selector('#homeProductSearch')
            page.wait_for_timeout(300)
            ok(path() == '/drukulator/' and not dialogs(), f'wstecz z {key}: {path()} {dialogs()}')
            page.go_forward()
            page.wait_for_selector('#content ' + READY[key], state='attached')
            page.wait_for_timeout(300)
            ok(path() == '/drukulator/' + slug and not dialogs(), f'dalej do {key}: {path()} {dialogs()}')

        # 6. ten sam produkt: link do generatora nie czyści formularza
        page.goto(APP)
        page.wait_for_selector('#homeProductSearch')
        nav('Folie i banery 24h')
        page.wait_for_selector('#bannerWidth', state='attached')
        page.wait_for_timeout(300)
        page.evaluate('const f = document.getElementById("bannerWidth"); f.value = "250"; f.dispatchEvent(new Event("input", {bubbles: true}))')
        page.locator('.druk24-footer-calculators a[data-route-tool="baner"]').click()
        page.wait_for_selector(DIALOG['baner'] + '[open]')
        ok(page.input_value('#bannerWidth') == '250', 'wymiar zgubiony po otwarciu generatora')
        ok(page.locator('.d24bgs-dialog [data-size]').first.input_value() == '250', 'generator ma inny wymiar niż formularz')
        page.go_back()
        page.wait_for_timeout(500)
        ok(path() == '/drukulator/banery-i-folie/' and not dialogs() and page.input_value('#bannerWidth') == '250', f'wstecz na produkt: {path()} {dialogs()}')

        # 7. EN: linki do generatorów przetłumaczone
        page.locator('#languageToggle').click()
        page.wait_for_timeout(300)
        footer = page.locator('.druk24-footer-calculators').inner_text()
        ok('Banner generator' in footer and 'Business card generator' in footer, f'EN stopka: {footer}')
        page.locator('#languageToggle').click()

        ok(not errors, errors)
        ok(not bad, bad)
        context.close()
    browser.close()
server.shutdown()
print(f'OK: {checks} sprawdzeń')
