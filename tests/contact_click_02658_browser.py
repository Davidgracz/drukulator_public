"""0.26.58: kliknięcia w numer telefonu i adres e-mail są zgłaszane do analityki (zdarzenie contact_click, tylko rodzaj bez numeru i adresu), inne linki nie."""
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


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, executable_path='/usr/bin/chromium', args=['--no-sandbox', '--disable-dev-shm-usage'])
    for width in (1440, 375):
        page, errors = open_home(browser, width=width)
        page.evaluate("""() => {
            window.__events = [];
            const grab = (body) => { try { window.__events.push(JSON.parse(body)); } catch (e) { window.__events.push({raw: String(body)}); } };
            navigator.sendBeacon = (url, data) => { if (String(url).includes('analytics-track.php')) { data.text().then(grab); return true; } return true; };
            const prevFetch = window.fetch;
            window.fetch = async (u, o) => { if (String(u).includes('analytics-track.php')) { grab(o && o.body); return {ok: true, status: 200, json: async () => ({success: true})}; } return prevFetch(u, o); };
            window.addEventListener('click', e => { const a = e.target.closest && e.target.closest('a'); if (a && /^(tel|mailto):/i.test(a.getAttribute('href') || '')) e.preventDefault(); }, true);
        }""")
        def events():
            page.wait_for_timeout(250)
            return [e for e in page.evaluate('window.__events') if e.get('event') == 'contact_click']
        tel = page.locator('a[href^="tel:"]:visible').first
        mail = page.locator('a[href^="mailto:"]:visible').first
        check(tel.count() == 1 and mail.count() == 1, f'{width}px: na stronie głównej widać link do telefonu i do e-maila')
        tel.click()
        ev = events()
        check(len(ev) == 1 and ev[0]['data']['kind'] == 'phone', f'{width}px: kliknięcie telefonu → contact_click/phone ({ev})')
        check(ev and ev[0]['data'].get('device') in ('mobile', 'desktop', 'tablet', ''), f'{width}px: zdarzenie niesie klasę urządzenia ({ev and ev[0]["data"]})')
        raw = json.dumps(ev)
        check('831' not in raw and 'tel:' not in raw, f'{width}px: w zdarzeniu nie ma numeru telefonu')
        mail.click()
        ev = events()
        check(len(ev) == 2 and ev[1]['data']['kind'] == 'email', f'{width}px: kliknięcie e-maila → contact_click/email')
        check('@' not in json.dumps(ev), f'{width}px: w zdarzeniu nie ma adresu e-mail')
        before = len(ev)
        page.locator('.home-popular a, .home-popular button').first.click(force=True)
        check(len(events()) == before, f'{width}px: zwykłe kliknięcie nie wysyła contact_click')
        check(not errors, f'{width}px: błędy JS: {errors}')
        page.close()
    browser.close()
print(f'{checks} sprawdzeń, {len(fails)} błędów')
raise SystemExit(1 if fails else 0)
