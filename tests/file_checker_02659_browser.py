"""0.26.59: okno „Sprawdź plik” — przyciski (strona główna, menu, koszyk), wybór formatu i rodzaju druku, wczytanie PDF/JPG, raport z grupami i statusami,
przeliczenie po zmianie formatu, „Kopiuj raport”, angielski, telefon, ciemny motyw. Plik nie może być wysyłany na serwer."""
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from PIL import Image

root = Path(__file__).resolve().parents[1]
SHOTS = Path(os.environ.get('FC_SHOTS') or tempfile.mkdtemp(prefix='d24-fc-ui-'))
SHOTS.mkdir(parents=True, exist_ok=True)
fx = Path(tempfile.mkdtemp(prefix='d24-fc-fx-'))
html = (root / 'index.html').read_text()
nav_has_item = 'data-open-file-checker="menu"' in html
local_css = re.findall(r'<link[^>]*rel="stylesheet"[^>]*href="(assets/[^"?]+)', html)
html = re.sub(r'<script[^>]*\bsrc=[^>]*>\s*</script>', '', html, flags=re.I)
html = re.sub(r'<link[^>]*\brel="stylesheet"[^>]*>', '', html, flags=re.I)
styles = local_css   # wszystkie arkusze podłączone w index.html, jak na prawdziwej stronie
scripts = ['js/i18n.js', 'js/calculators.js', 'js/checkout-experience.js', 'js/intelligent-search.js',
           'js/quote-interpreter.js', 'js/malfini-preview.js', 'js/app.js', 'js/frontend-refresh.js',
           'js/smart-forms.js', 'js/product-preview.js', 'js/intelligent-configurator.js', 'js/variant-comparison.js',
           'js/file-checker.js', 'js/file-checker-ui.js']
prices, terms, cases = [json.loads((root / f).read_text()) for f in
                       ['data/prices.json', 'data/search-terms.json', 'data/case-items.json']]
fails = []
checks = 0
def check(cond, label):
    global checks
    checks += 1
    if not cond:
        fails.append(label); print('FAIL', label, flush=True)

# --- pliki testowe
w, h = (148 + 6) * mm, (210 + 6) * mm
c = canvas.Canvas(str(fx / 'Ulotka_FirmaXYZ_A5_CMYK.pdf'), pagesize=(w, h))
c.setTrimBox((3 * mm, 3 * mm, w - 3 * mm, h - 3 * mm)); c.setBleedBox((0, 0, w, h))
c.setFillColorCMYK(0.8, 0.2, 0, 0); c.rect(0, 0, w, h, fill=1, stroke=0); c.save()
Image.new('RGB', (600, 400), (200, 30, 30)).save(fx / 'photo_600x400.jpg', dpi=(72, 72))
c = canvas.Canvas(str(fx / 'Moja ulotka żółć.pdf'), pagesize=(210 * mm, 297 * mm))
c.setFillColorRGB(1, 0, 0); c.rect(10 * mm, 10 * mm, 50 * mm, 50 * mm, fill=1, stroke=0)
c.drawImage(str(fx / 'photo_600x400.jpg'), 20 * mm, 150 * mm, width=100 * mm, height=66.7 * mm)
c.setFont('Helvetica', 5); c.drawString(20 * mm, 100 * mm, 'maly napis'); c.save()
subprocess.run(['qpdf', '--encrypt', 'user', 'owner', '256', '--', str(fx / 'Moja ulotka żółć.pdf'), str(fx / 'zaszyfrowany.pdf')], check=True)
(fx / 'projekt.docx').write_bytes(b'PK\x03\x04 to nie jest sprawdzane')

