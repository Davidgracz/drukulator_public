"""0.26.54 (0.26.57: na telefonie na dole): strona główna — dwa banery promocyjne po prawej (DRUK10, WIZYT20) z przyciskiem „Kopiuj kod”, gwiazdką o niełączeniu promocji,
konfiguracja z data/home-promos.json (wymiana drugiego banera co tydzień), układ na komputerze/tablecie/telefonie, EN i tryb ciemny."""
import json
import os
import re
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
SHOTS = Path(os.environ.get('PROMO_SHOTS') or tempfile.mkdtemp(prefix='d24-promos-'))
html = (root / 'index.html').read_text()
html = re.sub(r'<script[^>]*\bsrc=[^>]*>\s*</script>', '', html, flags=re.I)
html = re.sub(r'<link[^>]*\brel="stylesheet"[^>]*>', '', html, flags=re.I)
styles = ['assets/styles.css', 'assets/frontend-refresh.css', 'assets/druk24-brand-forms.css',
          'assets/product-preview.css', 'assets/checkout-experience.css', 'assets/intelligent-search.css',
          'assets/quote-assistant-235.css', 'assets/intelligent-configurator.css', 'assets/variant-comparison.css',
          'assets/changes-02313.css', 'assets/malfini-preview.css', 'assets/compact-choices.css', 'assets/order-experience-239.css']
scripts = ['js/i18n.js', 'js/calculators.js', 'js/checkout-experience.js', 'js/intelligent-search.js',
           'js/quote-interpreter.js', 'js/malfini-preview.js', 'js/app.js', 'js/frontend-refresh.js',
           'js/smart-forms.js', 'js/product-preview.js', 'js/intelligent-configurator.js', 'js/variant-comparison.js']
prices, terms, cases = [json.loads((root / f).read_text()) for f in
                       ['data/prices.json', 'data/search-terms.json', 'data/case-items.json']]
repo_promos = json.loads((root / 'data/home-promos.json').read_text())
fails = []
checks = 0
def check(cond, label):
    global checks
    checks += 1
    if not cond:
        fails.append(label); print('FAIL', label, flush=True)

def open_home(browser, width=1440, promos='missing', clipboard='ok', theme=None):
    """promos: 'missing' (brak pliku), None/obiekt JSON jako zawartość data/home-promos.json."""
    page = browser.new_page(viewport={'width': width, 'height': 1000}, locale='pl-PL')
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.set_content(html, wait_until='domcontentloaded')
    page.evaluate('''([clip]) => {
        const mem = new Map();
        const storage = {getItem:k => mem.get(k) ?? null, setItem:(k,v) => mem.set(k,String(v)), removeItem:k => mem.delete(k), clear:() => mem.clear()};
        Object.defineProperty(window, 'localStorage', {configurable:true, value:storage});
        Object.defineProperty(window, 'sessionStorage', {configurable:true, value:storage});
        window.__copied = null; window.__execCopied = null;
        Object.defineProperty(navigator, 'clipboard', {configurable:true, value:{writeText: async text => { if (clip === 'fail') throw new Error('denied'); window.__copied = text; }}});
        document.execCommand = cmd => { if (cmd === 'copy') { window.__execCopied = document.activeElement && document.activeElement.value; return true; } return false; };
    }''', [clipboard])
    page.evaluate('''([pr, tr, ci, promos]) => {
        window.fetch = async (u) => {
            const url = String(u);
            if (url.includes('home-promos.json')) {
                if (promos === 'missing') return {ok:false, status:404, json: async () => ({}), text: async () => ''};
                return {ok:true, status:200, json: async () => promos, text: async () => JSON.stringify(promos)};
            }
            const json = url.includes('prices.json') ? pr : url.includes('search-terms.json') ? tr : url.includes('case-items.json') ? ci : {success:true};
            return {ok:true, status:200, json: async () => json, text: async () => JSON.stringify(json)};
        };
    }''', [prices, terms, cases, promos])
    for f in styles:
        page.evaluate('css=>{const node=document.createElement("style");node.textContent=css;document.head.append(node);}', (root / f).read_text())
    if theme:
        page.evaluate("t => { document.documentElement.dataset.theme = t; }", theme)
    for script in scripts:
        page.add_script_tag(content=(root / script).read_text())
    page.wait_for_selector('.home-conversion-hero', timeout=10000, state='attached')
    return page, errors

