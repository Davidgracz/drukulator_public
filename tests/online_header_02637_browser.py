"""Druk24 online 0.26.37: logo, górne menu, Status zlecenia, Oferta / O nas / Kontakt.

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

with sync_playwright() as p:
    options = dict(headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
    if Path('/usr/bin/chromium').exists():
        options['executable_path'] = '/usr/bin/chromium'
    browser = p.chromium.launch(**options)
    for width in (1366, 390):
        context = browser.new_context(viewport={'width': width, 'height': 800}, locale='pl-PL')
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

        def menu(label):
            if width <= 1020:
                page.locator('#siteMenuToggle').click()
            page.locator(f'#siteNavigation > a[data-header-page="{label}"]').click()

        page.goto(APP)
        page.wait_for_selector('#homeProductSearch', state='attached')
        page.evaluate('window.__same = true')
        ok(page.locator('.druk24-online-logo img').get_attribute('alt') == 'Druk24 online' and page.evaluate('document.querySelector(".druk24-online-logo img").naturalWidth') > 0, 'logo')
        labels = page.evaluate('[...document.querySelectorAll("#siteNavigation > a, #orderStatusToggle")].map(e => e.textContent.replace("▾", "").trim())')
        ok(sorted(labels) == sorted(['Start', 'Oferta', 'Sprawdź plik', 'Status zlecenia', 'O nas', 'Kontakt']), f'menu: {labels}')
        for label, selector, path in (('Oferta', '.d24-offer', 'oferta/'), ('O nas', '.d24-info--text', 'o-nas/'), ('Kontakt', '.d24-contact', 'kontakt/')):
            menu(label)
            page.wait_for_selector('#content ' + selector)
            ok(page.url == APP + path, f'{label}: {page.url}')
            ok(page.evaluate('window.__same === true'), f'{label}: przeładowanie')
            ok(page.locator('.sidebar').is_hidden(), f'{label}: lista produktów po lewej')
            ok(page.locator('#siteNavigation .is-current').inner_text() == label, f'{label}: podświetlenie')
            ok(page.evaluate('document.documentElement.scrollWidth - innerWidth') <= 1, f'{label}: poziome przewijanie')
        hours = page.locator('.d24-hours').inner_text().lower()
        ok(all(t in hours for t in ('pracujemy dla ciebie', '08:00–18:00', 'poniedziałek–piątek', 'przyjmujemy zlecenia', '24 h', 'na dobę')), hours)
        ok('google.com/maps/embed' in page.locator('.d24-contact iframe').get_attribute('src'), 'mapa')

        # Oferta: alfabetycznie, każdy odnośnik prowadzi do kalkulatora, generatora albo Kontaktu
        menu('Oferta')
        letters = page.locator('.d24-offer h2').all_inner_texts()
        names = page.locator('.d24-offer a').all_inner_texts()
        key = "l => l.slice().sort((a, b) => a.localeCompare(b, 'pl'))"
        ok(letters == page.evaluate(key, letters) and names == page.evaluate(key, names), 'kolejność alfabetyczna')
        ok(len(names) == len(set(names)) >= 45, f'pozycji: {len(names)}')
        hrefs = page.evaluate('[...document.querySelectorAll(".d24-offer a")].map(a => a.getAttribute("href"))')
        ok(all(h and (root / urlparse(h).path.replace('/online/', '') / 'index.html').is_file() for h in hrefs), f'odnośniki: {hrefs}')
        page.evaluate('window.__same = true')
        page.locator('.d24-offer a', has_text=re.compile('^Wizytówki$')).click()
        page.wait_for_selector('#bcFormat', state='attached')
        ok(page.url == APP + 'wizytowki/' and page.evaluate('window.__same === true'), f'oferta -> wizytówki: {page.url}')
        ok(page.locator('.breadcrumb').count() == 0, 'drugi „Start” nad produktem')
        ok(page.locator('#navigation [data-page="Start"]').count() == 0, '„Start” w lewym menu')
        ok(page.locator('.sidebar .brand').count() == 0, '„Cennik online” z drukarką')

        # Status zlecenia
        if width <= 1020:
            page.locator('#siteMenuToggle').click()
        page.locator('#orderStatusToggle').click()
        panel = page.locator('#orderStatusPanel')
        ok(panel.is_visible() and '+48 91 831 47 47' in panel.inner_text() and 'biuro@druk24.szczecin.pl' in panel.inner_text(), 'status zlecenia')
        page.keyboard.press('Escape')
        ok(panel.is_hidden(), 'status: Esc nie zamyka')

        # logo i Start wracają na start sklepu, koszyk zostaje
        page.goto(APP + 'wizytowki/')
        page.wait_for_function('document.querySelector("#calculate")?.innerText.includes("koszyk")')
        page.locator('#calculate').click()
        page.wait_for_function('document.body.classList.contains("has-cart-items")')
        menu('Kontakt')
        page.wait_for_selector('.d24-contact')
        page.locator('.druk24-online-logo').click()
        page.wait_for_selector('#homeProductSearch', state='attached')
        ok(page.url == APP, f'logo: {page.url}')
        menu('Kontakt')
        page.wait_for_selector('.d24-contact')
        menu('Start')
        page.wait_for_selector('#homeProductSearch', state='attached')
        ok(page.url == APP, f'start: {page.url}')
        ok(page.evaluate('JSON.parse(localStorage.getItem("drukulator_cart")).length') == 1, 'koszyk zniknął')

        # EN
        page.goto(APP + 'kontakt/')
        page.wait_for_selector('.d24-contact')
        page.locator('#languageToggle').click()
        page.wait_for_timeout(300)
        text = page.locator('#content').inner_text()
        ok('We work for you'.lower() in text.lower() and 'Pracujemy' not in text, 'EN: kontakt')
        page.locator('#languageToggle').click()
        ok(not errors, errors)
        context.close()
    browser.close()
server.shutdown()
print(f'OK: {checks} sprawdzeń')