def open_page(browser, width=1440, lang=None, theme=None, cart=False):
    page = browser.new_page(viewport={'width': width, 'height': 900}, locale='pl-PL')
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.set_content(html, wait_until='domcontentloaded')
    page.evaluate('''([cart]) => {
        const mem = new Map();
        if (cart) mem.set('drukulator_cart', JSON.stringify([{id:101, title:'Wizytówki', description:'100 sztuk', price:120, details:[]}]));
        const storage = {getItem:k => mem.get(k) ?? null, setItem:(k,v) => mem.set(k,String(v)), removeItem:k => mem.delete(k), clear:() => mem.clear()};
        Object.defineProperty(window, 'localStorage', {configurable:true, value:storage});
        Object.defineProperty(window, 'sessionStorage', {configurable:true, value:storage});
        window.__copied = null; window.__net = [];
        Object.defineProperty(navigator, 'clipboard', {configurable:true, value:{writeText: async text => { window.__copied = text; }}});
    }''', [cart])
    page.evaluate('''([pr, tr, ci]) => {
        window.fetch = async (u, o) => {
            const url = String(u);
            window.__net.push({url, method: (o && o.method) || 'GET', size: o && o.body ? (o.body.size || String(o.body).length) : 0});
            const json = url.includes('prices.json') ? pr : url.includes('search-terms.json') ? tr : url.includes('case-items.json') ? ci : {success:true};
            return {ok:true, status:200, json: async () => json, text: async () => JSON.stringify(json)};
        };
        navigator.sendBeacon = (u, d) => { window.__net.push({url:String(u), method:'BEACON', size: d && d.size || 0}); return true; };
    }''', [prices, terms, cases])
    for f in styles:
        page.evaluate('css=>{const node=document.createElement("style");node.textContent=css;document.head.append(node);}', (root / f).read_text())
    if theme:
        page.evaluate("t => { document.documentElement.dataset.theme = t; }", theme)
    for script in scripts:
        page.add_script_tag(content=(root / script).read_text())
    if lang:
        page.evaluate("l => window.DrukulatorI18n.setLanguage(l)", lang)
    page.wait_for_selector('.home-conversion-hero' if not cart else '#orderFileSection', timeout=10000, state='attached')
    return page, errors

def upload(page, name):
    page.set_input_files('[data-fc-input]', str(fx / name))
    page.wait_for_selector('[data-fc-result]:not([hidden]) .d24fc-verdict', timeout=15000)

