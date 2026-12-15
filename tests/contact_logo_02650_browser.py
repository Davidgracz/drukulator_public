"""Druk24 online 0.26.50: kafelki godzin w Kontakcie (kolumny równe z danymi i mapą) oraz logo klikalne w całości.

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

RECTS = '''() => {
  const r = s => { const b = document.querySelector(s).getBoundingClientRect(); return {l: Math.round(b.left), r: Math.round(b.right), h: Math.round(b.height)}; };
  const bg = s => getComputedStyle(document.querySelector(s)).backgroundColor;
  return {blue: r('.d24-hours__card--accent'), white: r('.d24-hours__card:not(.d24-hours__card--accent)'), data: r('.d24-contact__data'), map: r('.d24-contact__map'),
          blueBg: bg('.d24-hours__card--accent'), whiteBg: bg('.d24-hours__card:not(.d24-hours__card--accent)'),
          blueText: document.querySelector('.d24-hours__card--accent span').textContent, whiteText: document.querySelector('.d24-hours__card:not(.d24-hours__card--accent) span').textContent};
}'''

with sync_playwright() as p:
    options = dict(headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
    if Path('/usr/bin/chromium').exists():
        options['executable_path'] = '/usr/bin/chromium'
    browser = p.chromium.launch(**options)
    for width in (1366, 1024, 820, 390):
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

        # --- Kontakt ---
        page.goto(APP + 'kontakt/')
        page.wait_for_selector('.d24-hours')
        info = page.evaluate(RECTS)
        ok(info['blueText'] == 'Pracujemy dla Ciebie' and info['whiteText'] == 'Przyjmujemy zlecenia', f'{width}: teksty kafelków {info}')
        ok(info['blueBg'] == 'rgb(50, 119, 184)', f'{width}: „Pracujemy dla Ciebie” na niebieskim tle: {info["blueBg"]}')
        ok(info['whiteBg'] == 'rgb(255, 255, 255)', f'{width}: „Przyjmujemy zlecenia” na białym tle: {info["whiteBg"]}')
        ok(info['blue']['h'] == info['white']['h'], f'{width}: kafelki tej samej wysokości {info}')
        if width > 820:
            # dwie kolumny: biały nad danymi po lewej, niebieski nad mapą po prawej, krawędzie co do piksela
            ok(info['white']['l'] < info['blue']['l'], f'{width}: biały po lewej, niebieski po prawej')
            ok(info['white']['l'] == info['data']['l'] and info['white']['r'] == info['data']['r'], f'{width}: biały równy z danymi {info}')
            ok(info['blue']['l'] == info['map']['l'] and info['blue']['r'] == info['map']['r'], f'{width}: niebieski równy z mapą {info}')
        else:
            # jedna kolumna kontaktu: oba kafelki mieszczą się w szerokości danych/mapy
            ok(info['blue']['l'] >= info['data']['l'] - 1 and info['white']['r'] <= info['data']['r'] + 1, f'{width}: kafelki w szerokości strony {info}')
        ok(page.evaluate('document.documentElement.scrollWidth - innerWidth') <= 1, f'{width}: poziome przewijanie w Kontakcie')
        hours = page.locator('.d24-hours').inner_text().lower()
        ok(all(t in hours for t in ('08:00–18:00', 'poniedziałek–piątek', '24 h', 'na dobę')), hours)

        # --- Logo: klikalne w całości ---
        for path in ('', 'kontakt/', 'wizytowki/'):
            page.goto(APP + path)
            page.wait_for_selector('.druk24-online-logo')
            page.wait_for_timeout(300)
            box = page.evaluate('''() => { const a = document.querySelector('.druk24-online-logo'); const b = a.getBoundingClientRect(); const i = a.querySelector('img').getBoundingClientRect();
                return {a: [b.left, b.top, b.width, b.height], img: [i.left, i.top, i.width, i.height]}; }''')
            ok(box['a'][2] >= box['img'][2] and box['a'][3] >= box['img'][3], f'{width} {path or "/"}: link obejmuje cały obrazek {box}')
            # w pięciu miejscach na wysokości środka: sam początek napisu, środek, przed kółkiem, kółko, prawy brzeg
            for fraction in (0.03, 0.2, 0.45, 0.75, 0.96):
                x = box['img'][0] + box['img'][2] * fraction
                y = box['img'][1] + box['img'][3] / 2
                hit = page.evaluate('([x, y]) => { const e = document.elementFromPoint(x, y); return !!(e && e.closest("a.druk24-online-logo")); }', [x, y])
                ok(hit, f'{width} {path or "/"}: punkt {fraction} logo nie jest linkiem')
            # kliknięcie w sam początek napisu (nie w kółko) prowadzi na stronę główną kalkulatora
            if path:
                page.mouse.click(box['img'][0] + box['img'][2] * 0.08, box['img'][1] + box['img'][3] / 2)
                page.wait_for_selector('#homeProductSearch', state='attached')
                ok(page.url == APP, f'{width} {path}: po kliknięciu w napis: {page.url}')
        ok(page.evaluate('document.querySelector(".druk24-online-logo img").naturalWidth') > 0, f'{width}: logo ma wymiary własne')
        ok(not errors, f'{width}: błędy JS {errors}')
        context.close()
    browser.close()

print(f'{checks} sprawdzeń OK, 0 błędów')
