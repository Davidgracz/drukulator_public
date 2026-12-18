"""0.26.55: Druk cyfrowy 24h — foliowanie dopiero od 5 sztuk (klienci zamawiali po jednej sztuce, a tego nie robimy).
Sprawdza: pole foliowania jest przygaszone poniżej 5 sztuk, napisy, wycena bez folii, zerowanie wyboru po zatwierdzeniu ilości,
brak gubienia wyboru podczas wpisywania, pierwszeństwo komunikatu o papierze, zamówienie bez „Foliowanie” w szczegółach, EN i telefon."""
import json
import os
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
html = (root / 'index.html').read_text()
html = re.sub(r'<script[^>]*\bsrc=[^>]*>\s*</script>', '', html, flags=re.I)
html = re.sub(r'<link[^>]*\brel="stylesheet"[^>]*>', '', html, flags=re.I)
styles = ['assets/styles.css', 'assets/frontend-refresh.css', 'assets/druk24-brand-forms.css',
          'assets/product-preview.css', 'assets/checkout-experience.css', 'assets/intelligent-search.css',
          'assets/quote-assistant-235.css', 'assets/intelligent-configurator.css', 'assets/variant-comparison.css',
          'assets/changes-02313.css', 'assets/malfini-preview.css', 'assets/compact-choices.css', 'assets/order-experience-239.css',
          'assets/ux-clarity.css']
scripts = ['js/i18n.js', 'js/calculators.js', 'js/checkout-experience.js', 'js/intelligent-search.js',
           'js/quote-interpreter.js', 'js/malfini-preview.js', 'js/app.js', 'js/frontend-refresh.js',
           'js/smart-forms.js', 'js/product-preview.js', 'js/intelligent-configurator.js', 'js/variant-comparison.js']
prices, terms, cases = [json.loads((root / f).read_text()) for f in
                        ['data/prices.json', 'data/search-terms.json', 'data/case-items.json']]
PAGE = 'Druk cyfrowy i ksero 24h'
fails = []
checks = 0
def check(cond, label):
    global checks
    checks += 1
    if not cond:
        fails.append(label); print('FAIL', label, flush=True)

def boot(browser, width=1300):
    page = browser.new_page(viewport={'width': width, 'height': 1000}, locale='pl-PL')
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.set_content(html, wait_until='domcontentloaded')
    page.evaluate('''() => { const m = new Map(); const st = {getItem:k => m.get(k) ?? null, setItem:(k,v) => m.set(k,String(v)), removeItem:k => m.delete(k), clear:() => m.clear()};
        Object.defineProperty(window, 'localStorage', {configurable:true, value:st}); Object.defineProperty(window, 'sessionStorage', {configurable:true, value:st}); }''')
    page.evaluate('''([pr, tr, ci]) => { window.fetch = async (u) => { u = String(u);
        const json = u.includes('prices.json') ? pr : u.includes('search-terms.json') ? tr : u.includes('case-items.json') ? ci : {success:true};
        return {ok:true, status:200, json: async () => json, text: async () => JSON.stringify(json)}; }; }''', [prices, terms, cases])
    for f in styles:
        page.evaluate('css => { const n = document.createElement("style"); n.textContent = css; document.head.append(n); }', (root / f).read_text())
    for script in scripts:
        page.add_script_tag(content=(root / script).read_text())
    page.wait_for_selector('.home-conversion-hero', timeout=10000, state='attached')
    page.wait_for_timeout(250)
    page.locator(f'nav#navigation [data-page="{PAGE}"]').evaluate('b => b.click()')
    page.wait_for_timeout(350)
    page.locator('#digService').evaluate('(el) => { el.value = "Druk cyfrowy 24h"; el.dispatchEvent(new Event("change", {bubbles:true})); }')
    page.wait_for_timeout(300)
    return page, errors

def setv(page, sel, v):
    page.locator(sel).evaluate('(el, v) => { el.value = v; el.dispatchEvent(new Event("input", {bubbles:true})); el.dispatchEvent(new Event("change", {bubbles:true})); }', v)
    page.wait_for_timeout(150)
def typing(page, sel, v):   # tylko zdarzenie input — pole jeszcze niezatwierdzone
    page.locator(sel).evaluate('(el, v) => { el.value = v; el.dispatchEvent(new Event("input", {bubbles:true})); }', v)
    page.wait_for_timeout(150)
def commit(page, sel):
    page.locator(sel).evaluate('el => el.dispatchEvent(new Event("change", {bubbles:true}))')
    page.wait_for_timeout(150)
