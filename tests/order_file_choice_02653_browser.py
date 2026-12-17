"""0.26.53/54: koszyk — wybór „Dodaj plik teraz” / „Zamów teraz, pliki doślesz później” (uproszczony w 0.26.54: bez niebieskiego baneru
i bez ramki „Jak dosłać plik?”). Sprawdza treści, przełączanie, zapamiętanie wyboru, to, co jedzie do serwera (bez plików przy „później”),
znikanie załączników po wysłaniu, wersję angielską i telefon."""
import json
import os
import re
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
SHOTS = Path(os.environ.get('FILECHOICE_SHOTS') or tempfile.mkdtemp(prefix='d24-filechoice-'))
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
fails = []
checks = 0
def check(cond, label):
    global checks
    checks += 1
    if not cond:
        fails.append(label); print('FAIL', label, flush=True)

pdf = SHOTS / 'projekt.pdf'
pdf.write_bytes(b'%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF')

def open_cart(browser, width=1440, stored_order=None):
    page = browser.new_page(viewport={'width': width, 'height': 1000}, locale='pl-PL')
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.set_content(html, wait_until='domcontentloaded')
    page.evaluate('''([order]) => {
        const mem = new Map();
        mem.set('drukulator_cart', JSON.stringify([{id:101, title:'Wizytówki', description:'100 sztuk', price:120, details:[]}]));
        if (order) mem.set('drukulator_order', JSON.stringify(order));
        const storage = {getItem:k => mem.get(k) ?? null, setItem:(k,v) => mem.set(k,String(v)), removeItem:k => mem.delete(k), clear:() => mem.clear()};
        Object.defineProperty(window, 'localStorage', {configurable:true, value:storage});
        Object.defineProperty(window, 'sessionStorage', {configurable:true, value:storage});
    }''', [stored_order])
    page.evaluate('''([pr, tr, ci]) => {
        window.__calls = [];
        window.fetch = async (u, opts) => {
            const url = String(u);
            window.__calls.push({url, body: opts && typeof opts.body === 'string' ? opts.body : ''});
            const json = url.includes('prices.json') ? pr : url.includes('search-terms.json') ? tr : url.includes('case-items.json') ? ci
                : url.includes('send-order.php') ? {success:true, orderId:'D24-TEST-1', confirmationSent:true} : {success:true};
            return {ok:true, status:200, json: async () => json, text: async () => JSON.stringify(json)};
        };
    }''', [prices, terms, cases])
    for f in styles:
        page.evaluate('css=>{const node=document.createElement("style");node.textContent=css;document.head.append(node);}', (root / f).read_text())
    for script in scripts:
        page.add_script_tag(content=(root / script).read_text())
    page.wait_for_selector('#orderFileSection', timeout=10000)
    return page, errors

def fill_and_send(page):
    page.fill('#orderName', 'Jan Test'); page.fill('#orderEmail', 'jan@example.com')
    page.check('#orderPrivacy')
    page.click('#sendOrder')

