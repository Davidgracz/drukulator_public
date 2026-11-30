"""Druk24 0.26.32: poprawki wyglądu generatora wizytówek.

Trzy gotowe wizytówki w rzędzie, układ „Duży nagłówek”, brak przycisku wczytywania PDF, kolory w jednej linii,
cztery suwaki rozmiaru i usuwanie rewersu. Serwer statyczny w procesie testu; pliki *.php nie działają.
"""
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


source = (root / 'js' / 'card-generator.js').read_text(encoding='utf-8')
ok('Duży nagłówek' in source and 'Kolorowy nagłówek' not in source, 'nazwa układu')
ok('Wczytaj projekt z PDF' not in (root / 'js' / 'app.js').read_text(encoding='utf-8'), 'app.js')
ok('wczytać ponownie w generatorze' not in (root / 'js' / 'app.js').read_text(encoding='utf-8'), 'opis projektu w zamówieniu')


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


site = tempfile.mkdtemp()
os.symlink(root, Path(site) / 'drukulator')
server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=site))
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{server.server_port}/drukulator/generator-wizytowek/'

D = 'dialog.d24cg-dialog'
# rozmiary pisma (px) wszystkich napisów narysowanych na jednej stronie wizytówki, wg tekstu
SIZES = """side => {
  const proto = CanvasRenderingContext2D.prototype, orig = proto.fillText, out = {};
  proto.fillText = function (text, ...rest) { const m = /([\\d.]+)px/.exec(this.font); if (m) out[String(text).toLowerCase()] = Math.round(Number(m[1]) * 10) / 10; return orig.call(this, text, ...rest); };
  try { window.Druk24CardSimple.render(document.createElement('canvas'), side); } finally { proto.fillText = orig; }
  return out;
}"""
ROW = """sel => { const r = [...document.querySelectorAll(sel)].map(e => e.getBoundingClientRect()); return r.map(b => [Math.round(b.top + b.height / 2), Math.round(b.left), Math.round(b.right), Math.round(b.width)]); }"""