def inactive(page): return page.locator('#digFoilField.d24-field-inactive').count() == 1
def state(page): return page.locator('#digFoilState').text_content().strip()
def note(page): return page.locator('#digFoilNote').text_content().strip()
def quote(page):
    page.locator('#calculate').evaluate('b => b.click()'); page.wait_for_timeout(250)
    return page.locator('#quoteArea').text_content().replace('\u00a0', ' ')

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, executable_path='/usr/bin/chromium', args=['--no-sandbox', '--disable-dev-shm-usage'])
    for width in (1300, 390):
        page, errors = boot(browser, width)
        tag = f'[{width}] '
        setv(page, '#digColor', 'Czarno-biały'); setv(page, '#digPaper', 'Papier kredowy 250 g'); setv(page, '#digSide', 'Jednostronny'); setv(page, '#digQty', '10')

        # --- 1 sztuka: foliowanie niedostępne ---
        setv(page, '#digSets', '1')
        check(inactive(page), tag + '1 sztuka: pole foliowania jest przygaszone')
        check(page.locator('#digFoilField').evaluate('e => e.inert'), tag + '1 sztuka: pole foliowania jest zablokowane')
        check(state(page) == 'Od 5 sztuk', tag + f'1 sztuka: nagłówek „Od 5 sztuk” ({state(page)!r})')
        check('od 5 sztuk' in note(page), tag + f'1 sztuka: komunikat przy polu ({note(page)!r})')
        page.locator('#digFoilBox > summary').click(); page.wait_for_timeout(200)
        check(page.locator('#digFoilNote').is_visible(), tag + '1 sztuka: po rozwinięciu sekcji komunikat jest widoczny')
        if os.environ.get('FOIL_SHOTS'): page.locator('#digFoilBox').screenshot(path=str(Path(os.environ['FOIL_SHOTS']) / f'foliowanie-1-szt-{width}.png'))
        page.locator('#digFoilBox > summary').click(); page.wait_for_timeout(100)
        check('Foliowanie' not in quote(page), tag + '1 sztuka: wycena bez foliowania')
        for n in ('2', '4'):
            setv(page, '#digSets', n)
            check(inactive(page) and state(page) == 'Od 5 sztuk', tag + f'{n} sztuki: nadal niedostępne')

        # --- 5 sztuk: dostępne ---
        setv(page, '#digSets', '5')
        check(not inactive(page) and not page.locator('#digFoilField').evaluate('e => e.inert'), tag + '5 sztuk: pole foliowania aktywne')
        check(state(page) == 'Brak', tag + f'5 sztuk: nagłówek „Brak” ({state(page)!r})')
        base_text = quote(page)
        setv(page, '#digFoil', 'Błysk')
        with_foil = quote(page)
        check('Foliowanie' in with_foil and 'Z folią błysk' in with_foil.replace('\n', ' '), tag + '5 sztuk: wycena pokazuje foliowanie')
        check('+' in state(page) and 'zł' in state(page) and 'Z folią błysk' in state(page), tag + f'5 sztuk: nagłówek z ceną folii ({state(page)!r})')

        # --- wpisywanie „20” nad „10” nie gubi wyboru, ale poniżej 5 folia nie jest liczona ---
        typing(page, '#digSets', '2')
        check(page.locator('#digFoil').input_value() == 'Błysk', tag + 'w trakcie wpisywania wybór folii zostaje')
        check(state(page) == 'Od 5 sztuk' and inactive(page), tag + 'w trakcie wpisywania poniżej 5: pole przygaszone')
        check('Foliowanie' not in quote(page), tag + 'w trakcie wpisywania poniżej 5: folia nie jest doliczana')
        typing(page, '#digSets', '20'); commit(page, '#digSets')
        check(page.locator('#digFoil').input_value() == 'Błysk' and not inactive(page), tag + 'po wpisaniu 20 folia nadal wybrana i aktywna')
        check('Foliowanie' in quote(page), tag + 'po wpisaniu 20 folia jest doliczana')

        # --- zatwierdzenie ilości poniżej 5 zeruje wybór ---
        setv(page, '#digSets', '3')
        check(page.locator('#digFoil').input_value() == 'Brak' and inactive(page), tag + 'po zatwierdzeniu 3 sztuk wybór folii wraca na „Brak”')
        q = quote(page)
        check('Foliowanie' not in q and 'zł' in q, tag + 'po zatwierdzeniu 3 sztuk wycena działa bez folii')
        setv(page, '#digSets', '7')
        check(not inactive(page) and page.locator('#digFoil').input_value() == 'Brak', tag + 'po powrocie do 7 sztuk można wybrać folię od nowa')

        # --- papier: komunikat o papierze ma pierwszeństwo ---
        setv(page, '#digPaper', 'Standardowy 80 g')
        check(state(page) == 'Tylko dla papieru od 250 g' and 'tylko dla papieru od 250 g' in note(page), tag + 'papier 80 g: komunikat o papierze, nie o ilości')
        setv(page, '#digSets', '1')
        check(state(page) == 'Tylko dla papieru od 250 g', tag + 'papier 80 g i 1 sztuka: nadal komunikat o papierze')
        setv(page, '#digPaper', 'Papier kredowy 300 g')
        check(state(page) == 'Od 5 sztuk', tag + 'papier 300 g i 1 sztuka: komunikat o ilości')
        check(not errors, tag + f'błędy JS: {errors}')

        if width == 1300:
            # --- angielski ---
            page.evaluate("window.DrukulatorI18n.setLanguage('en')"); page.wait_for_timeout(400)
            check(state(page) == 'From 5 pieces', tag + f'EN: nagłówek ({state(page)!r})')
            check('We laminate from 5 pieces' in note(page), tag + f'EN: komunikat ({note(page)!r})')
            page.evaluate("window.DrukulatorI18n.setLanguage('pl')"); page.wait_for_timeout(300)
        page.close()
    browser.close()

# kalkulator: błąd dla bezpośredniego wywołania
import subprocess
out = subprocess.run(['node', '-e', '''
const fs=require("fs"),vm=require("vm");const ctx={};ctx.window=ctx;vm.runInNewContext(fs.readFileSync("js/calculators.js","utf8"),ctx);
const prices=JSON.parse(fs.readFileSync("data/prices.json","utf8"));
try{ctx.Calculators.calculateDigitalPrint(prices,{colorMode:"Kolorowy",pages:4,sets:1,paperType:"Papier kredowy 250 g",foilType:"Mat"});console.log("NO ERROR")}catch(e){console.log(e.message)}
'''], cwd=root, capture_output=True, text=True).stdout.strip()
check(out == 'Foliowanie jest dostępne od 5 sztuk.', f'kalkulator rzuca czytelny błąd: {out!r}')
print(f'{checks} sprawdzeń, {len(fails)} błędów')
raise SystemExit(1 if fails else 0)