def box(page, selector):
    return page.locator(selector).first.bounding_box()

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, executable_path='/usr/bin/chromium', args=['--no-sandbox', '--disable-dev-shm-usage'])

    # ---------- komputer: dwa banery jeden pod drugim, po prawej ----------
    page, errors = open_home(browser)
    promos = page.locator('.home-promos')
    check(promos.is_visible(), 'banery są widoczne na komputerze')
    check('To naprawdę proste' not in page.locator('.home-conversion-hero').inner_text() and page.locator('.home-simple-steps').count() == 0, 'bloku „To naprawdę proste” już nie ma')
    cards = page.locator('.home-promo')
    check(cards.count() == 2, f'dwa banery ({cards.count()})')
    first, second = cards.nth(0).inner_text(), cards.nth(1).inner_text()
    check('Online zawsze taniej' in first and '10%' in first and 'rabatu' in first and 'na wszystko' in first and 'DRUK10' in first and 'Tylko z kodem' in first, f'baner 1: {first!r}')
    check('W tym tygodniu' in second and '20%' in second and 'rabatu' in second and 'na wizytówki' in second and 'WIZYT20' in second and 'Tylko z kodem' in second, f'baner 2: {second!r}')
    b1, b2, main = box(page, '.home-promo:nth-of-type(1)'), box(page, '.home-promo:nth-of-type(2)'), box(page, '.home-conversion-hero__main')
    check(b2['y'] >= b1['y'] + b1['height'] - 1 and abs(b1['x'] - b2['x']) < 2 and abs(b1['width'] - b2['width']) < 2, f'drugi baner pod pierwszym ({b1}, {b2})')
    check(b1['x'] >= main['x'] + main['width'] - 1, 'banery są po prawej stronie bloku powitalnego')
    note = page.locator('.home-promos__note').inner_text()
    check(note.startswith('*') and 'Promocje nie łączą się ze sobą' in note, f'gwiazdka: promocje się nie łączą ({note!r})')
    check(all('*' in t for t in page.locator('.home-promo__only').all_inner_texts()), 'gwiazdka przy każdym „Tylko z kodem”')
    check(page.locator('.home-promo__code').evaluate_all('els => els.map(e => e.tagName)') == ['BUTTON', 'BUTTON'], 'kody to przyciski')
    check(all('Kopiuj kod' in t for t in page.locator('.home-promo__code').all_inner_texts()), 'przy każdym kodzie jest „Kopiuj kod”')
    check(page.evaluate('document.documentElement.scrollWidth') <= 1441, 'komputer: brak poziomego przewijania')
    page.screenshot(path=str(SHOTS / 'glowna-komputer.png'))

    # ---------- kopiowanie jednym kliknięciem ----------
    page.locator('.home-promo__code[data-copy-promo="DRUK10"]').click()
    page.wait_for_function('window.__copied === "DRUK10"')
    check(page.evaluate('window.__copied') == 'DRUK10', 'kliknięcie kopiuje DRUK10')
    btn = page.locator('.home-promo__code[data-copy-promo="DRUK10"]')
    check('Skopiowano' in btn.inner_text() and 'is-copied' in (btn.get_attribute('class') or ''), f'potwierdzenie „Skopiowano” ({btn.inner_text()!r})')
    check('Skopiowano kod DRUK10' in page.locator('[data-promo-status]').inner_text(), 'komunikat dla czytnika ekranu')
    page.screenshot(path=str(SHOTS / 'glowna-skopiowano.png'), clip={'x': b1['x'] - 10, 'y': b1['y'] - 10, 'width': b1['width'] + 20, 'height': b1['height'] + 20})
    page.wait_for_timeout(2500)
    check('Kopiuj kod' in btn.inner_text() and 'Skopiowano' not in btn.inner_text(), 'po chwili wraca napis „Kopiuj kod”')
    page.locator('.home-promo__code[data-copy-promo="WIZYT20"]').click()
    page.wait_for_function('window.__copied === "WIZYT20"')
    check(page.evaluate('window.__copied') == 'WIZYT20', 'kliknięcie kopiuje WIZYT20')
    # klawiatura
    page.locator('.home-promo__code[data-copy-promo="DRUK10"]').focus()
    page.evaluate('window.__copied = null')
    page.keyboard.press('Enter')
    page.wait_for_function('window.__copied === "DRUK10"')
    check(True, 'Enter na kodzie też kopiuje')
    check(not errors, f'błędy JS: {errors}')
    page.close()

    # ---------- schowek zablokowany => kopiowanie awaryjne ----------
    page, errors = open_home(browser, clipboard='fail')
    page.locator('.home-promo__code[data-copy-promo="WIZYT20"]').click()
    page.wait_for_function('window.__execCopied === "WIZYT20"')
    check('Skopiowano' in page.locator('.home-promo__code[data-copy-promo="WIZYT20"]').inner_text(), 'awaryjne kopiowanie działa, gdy przeglądarka blokuje schowek')
    page.close()

    # ---------- konfiguracja z pliku data/home-promos.json ----------
    page, errors = open_home(browser, promos=repo_promos)
    check(page.locator('.home-promo').count() == 2 and page.locator('.home-promo__code').evaluate_all('els => els.map(e => e.dataset.copyPromo)') == ['DRUK10', 'WIZYT20'], 'plik z repozytorium daje te same dwa banery')
    page.close()

    weekly = {'banners': [repo_promos['banners'][0], {'id': 'week', 'kicker': 'W tym tygodniu', 'offer': '15% rabatu', 'scope': 'na ulotki', 'code': 'ulotki15'}]}
    page, errors = open_home(browser, promos=weekly)
    t = page.locator('.home-promo').nth(1).inner_text()
    check('15%' in t and 'na ulotki' in t and 'ULOTKI15' in t and 'WIZYT20' not in t, f'podmiana drugiego banera w pliku działa ({t!r})')
    check('Promocje nie łączą się ze sobą' in page.locator('.home-promos__note').inner_text(), 'bez „note” w pliku jest domyślna gwiazdka')
    page.close()

    expired = {'banners': [repo_promos['banners'][0], dict(repo_promos['banners'][1], until='2020-01-01')]}
    page, errors = open_home(browser, promos=expired)
    check(page.locator('.home-promo').count() == 1 and 'DRUK10' in page.locator('.home-promos').inner_text() and 'WIZYT20' not in page.locator('.home-promos').inner_text(), 'baner po terminie „until” znika')
    page.close()
    future = {'banners': [repo_promos['banners'][0], dict(repo_promos['banners'][1], **{'from': '2999-01-01'})]}
    page, errors = open_home(browser, promos=future)
    check(page.locator('.home-promo').count() == 1, 'baner przed datą „from” jeszcze się nie pokazuje')
    page.close()

    page, errors = open_home(browser, promos={'banners': []})
    check(page.locator('.home-promos').count() == 0 and 'home-conversion-hero--solo' in (page.locator('.home-conversion-hero').get_attribute('class') or ''), 'pusta lista banerów chowa kolumnę z promocjami')
    check(page.locator('.home-conversion-hero__main').is_visible(), 'blok powitalny zostaje')
    page.close()

    page, errors = open_home(browser, promos={'success': True})
    check(page.locator('.home-promo').count() == 2, 'plik bez listy „banners” = banery domyślne')
    page.close()

    evil = {'banners': [{'kicker': '<img src=x onerror=window.__xss=1>', 'offer': '5% rabatu', 'scope': '"><b>x</b>', 'code': 'a<b>"c-1 '}]}
    page, errors = open_home(browser, promos=evil)
    check(page.evaluate('window.__xss') is None and page.locator('.home-promo b').count() == 0 and page.locator('.home-promo img').count() == 0, 'treści z pliku są zabezpieczone przed wstrzyknięciem HTML')
    check(page.locator('.home-promo__code').first.get_attribute('data-copy-promo') == 'ABC-1' and page.locator('.home-promo').count() == 1, 'kod jest czyszczony do dużych liter, cyfr i myślnika')
    page.close()

    # ---------- tablet: pod blokiem powitalnym, dwa obok siebie ----------
    page, errors = open_home(browser, width=1100)
    check(page.locator('.home-promos').is_visible(), 'tablet: banery widoczne')
    main, b1, b2 = box(page, '.home-conversion-hero__main'), box(page, '.home-promo:nth-of-type(1)'), box(page, '.home-promo:nth-of-type(2)')
    check(b1['y'] >= main['y'] + main['height'] - 1 and abs(b1['y'] - b2['y']) < 2 and b2['x'] > b1['x'], f'tablet: banery pod blokiem powitalnym, obok siebie ({main}, {b1}, {b2})')
    check(page.evaluate('document.documentElement.scrollWidth') <= 1101, 'tablet: brak poziomego przewijania')
    page.screenshot(path=str(SHOTS / 'glowna-tablet.png'))
    page.close()

    # ---------- telefon ----------
    page, errors = open_home(browser, width=375)
    check(page.locator('.home-promos').is_visible() and page.locator('.home-conversion-hero__main').is_hidden(), 'telefon: widać banery, blok powitalny jest schowany')
    b1, b2 = box(page, '.home-promo:nth-of-type(1)'), box(page, '.home-promo:nth-of-type(2)')
    check(b2['y'] >= b1['y'] + b1['height'] - 1 and abs(b1['x'] - b2['x']) < 2 and b1['width'] > 300, f'telefon: banery jeden pod drugim, na całą szerokość ({b1})')
    check(page.evaluate('document.documentElement.scrollWidth') <= 376, 'telefon: brak poziomego przewijania')
    # 0.26.57: na telefonie banery są na samym dole strony głównej, pod produktami i paskiem informacji
    hero_b, pop_b, strip_b = box(page, '.home-conversion-hero'), box(page, '.home-popular'), box(page, '.home-trust-strip')
    check(hero_b['y'] >= strip_b['y'] + strip_b['height'] - 1, f'telefon: banery są pod paskiem informacji, na samym dole ({hero_b["y"]:.0f} vs {strip_b["y"]:.0f})')
    check(pop_b['y'] < hero_b['y'] and pop_b['y'] < 700, f'telefon: produkty są na górze strony, przed banerami ({pop_b["y"]:.0f})')
    check(min(page.locator('.home-promo__code').evaluate_all('els => els.map(e => e.getBoundingClientRect().height)')) >= 40, 'telefon: przycisk kodu ma wygodny rozmiar')
    page.screenshot(path=str(SHOTS / 'glowna-telefon.png'))
    page.locator('.home-conversion-hero').scroll_into_view_if_needed()
    page.screenshot(path=str(SHOTS / 'glowna-telefon-dol.png'))
    page.evaluate("document.documentElement.dataset.theme='dark'")
    page.screenshot(path=str(SHOTS / 'glowna-telefon-ciemny.png'))
    page.close()
    page, errors = open_home(browser, width=375, promos={'banners': []})
    check(page.locator('.home-conversion-hero').is_hidden(), 'telefon: bez banerów nie zostaje pusty blok')
    page.close()

    # ---------- angielski i tryb ciemny ----------
    page, errors = open_home(browser, theme='dark')
    page.evaluate("window.DrukulatorI18n.setLanguage('en')")
    page.wait_for_timeout(300)
    en = page.locator('.home-promos').inner_text()
    for needle in ('Always cheaper online', 'This week', 'off', 'on everything', 'on business cards', 'Only with code*', 'Copy code', 'DRUK10', 'WIZYT20', 'Promotions cannot be combined'):
        check(needle in en, f'EN: {needle}')
    page.locator('.home-promo__code[data-copy-promo="DRUK10"]').click()
    page.wait_for_function('window.__copied === "DRUK10"')
    page.wait_for_timeout(200)
    check('Copied' in page.locator('.home-promo__code[data-copy-promo="DRUK10"]').inner_text(), 'EN: potwierdzenie po skopiowaniu')
    page.screenshot(path=str(SHOTS / 'glowna-ciemny-en.png'))
    check(not errors, f'błędy JS: {errors}')
    page.close()
    browser.close()

print(f'{checks} sprawdzeń, {len(fails)} błędów')
raise SystemExit(1 if fails else 0)