with sync_playwright() as p:
    options = dict(headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
    if Path('/usr/bin/chromium').exists():
        options['executable_path'] = '/usr/bin/chromium'
    browser = p.chromium.launch(**options)
    errors = []

    def open_page(width, height, theme='light', before=None):
        context = browser.new_context(viewport={'width': width, 'height': height}, locale='pl-PL')
        context.add_init_script(f"localStorage.setItem('drukulator_theme', '{theme}')")
        if before:
            context.add_init_script(before)
        page = context.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.route('**/*', lambda r: r.abort() if urlparse(r.request.url).hostname != '127.0.0.1' else r.continue_())
        page.goto(URL)
        page.wait_for_selector(D + '[open]')
        page.wait_for_timeout(900)
        return context, page

    state = lambda page: page.evaluate('window.Druk24CardSimple.getState()')

    for width, height, theme in ((1440, 900, 'light'), (1366, 768, 'dark'), (375, 800, 'light'), (320, 640, 'dark')):
        tag = f'{width}px'
        context, page = open_page(width, height, theme)

        # 1. gotowe wizytówki: trzy w rzędzie, jak układy
        tiles = page.evaluate(ROW, D + ' [data-tpl]')
        layouts = page.evaluate(ROW, D + ' [data-layout]')
        ok(len(tiles) == 12, f'{tag}: liczba szablonów {len(tiles)}')
        for i in range(0, 12, 3):
            ok(len({t[1] for t in tiles[i:i + 3]}) == 3 and max(t[0] for t in tiles[i:i + 3]) - min(t[0] for t in tiles[i:i + 3]) <= 1, f'{tag}: rząd {i // 3 + 1} nie ma trzech kafelków')
        ok([t[1] for t in tiles[:3]] == [t[1] for t in layouts[:3]] and abs(tiles[0][3] - layouts[0][3]) <= 1, f'{tag}: kafelki szablonów inne niż układów')
        ok(page.evaluate(f"[...document.querySelectorAll('{D} [data-tpl]')].every(b => b.querySelectorAll('canvas').length === 1 && b.querySelector('canvas').width > 100)"), f'{tag}: miniatury')

        # 2. i 3.
        text = page.inner_text(D)
        ok('Duży nagłówek' in text and 'Kolorowy nagłówek' not in text, f'{tag}: Duży nagłówek')
        ok('Wczytaj projekt' not in text and page.locator(D + ' [data-act="import"], ' + D + ' input[accept*="pdf"]').count() == 0, f'{tag}: wczytywanie PDF zostało')

        # 4. kolory w jednej linii, dowolny kolor
        row = page.evaluate(ROW, D + ' .d24cg-colors > *')
        ok(len(row) == 5 and max(r[0] for r in row) - min(r[0] for r in row) <= 2, f'{tag}: kolory nie w jednej linii {row}')
        ok(page.evaluate(f"(() => {{ const c = document.querySelector('{D} .d24cg-colors'); return c.scrollWidth <= c.clientWidth && c.lastElementChild.getBoundingClientRect().right <= innerWidth; }})()"), f'{tag}: kolory wystają')
        ok(page.locator(D + ' .d24cg-colors input[type=color]').count() == 3, f'{tag}: trzy wybory koloru')
        # cały przycisk koloru otwiera natywny wybór (pole leży na wierzchu)
        page.locator(D + ' .d24cg-colors').scroll_into_view_if_needed()
        ok(page.evaluate(f"""[...document.querySelectorAll('{D} .d24cg-clr')].every(l => {{ l.scrollIntoView({{block: 'center'}}); const r = l.getBoundingClientRect(); return document.elementsFromPoint(r.left + r.width / 2, r.top + r.height / 2).find(e => l.contains(e)) === l.querySelector('input'); }})"""), f'{tag}: klik w kolor')
        ok(page.is_disabled(D + ' .d24cg-colors [data-clear]'), f'{tag}: ↺ bez zmian')
        for key, value in (('text', '#123456'), ('accent', '#e4008c'), ('bg', '#fff7d6')):
            page.evaluate(f"(() => {{ const i = document.querySelector('{D} [data-clr={key}]'); i.value = '{value}'; i.dispatchEvent(new Event('input', {{bubbles: true}})); }})()")
        page.wait_for_timeout(300)
        ok(state(page)['custom'] == {'text': '#123456', 'accent': '#e4008c', 'bg': '#fff7d6'}, f'{tag}: własne kolory {state(page)["custom"]}')
        ok(page.locator(D + ' .d24cg-clr.is-custom').count() == 3 and not page.is_disabled(D + ' .d24cg-colors [data-clear]'), f'{tag}: oznaczenie własnych')
        ok(page.evaluate(f"getComputedStyle(document.querySelector('{D} [data-clr=accent] + i')).backgroundColor") == 'rgb(228, 0, 140)', f'{tag}: kropka koloru')
        page.evaluate(f"document.querySelector('{D} .d24cg-colors [data-clear]').click()")
        page.wait_for_timeout(300)
        ok(state(page)['custom'] == {'text': '', 'accent': '', 'bg': ''}, f'{tag}: ↺ nie czyści')

        # 5. cztery suwaki
        labels = page.locator(D + ' .d24cg-sliders .d24bg-row > span:first-child').all_inner_texts()
        ok(labels == ['Imię i nazwisko', 'Stanowisko', 'Nazwa firmy', 'Pozostałe dane'], f'{tag}: suwaki {labels}')
        ok(page.evaluate(f"[...document.querySelectorAll('{D} .d24cg-sliders .d24bg-row > span:first-child')].every(s => s.scrollWidth <= s.clientWidth + 1 && s.getBoundingClientRect().height < 24)"), f'{tag}: opisy suwaków')

        # 6. rewers: dodanie i usunięcie
        ok(page.input_value('#bcSides') == 'Jednostronne', f'{tag}: start jednostronny')
        page.evaluate(f"document.querySelector('{D} [data-act=two-sided]').click()")
        page.wait_for_timeout(400)
        ok(page.input_value('#bcSides') == 'Dwustronne' and page.is_visible(D + ' [data-backremove]'), f'{tag}: dodanie rewersu')
        ok(page.is_hidden(D + ' [data-backfixed]'), f'{tag}: uwaga o offsecie przy druku cyfrowym')
        page.evaluate(f"document.querySelector('{D} [data-backremove]').click()")
        page.wait_for_timeout(400)
        ok(page.input_value('#bcSides') == 'Jednostronne' and page.is_hidden(D + ' [data-backbody]') and page.is_visible(D + ' [data-act="two-sided"]'), f'{tag}: usunięcie rewersu')
        page.evaluate(f"document.querySelector('{D} [data-act=two-sided]').click()")
        page.wait_for_timeout(300)
        page.click(D + ' [data-sides="Jednostronne"]')
        page.wait_for_timeout(300)
        ok(page.input_value('#bcSides') == 'Jednostronne', f'{tag}: przełącznik u góry')
        context.close()

    # suwaki zmieniają tylko swój napis
    context, page = open_page(1440, 900)
    page.evaluate("window.Druk24CardSimple.setState({ layout: 'bar' })")
    base = page.evaluate(SIZES, 'front')
    find = lambda sizes, needle: next(v for k, v in sizes.items() if needle in k)
    roles = {'nameScale': 'kowalski', 'titleScale': 'dyrektor', 'companyScale': 'twoja firma', 'textScale': '+48'}
    ok(all(any(n in k for k in base) for n in roles.values()), f'napisy na awersie: {list(base)}')
    for key, needle in roles.items():
        page.evaluate(f"(() => {{ const i = document.querySelector('{D} [data-s={key}]'); i.value = '70'; i.dispatchEvent(new Event('input', {{bubbles: true}})); }})()")
        page.wait_for_timeout(200)
        ok(state(page)[key] == 70 and page.inner_text(D + f' [data-out={key}]') == '70%', f'{key}: stan suwaka')
        now = page.evaluate(SIZES, 'front')
        for other, other_needle in roles.items():
            changed = find(now, other_needle) < find(base, other_needle) - 0.5
            ok(changed == (other == key), f'{key}: napis „{other_needle}” {find(base, other_needle)} -> {find(now, other_needle)}')
        page.evaluate(f"window.Druk24CardSimple.setState({{ {key}: 100 }})")
    # suwak firmy działa też na rewersie
    page.evaluate("window.Druk24CardSimple.applyTemplate(window.Druk24CardSimple.getTemplates()[0])")
    page.evaluate(f"document.querySelector('{D} [data-act=two-sided]').click()")
    page.evaluate("window.Druk24CardSimple.setState({ backLayout: 'brand' })")
    page.wait_for_timeout(300)
    big = page.evaluate(SIZES, 'back')
    page.evaluate("window.Druk24CardSimple.setState({ companyScale: 70 })")
    small = page.evaluate(SIZES, 'back')
    ok(find(small, 'twoja') < find(big, 'twoja') - 0.5, f'firma na rewersie: {big} -> {small}')

    # projekt w PDF nadal da się odtworzyć (funkcja zostaje, znika tylko przycisk), razem z nowymi suwakami
    page.evaluate("window.Druk24CardSimple.setState({ nameScale: 90, titleScale: 80, companyScale: 75, textScale: 65 })")
    payload = page.evaluate('window.Druk24CardSimple.exportProject()')
    page.evaluate("window.Druk24CardSimple.setState({ nameScale: 100, titleScale: 100, companyScale: 100, textScale: 100 })")
    page.evaluate('o => window.Druk24CardSimple.loadProject(o)', payload)
    s = state(page)
    ok([s['nameScale'], s['titleScale'], s['companyScale'], s['textScale']] == [90, 80, 75, 65], f'projekt: {s["nameScale"]}, {s["titleScale"]}, {s["companyScale"]}, {s["textScale"]}')
    # starszy projekt (jeden suwak „pozostałych”) zachowuje wygląd
    old = dict(payload, data={k: v for k, v in payload['data'].items() if k not in ('titleScale', 'companyScale')})
    page.evaluate('o => window.Druk24CardSimple.loadProject(o)', old)
    s = state(page)
    ok([s['titleScale'], s['companyScale'], s['textScale']] == [65, 65, 65], f'stary projekt: {s}')
    context.close()

    # zapis w przeglądarce sprzed 0.26.32
    context, page = open_page(1440, 900, before="if (!sessionStorage.getItem('x')) { sessionStorage.setItem('x', '1'); localStorage.setItem('druk24-card-simple-v1', JSON.stringify({ nameScale: 80, textScale: 70 })); }")
    s = state(page)
    ok([s['nameScale'], s['titleScale'], s['companyScale'], s['textScale']] == [80, 70, 70, 70], f'stary zapis: {s}')
    context.close()

    # offset: zawsze dwie strony, zamiast przycisku wyjaśnienie
    context, page = open_page(1440, 900)
    page.keyboard.press('Escape')
    page.select_option('#bcPrint', 'Offsetowy')
    page.wait_for_timeout(500)
    page.evaluate('window.Druk24CardSimple.open()')
    page.wait_for_timeout(700)
    ok(page.is_hidden(D + ' [data-backremove]') and page.is_visible(D + ' [data-backfixed]') and page.is_disabled(D + ' [data-sides="Jednostronne"]'), 'offset')
    context.close()

    ok(not errors, f'błędy strony: {errors[:3]}')
    browser.close()
server.shutdown()
print(f'card_generator_02632: OK ({checks} sprawdzeń)')