def calls(page, needle):
    return [c for c in page.evaluate('window.__calls') if needle in c['url']]

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, executable_path='/usr/bin/chromium', args=['--no-sandbox', '--disable-dev-shm-usage'])

    # ---------- komputer: treści i przełączanie ----------
    page, errors = open_cart(browser)
    check(page.locator('.d24-verify-note').count() == 0 and 'Bezpłatnie sprawdzimy Twój plik przed drukiem' not in page.locator('#orderFileSection').inner_text(), 'brak niebieskiego baneru o bezpłatnej weryfikacji w kroku 2')
    check(page.locator('#orderFileLater').count() == 0 and 'Jak dosłać plik' not in page.locator('#orderFileSection').inner_text(), 'brak ramki „Jak dosłać plik?”')
    hint = page.locator('.d24-cart-file-hint')
    check(hint.is_visible() and 'Nie musisz dodawać pliku teraz' in hint.inner_text() and 'bezpłatnie sprawdzimy przed drukiem' in hint.inner_text(), 'podpowiedź w podsumowaniu koszyka')
    check('Plik nie jest potrzebny do złożenia zamówienia' in page.locator('#orderFileSection .order-section__title').inner_text(), 'nagłówek kroku: plik nie jest potrzebny do złożenia zamówienia')
    steps = [' '.join(x.split()) for x in page.locator('.d24-checkout-steps span').all_inner_texts()]
    check(steps == ['1 Kontakt i dostawa', '2 Plik do druku (teraz lub później)', '3 Wyślij zamówienie'], f'kroki: {steps}')
    check('każdy plik bezpłatnie sprawdzimy przed drukiem' in page.locator('.cart-order-zone__intro p').inner_text(), 'wstęp do ostatniego kroku')
    radios = page.locator('input[name="orderFileMode"]')
    check(radios.count() == 2 and page.locator('input[name="orderFileMode"]:checked').get_attribute('value') == 'now', 'dwa wybory, domyślnie „Dodaj plik teraz”')
    labels = [' '.join(x.split()) for x in page.locator('.d24-file-mode__body strong').all_inner_texts()]
    check(labels == ['Dodaj plik teraz', 'Zamów teraz, pliki doślesz później'], f'etykiety: {labels}')
    check(page.locator('#orderFileNow').is_visible() and page.locator('#orderFileUnsent').is_hidden(), 'domyślnie widać pole na pliki, bez ostrzeżenia')
    page.locator('#orderFileSection').screenshot(path=str(SHOTS / 'koszyk-plik-teraz.png'))

    page.click('.d24-file-mode:has(input[value="later"])')
    check(page.locator('#orderFileNow').is_hidden() and page.locator('#orderFileUnsent').is_hidden(), 'po wyborze „doślesz później” znika pole na pliki i nie pojawia się żadna ramka z instrukcją')
    check('Odpowiedz na ten e-mail' not in page.locator('#orderFileSection').inner_text(), 'przy „później” w koszyku nie ma instrukcji dosyłania pliku')
    check('Plik do druku: dośle później.' in page.input_value('#orderText') and 'sposobu przekazania plików' not in page.input_value('#orderText'), 'tekst zapytania do skopiowania mówi o pliku „później”')
    check(page.locator('.d24-file-mode.is-selected').count() == 1 and 'pliki doślesz później' in page.locator('.d24-file-mode.is-selected').inner_text(), 'zaznaczona karta wyboru')
    check(json.loads(page.evaluate("localStorage.getItem('drukulator_order')")).get('fileMode') == 'later', 'wybór zapisany w przeglądarce')
    page.locator('#orderFileSection').screenshot(path=str(SHOTS / 'koszyk-plik-pozniej.png'))

    # wybór „później” przy dodanym pliku: ostrzeżenie, plik nie jedzie
    page.click('.d24-file-mode:has(input[value="now"])')
    page.set_input_files('#orderFiles', str(pdf))
    page.wait_for_selector('.d24-file-card')
    check('Załączniki:' in page.input_value('#orderText') and 'projekt.pdf' in page.input_value('#orderText'), 'przy „teraz” plik jest w tekście zapytania')
    page.click('.d24-file-mode:has(input[value="later"])')
    check(page.locator('#orderFileUnsent').is_visible() and 'Dodaj plik teraz' in page.locator('#orderFileUnsent').inner_text(), 'przy „później” i dodanym pliku jest ostrzeżenie, że plik nie pojedzie')
    check('Załączniki:' not in page.input_value('#orderText'), 'przy „później” plik nie trafia do tekstu zapytania')
    fill_and_send(page)
    page.wait_for_selector('.order-success-card')
    check(len(calls(page, 'upload-files.php')) == 0, 'przy „później” nic nie jest wysyłane do upload-files.php')
    sent = calls(page, 'send-order.php')
    check(len(sent) == 1 and 'uploadToken' not in json.loads(sent[0]['body']), 'zamówienie wychodzi bez uploadToken')
    check('Plik prześlij później' in page.locator('.order-success-card').inner_text() and 'bezpłatnie sprawdzimy' in page.locator('.order-success-card').inner_text().lower(), 'potwierdzenie na stronie: plik prześlij później, sprawdzimy bezpłatnie')
    check(page.locator('#orderFileSection').evaluate('el => el.classList.contains("is-file-sent")') and page.locator('.d24-file-modes').is_hidden() and page.locator('#orderFileNow').is_hidden() and page.locator('#orderFileUnsent').is_hidden(), 'po wysłaniu znika wybór pliku i dodawanie załączników')
    check(not errors, f'błędy JS: {errors}')
    page.close()

    # ---------- „teraz”, ale bez pliku => zamówienie „doślę później” ----------
    page, errors = open_cart(browser)
    fill_and_send(page)
    page.wait_for_selector('.order-success-card')
    check(page.locator('input[name="orderFileMode"]:checked').get_attribute('value') == 'later', '„teraz” bez pliku przełącza się na „doślę później”')
    check('Plik prześlij później' in page.locator('.order-success-card').inner_text(), 'potwierdzenie mówi, jak dosłać plik')
    check(len(calls(page, 'upload-files.php')) == 0, 'bez pliku nie ma wysyłki plików')
    check(not errors, f'błędy JS: {errors}')
    page.close()

    # ---------- „teraz” z plikiem => plik jedzie ----------
    page, errors = open_cart(browser)
    page.set_input_files('#orderFiles', str(pdf))
    page.wait_for_selector('.d24-file-card')
    fill_and_send(page)
    page.wait_for_function("window.__calls.some(c => c.url.includes('upload-files.php'))")
    check(len(calls(page, 'upload-files.php')) >= 1, 'przy „teraz” z plikiem zaczyna się wysyłka pliku')
    page.close()

    # ---------- zapamiętany wybór po odświeżeniu koszyka ----------
    page, errors = open_cart(browser, stored_order={'name': '', 'email': '', 'phone': '', 'pickup': 'Odbiór osobisty', 'notes': '', 'fileMode': 'later'})
    check(page.locator('input[name="orderFileMode"]:checked').get_attribute('value') == 'later' and page.locator('#orderFileNow').is_hidden(), 'zapamiętane „doślę później” przy ponownym otwarciu koszyka')
    page.close()
    page, errors = open_cart(browser, stored_order={'name': '', 'email': '', 'phone': '', 'pickup': 'Odbiór osobisty', 'notes': ''})
    check(page.locator('input[name="orderFileMode"]:checked').get_attribute('value') == 'now', 'stary zapis bez wyboru = „Dodaj plik teraz”')
    page.close()

    # ---------- angielski ----------
    page, errors = open_cart(browser)
    page.evaluate("window.DrukulatorI18n.setLanguage('en')")
    page.wait_for_timeout(300)
    en = page.locator('#orderFileSection').inner_text()
    for needle in ('Add the file now', 'Order now, send the files later', 'We will check it for free before printing', 'You will email the file after placing the order'):
        check(needle in en, f'EN: {needle}')
    page.click('.d24-file-mode:has(input[value="later"])'); page.wait_for_timeout(200)
    page.set_input_files('#orderFiles', str(pdf)) if page.locator('#orderFileNow').is_visible() else None
    check('Print file (now or later)' in page.locator('.d24-checkout-steps').inner_text() and 'check every file for free' in page.locator('.d24-cart-file-hint').inner_text(), 'EN: kroki i podpowiedź w koszyku')
    page.close()

    # ---------- telefon i tryb ciemny ----------
    page, errors = open_cart(browser, width=375)
    check(page.evaluate('document.documentElement.scrollWidth') <= 376, 'telefon: brak poziomego przewijania')
    page.locator('#orderFileSection').scroll_into_view_if_needed()
    cols = page.evaluate("getComputedStyle(document.querySelector('.d24-file-modes')).gridTemplateColumns.split(' ').length")
    check(cols == 1, f'telefon: wybory jeden pod drugim ({cols})')
    page.locator('#orderFileSection').screenshot(path=str(SHOTS / 'koszyk-plik-telefon.png'))
    page.click('.d24-file-mode:has(input[value="later"])')
    check(page.evaluate('document.documentElement.scrollWidth') <= 376, 'telefon: brak poziomego przewijania po wyborze „później”')
    page.evaluate("document.documentElement.dataset.theme='dark'")
    page.locator('#orderFileSection').screenshot(path=str(SHOTS / 'koszyk-plik-telefon-ciemny.png'))
    check(not errors, f'błędy JS: {errors}')
    page.close()
    browser.close()

print(f'{checks} sprawdzeń, {len(fails)} błędów')
raise SystemExit(1 if fails else 0)