def uploads_to_server(page):
    return [n for n in page.evaluate('window.__net') if n['method'] in ('POST', 'BEACON') and 'analytics' not in n['url']]

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, executable_path='/usr/bin/chromium', args=['--no-sandbox', '--disable-dev-shm-usage'])

    # ---------- komputer ----------
    page, errors = open_page(browser)
    check(nav_has_item, 'w menu index.html jest pozycja „Sprawdź plik”')
    check(page.locator('#siteNavigation [data-open-file-checker]').count() == 1, 'menu: przycisk „Sprawdź plik”')
    check(page.locator('.home-file-check').count() == 1, 'strona główna: sekcja „Masz gotowy plik do druku?”')
    popular_box = page.locator('.home-popular').bounding_box(); check_box = page.locator('.home-file-check').bounding_box(); all_box = page.locator('.home-all-products').bounding_box()
    check(popular_box['y'] < check_box['y'] < all_box['y'], 'sekcja jest po popularnych produktach, a przed pełną listą')
    check(page.locator('dialog.d24fc-dialog[open]').count() == 0, 'okno jest zamknięte po załadowaniu')
    page.locator('.home-file-check [data-open-file-checker]').click()
    page.wait_for_selector('dialog.d24fc-dialog[open]')
    check('Sprawdź plik przed drukiem' in page.locator('#d24fcTitle').inner_text(), 'tytuł okna po polsku')
    check('nigdzie nie jest wysyłany' in page.locator('.d24fc-privacy').inner_text(), 'informacja o prywatności widoczna')
    check(page.locator('[data-fc-result]').is_hidden(), 'raport ukryty przed wczytaniem pliku')
    check(page.locator('[data-fc-format] option').count() == 13, 'lista formatów: 13 pozycji')
    check(page.locator('[data-fc-custom]').is_hidden(), 'pola własnego formatu ukryte')
    page.select_option('[data-fc-format]', 'custom'); check(page.locator('[data-fc-custom]').is_visible(), 'własny format pokazuje pola wymiarów')
    page.select_option('[data-fc-format]', 'auto')
    page.screenshot(path=str(SHOTS / 'okno-puste.png'))

    # dobry plik: A5 ze spadem
    upload(page, 'Ulotka_FirmaXYZ_A5_CMYK.pdf')
    verdict = page.locator('.d24fc-verdict')
    check('d24fc-verdict--ok' in verdict.get_attribute('class') or 'd24fc-verdict--warn' in verdict.get_attribute('class'), 'dobry plik: werdykt ok/warn')
    check('Ulotka_FirmaXYZ_A5_CMYK.pdf' in verdict.inner_text(), 'werdykt pokazuje nazwę pliku')
    check(page.locator('.d24fc-group').count() == 6, f'raport ma 6 grup ({page.locator(".d24fc-group").count()})')
    check(page.locator('.d24fc-item--fail').count() == 0, 'dobry plik nie ma pozycji do poprawy')
    check(page.locator('.d24fc-item--manual').count() >= 2, 'są pozycje „sprawdź ręcznie”')
    check('Spady' in page.locator('.d24fc-group').first.inner_text(), 'pierwsza grupa to format i spady')
    page.screenshot(path=str(SHOTS / 'wynik-dobry.png'))
    # zmiana formatu na A4 → rozmiar nie pasuje
    page.select_option('[data-fc-format]', 'a4')
    check(page.locator('.d24fc-verdict--fail').count() == 1, 'po wyborze A4 plik A5 dostaje werdykt „do poprawy”')
    check('różni się od wybranego' in page.locator('.d24fc-item--fail').first.inner_text(), 'komunikat o różnicy formatu')
    page.select_option('[data-fc-format]', 'a5')
    check(page.locator('.d24fc-item--fail').count() == 0, 'po powrocie do A5 znów bez błędów')
    # własny format
    page.select_option('[data-fc-format]', 'custom'); page.fill('[data-fc-w]', '148'); page.fill('[data-fc-h]', '210')
    check(page.locator('.d24fc-item--fail').count() == 0, 'własny format 148×210 pasuje do pliku')
    page.fill('[data-fc-w]', '100'); page.fill('[data-fc-h]', '100')
    check(page.locator('.d24fc-item--fail').count() >= 1, 'własny format 100×100 nie pasuje')
    page.select_option('[data-fc-format]', 'auto')

    # zły plik: RGB, nieosadzony font, mały tekst, polska nazwa
    upload(page, 'Moja ulotka żółć.pdf')
    check(page.locator('.d24fc-verdict--fail').count() == 1, 'zły plik: werdykt „wymaga poprawek”')
    text = page.locator('[data-fc-result]').inner_text()
    for needle in ('RGB', 'Fonty nie są osadzone', 'Drobny tekst', 'Nazwę pliku warto poprawić', 'Moja_ulotka_zolc.pdf', 'Brak spadów'):
        check(needle in text, f'zły plik: w raporcie jest „{needle}”')
    check(page.locator('.d24fc-item--fail').count() >= 1 and page.locator('.d24fc-item--warn').count() >= 2, 'zły plik: są błędy i ostrzeżenia')
    page.screenshot(path=str(SHOTS / 'wynik-zly.png'))
    # rodzaj druku: duży format łagodzi ocenę rozdzielczości
    small_dpi = page.locator('.d24fc-item', has_text='Rozdzielczość obrazów').first.get_attribute('class')
    page.check('input[name="d24fcKind"][value="large"]')
    large_dpi = page.locator('.d24fc-item', has_text='Rozdzielczość obrazów').first.get_attribute('class')
    check('--warn' in small_dpi and '--ok' in large_dpi, f'duży format: 152 ppi przestaje być ostrzeżeniem ({small_dpi} → {large_dpi})')
    page.check('input[name="d24fcKind"][value="small"]')

    # kopiowanie raportu
    page.click('[data-fc-copy]')
    page.wait_for_function('window.__copied !== null')
    copied = page.evaluate('window.__copied')
    check('Moja ulotka żółć.pdf' in copied and '[Do poprawy]' in copied and '2. Kolory' in copied, 'skopiowany raport zawiera nazwę pliku, statusy i grupy')
    check(page.locator('[data-fc-copied]').is_visible(), 'widać potwierdzenie „Skopiowano”')

    # JPG
    upload(page, 'photo_600x400.jpg')
    page.select_option('[data-fc-format]', 'a5')
    check('JPEG' in page.locator('[data-fc-result]').inner_text(), 'JPG: raport wspomina o JPEG')
    check(page.locator('.d24fc-item--fail', has_text='rozdzielczość').count() >= 1, 'JPG 600×400 na A5: za niska rozdzielczość')
    check(page.locator('.d24fc-item--manual', has_text='Spady').count() == 1, 'JPG: spady do sprawdzenia ręcznie')
    page.select_option('[data-fc-format]', 'auto')
    # plik zaszyfrowany i nieobsługiwany
    upload(page, 'zaszyfrowany.pdf')
    check('hasłem' in page.locator('[data-fc-result]').inner_text(), 'PDF z hasłem: czytelny komunikat')
    upload(page, 'projekt.docx')
    check(page.locator('.d24fc-verdict--info').count() == 1 and 'nie sprawdzimy' in page.locator('[data-fc-result]').inner_text(), 'DOCX: komunikat „nie sprawdzimy automatycznie”')
    check(uploads_to_server(page) == [], f'nic nie poszło na serwer podczas sprawdzania plików ({uploads_to_server(page)})')

    # przeciągnij i upuść
    page.evaluate('''async () => {
        const dt = new DataTransfer();
        const bytes = Uint8Array.from(atob('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=='), c => c.charCodeAt(0));
        dt.items.add(new File([bytes], 'piksel.png', {type: 'image/png'}));
        document.querySelector('[data-fc-drop]').dispatchEvent(new DragEvent('drop', {dataTransfer: dt, bubbles: true, cancelable: true}));
    }''')
    page.wait_for_function("document.querySelector('.d24fc-verdict small') && document.querySelector('.d24fc-verdict small').textContent.includes('piksel.png')")
    check('PNG' in page.locator('[data-fc-result]').inner_text(), 'upuszczenie pliku PNG działa')
    # zamknięcie
    page.keyboard.press('Escape'); check(page.locator('dialog.d24fc-dialog[open]').count() == 0, 'Escape zamyka okno')
    page.locator('#siteNavigation [data-open-file-checker]').click()
    check(page.locator('dialog.d24fc-dialog[open]').count() == 1, 'menu: „Sprawdź plik” otwiera okno')
    page.click('[data-fc-close]'); check(page.locator('dialog.d24fc-dialog[open]').count() == 0, 'przycisk ✕ zamyka okno')
    check(not errors, f'komputer: błędy JS {errors}')
    page.close()

    # ---------- menu na różnych szerokościach ----------
    for width in (1021, 1100, 1180, 1240, 1440):
        page, errors = open_page(browser, width=width)
        page.add_style_tag(content='.druk24-site-logo img{width:188px;height:52px;display:block}')   # logo ma w prawdziwym serwisie 188 px
        r = page.evaluate("""() => { const nav = document.querySelector('#siteNavigation'); const visible = [...nav.children].filter(e => e.getBoundingClientRect().width > 0); const last = visible[visible.length - 1].getBoundingClientRect(); const inner = document.querySelector('.druk24-site-header__inner').getBoundingClientRect(); const item = document.querySelector('.d24-nav-checker'); return {over: Math.round(last.right - inner.right), itemShown: item.getBoundingClientRect().width > 0}; }""")
        check(r['over'] <= 8, f'menu {width}px: nawigacja mieści się w nagłówku (nadmiar {r["over"]} px)')
        check(r['itemShown'] == (width >= 1240), f'menu {width}px: „Sprawdź plik” {"widoczne" if width >= 1240 else "ukryte (brak miejsca)"} w menu poziomym')
        page.close()
    page, errors = open_page(browser, width=900)
    page.click('#menuToggle, .druk24-site-menu-toggle')
    check(page.locator('.d24-nav-checker').is_visible(), 'menu mobilne (hamburger): „Sprawdź plik” widoczne')
    page.locator('.d24-nav-checker').click()
    check(page.locator('dialog.d24fc-dialog[open]').count() == 1, 'menu mobilne: „Sprawdź plik” otwiera okno')
    check(page.evaluate("!document.querySelector('#siteNavigation').classList.contains('is-open')"), 'menu mobilne zamyka się po wybraniu „Sprawdź plik”')
    page.close()

    # ---------- angielski ----------
    page, errors = open_page(browser, lang='en')
    check('Have a print-ready file?' in page.locator('.home-file-check').inner_text(), 'EN: sekcja na stronie głównej przetłumaczona')
    check(page.locator('#siteNavigation [data-open-file-checker]').inner_text().strip() == 'Check your file', 'EN: pozycja menu')
    page.locator('.home-file-check [data-open-file-checker]').click()
    check('Check your file before printing' in page.locator('#d24fcTitle').inner_text(), 'EN: tytuł okna')
    upload(page, 'Moja ulotka żółć.pdf')
    text = page.locator('[data-fc-result]').inner_text()
    check('Fonts are not embedded' in text and 'colours' in text.lower() and 'The file needs fixes' in text, 'EN: raport po angielsku')
    check('Fonty nie są' not in text, 'EN: brak polskich fraz w raporcie')
    check(not errors, f'EN: błędy JS {errors}')
    page.close()

    # ---------- telefon, jasny i ciemny motyw ----------
    for theme in ('light', 'dark'):
        page, errors = open_page(browser, width=375, theme=theme)
        # (nagłówek bez załadowanego logo ma w tym zestawie testowym 391 px także bez zmian z 0.26.59 — sprawdzamy treść strony)
        check(page.evaluate("[...document.querySelectorAll('#content *')].every(el => el.getBoundingClientRect().right <= window.innerWidth + 1)"), f'telefon/{theme}: treść strony głównej bez poziomego przewijania')
        btn = page.locator('.home-file-check__button').bounding_box()
        check(btn and btn['width'] > 280, f'telefon/{theme}: przycisk na całą szerokość ({btn})')
        page.locator('.home-file-check').scroll_into_view_if_needed()
        page.screenshot(path=str(SHOTS / f'telefon-{theme}-sekcja.png'))
        page.locator('.home-file-check [data-open-file-checker]').click()
        dlg = page.locator('dialog.d24fc-dialog').bounding_box()
        check(dlg['width'] >= 370 and dlg['height'] >= 880, f'telefon/{theme}: okno na cały ekran ({dlg})')
        upload(page, 'Moja ulotka żółć.pdf')
        check(page.evaluate("document.querySelector('.d24fc-body').scrollWidth <= document.querySelector('.d24fc-body').clientWidth + 1"), f'telefon/{theme}: wynik bez poziomego przewijania')
        page.screenshot(path=str(SHOTS / f'telefon-{theme}-wynik.png'))
        page.evaluate("document.querySelector('.d24fc-body').scrollTo(0, 9999)")
        page.screenshot(path=str(SHOTS / f'telefon-{theme}-wynik-dol.png'))
        check(not errors, f'telefon/{theme}: błędy JS {errors}')
        page.close()
    page, errors = open_page(browser, theme='dark')
    page.locator('.home-file-check').scroll_into_view_if_needed()
    page.screenshot(path=str(SHOTS / 'komputer-ciemny-sekcja.png'))
    page.locator('.home-file-check [data-open-file-checker]').click()
    upload(page, 'Moja ulotka żółć.pdf')
    page.screenshot(path=str(SHOTS / 'komputer-ciemny-wynik.png'))
    page.close()

    # ---------- koszyk ----------
    page, errors = open_page(browser, cart=True)
    link = page.locator('#orderFileSection [data-open-file-checker="cart"]')
    check(link.count() == 1, 'koszyk: link „Sprawdź plik przed wysłaniem” w kroku „Plik do druku”')
    link.click()
    check(page.locator('dialog.d24fc-dialog[open]').count() == 1, 'koszyk: link otwiera okno')
    check(page.locator('#orderFileSection').count() == 1 and page.locator('#sendOrder').count() == 1, 'koszyk: formularz zamówienia nadal na miejscu')
    page.click('[data-fc-close]')
    check(not errors, f'koszyk: błędy JS {errors}')
    page.close()
    browser.close()

print(f'{checks} sprawdzeń, {len(fails)} błędów; zrzuty: {SHOTS}')
raise SystemExit(1 if fails else 0)
