"""Panel pracowniczy (staff-panel.php): usuwanie zleceń (0.26.45v). Prawdziwy staff-api.php i Produkcja na atrapie WordPressa (SQLite),
prawdziwy skrypt panelu w przeglądarce (z samego staff-panel.php wycięto tylko znaczniki PHP).
Sprawdza: akcje order_purge i order_purge_many (uprawnienia, usunięcie z tabel i z dysku, odświeżona lista w odpowiedzi),
sekcję „Usuń zlecenie” w karcie (dwa kliknięcia, tylko z pełnym dostępem), tryb „Zaznacz kilka zleceń” (zaznaczanie, licznik, „Zaznacz
widoczne”, „Odznacz”, dwa kliknięcia, koniec trybu) i brak tych opcji bez uprawnienia.
Użycie: python3 tests/staff_panel_usuwanie_e2e.py"""
import json
import re
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wizualki_e2e as w  # noqa: E402

check = w.check
root = Path(__file__).resolve().parents[1]
USER = "array('id'=>7,'username'=>'dawid','display_name'=>'Dawid Gracz','permissions'=>array('proofs_manage','orders_view','orders_production'),'is_admin'=>false)"

_build = w.build_tree


def build_tree():
    _build()
    target = w.site / 'drukulator'
    for name in ('staff-api.php', 'monitoring-lib.php', 'alerting-lib.php', 'analytics-v2-lib.php', 'upload-staging-lib.php', 'promo-lib.php'):
        shutil.copy(root / name, target / name)
    src = (root / 'staff-panel.php').read_text(encoding='utf-8')
    html = src[src.index('?><!doctype html>') + 2:]

    def php(m):
        return '{"display_name":"Dawid Gracz","is_admin":false}' if 'wp_json_encode' in m.group(0) else ''
    html = re.sub(r'<\?php.*?\?>', php, html, flags=re.S)
    assert '<?php' not in html
    (target / 'panel.html').write_text(html, encoding='utf-8')


w.build_tree = build_tree


def make(names):
    code = ("d24_jobs_install(); $u = " + USER + "; $out = array();"
            "foreach (" + 'array(' + ','.join(json.dumps(n) for n in names) + ')' + " as $n) {"
            " $r = d24_jobs_create(array('customer_name' => $n, 'items' => array(array('title' => 'Zlecenie ' . $n, 'price' => '50', 'qty' => 1)), 'total' => '50'), $u); $out[] = $r[3]['order_id']; }"
            "echo json_encode($out);")
    return json.loads(w.php_cli(code))


def exists(order_id):
    return w.db().execute('SELECT COUNT(*) FROM wp_drukulator_orders WHERE order_id=?', (order_id,)).fetchone()[0] == 1


def leftovers(order_id):
    n = 0
    for t in ('wp_drukulator_orders', 'wp_drukulator_jobs', 'wp_drukulator_job_files', 'wp_drukulator_job_log', 'wp_drukulator_job_numbers', 'wp_drukulator_production_events'):
        n += w.db().execute(f'SELECT COUNT(*) FROM {t} WHERE order_id=?', (order_id,)).fetchone()[0]
    return n


def run(base):
    api = base + '/drukulator/staff-api.php'
    alfa, beta, gamma, delta = make(['Alfa', 'Beta', 'Gamma', 'Delta'])
    folder = w.stub / 'files' / alfa
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'p.bin').write_bytes(b'x')
    w.php_cli("d24_jobs_register_file(" + json.dumps(alfa) + ", 'p.bin', 'p.pdf', 1, 'klient', 'test');")
    check(leftovers(alfa) >= 4, 'zlecenie próbne ma dane w tabelach')

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        full = browser.new_context(extra_http_headers={'Cookie': 'staff=full'}, viewport={'width': 1400, 'height': 900})
        view_only = browser.new_context(extra_http_headers={'Cookie': 'staff=noperm'}, viewport={'width': 1400, 'height': 900})
        anon = browser.new_context(extra_http_headers={'Cookie': 'staff=off'})

        def post(ctx, body):
            r = ctx.request.post(api, data=json.dumps(dict(body, csrf='tok-test')), headers={'Content-Type': 'application/json'})
            try:
                return r.status, r.json()
            except Exception:
                return r.status, {'raw': r.text()[:300]}

        # --- API ---
        status, body = post(full, {'action': 'bootstrap_x'})
        check(status in (400, 404, 200), f'API odpowiada: {status}')
        status, body = post(view_only, {'action': 'order_purge', 'order_id': alfa})
        check(status == 403 and exists(alfa), f'bez pełnego dostępu nie usuwa: {status} {body}')
        status, body = post(view_only, {'action': 'order_purge_many', 'order_ids': [alfa]})
        check(status == 403 and exists(alfa), f'bez pełnego dostępu nie usuwa wielu: {status}')
        status, body = post(anon, {'action': 'order_purge', 'order_id': alfa})
        check(status == 401 and exists(alfa), f'niezalogowany nie usuwa: {status}')
        r = full.request.post(api, data=json.dumps({'action': 'order_purge', 'order_id': alfa, 'csrf': 'zly'}), headers={'Content-Type': 'application/json'})
        check(r.status == 403 and exists(alfa), f'zły token CSRF: {r.status}')
        status, body = post(full, {'action': 'order_purge', 'order_id': 'D24-NIE-MA'})
        check(status == 404, f'nieznane zlecenie: {status}')
        status, body = post(full, {'action': 'order_purge', 'order_id': ''})
        check(status == 400, f'puste id: {status}')
        status, body = post(full, {'action': 'order_purge', 'order_id': alfa})
        check(status == 200 and body.get('success') and 'usunięte na stałe' in body['message'], f'usunięcie jednego: {status} {body}')
        check(leftovers(alfa) == 0 and not (folder / 'p.bin').exists(), 'po zleceniu nie ma śladu w tabelach ani pliku na dysku')
        check(alfa not in [o['order_id'] for o in body['orders']] and beta in [o['order_id'] for o in body['orders']] and 'production_summary' in body,
              'odpowiedź ma świeżą listę zleceń bez usuniętego')
        status, body = post(full, {'action': 'order_purge_many', 'order_ids': [beta, gamma, 'D24-NIE-MA']})
        check(status == 200 and 'Usunięto na stałe 2 zlecenia' in body['message'] and exists(delta) and not exists(beta) and not exists(gamma), f'usunięcie dwóch: {status} {body.get("message")}')
        status, body = post(full, {'action': 'order_purge_many', 'order_ids': []})
        check(status == 400, f'pusta lista: {status}')

        # --- panel: karta zlecenia ---
        ids = make(['Epsilon', 'Zeta', 'Eta', 'Teta'])
        eps, zeta, eta, teta = ids
        page = full.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + '/drukulator/panel.html')
        page.wait_for_selector('#orderList .order-row')
        check(page.locator('#pickTop').is_visible(), 'pełny dostęp widzi „Zaznacz kilka zleceń”')
        page.click(f'[data-order="{eps}"]')
        page.wait_for_selector('#purgeOrder')
        check('Usuń zlecenie' in page.inner_text('#orderDetail .danger-zone'), 'karta zlecenia ma sekcję „Usuń zlecenie”')
        page.click('#purgeOrder')
        check('Na pewno' in page.inner_text('#purgeOrder') and exists(eps), 'pierwsze kliknięcie tylko pyta')
        page.screenshot(path=str(w.tmp / 'panel-usuwanie-karta.png'))
        page.click('#purgeOrder')
        page.wait_for_selector(f'[data-order="{eps}"]', state='detached')
        check(not exists(eps) and exists(zeta), 'zlecenie znika z bazy i z listy, inne zostaje')
        check('usunięte na stałe' in page.inner_text('#toast') and 'Wybierz zlecenie z listy' in page.inner_text('#orderDetail'), 'komunikat i pusta karta po usunięciu')

        # --- panel: zaznaczanie wielu ---
        page.click('#pickToggle')
        page.wait_for_selector('#pickBar:not([hidden])')
        check(page.locator('#pickTop').is_hidden() and page.locator('#orderList .order-check').count() == page.locator('#orderList .order-row').count() >= 3, 'tryb zaznaczania: pasek widoczny, pola przy zleceniach')
        check(page.locator('#pickDelete').is_disabled(), 'usuwanie wyłączone bez zaznaczenia')
        page.click(f'[data-order="{zeta}"]')
        page.click(f'[data-order="{eta}"]')
        check(page.inner_text('#pickCount') == 'Zaznaczono: 2' and page.locator('#orderDetail .danger-zone').count() == 0, 'kliknięcie zaznacza (licznik 2) i nie otwiera karty')
        page.click(f'[data-order="{eta}"]')
        check(page.inner_text('#pickCount') == 'Zaznaczono: 1', 'drugie kliknięcie odznacza')
        page.click('#pickAll')
        rows = page.locator('#orderList .order-row').count()
        check(page.inner_text('#pickCount') == f'Zaznaczono: {rows}' and page.locator('#orderList .order-row.picked').count() == rows, f'„Zaznacz widoczne” ({rows})')
        page.click('#pickNone')
        check(page.inner_text('#pickCount').startswith('Kliknij') and page.locator('#pickDelete').is_disabled(), '„Odznacz”')
        page.click(f'[data-order="{zeta}"]')
        page.click(f'[data-order="{teta}"]')
        page.click('#pickDelete')
        check('Na pewno usunąć 2' in page.inner_text('#pickDelete') and exists(zeta), 'pierwsze kliknięcie pyta')
        page.screenshot(path=str(w.tmp / 'panel-usuwanie-wiele.png'))
        page.click('#pickDelete')
        page.wait_for_selector(f'[data-order="{zeta}"]', state='detached')
        check(not exists(zeta) and not exists(teta) and exists(eta), 'usunięte dwa zaznaczone, niezaznaczone zostaje')
        check(page.locator('#pickBar').is_hidden() and page.locator('#pickTop').is_visible(), 'tryb zaznaczania kończy się po usunięciu')
        check('Usunięto na stałe 2 zlecenia' in page.inner_text('#toast'), 'komunikat: ' + page.inner_text('#toast'))
        # „Gotowe” wychodzi z trybu bez usuwania
        page.click('#pickToggle')
        page.click(f'[data-order="{eta}"]')
        page.click('#pickDone')
        check(page.locator('#pickBar').is_hidden() and exists(eta) and page.locator('#orderList .order-check').count() == 0, '„Gotowe” kończy tryb bez usuwania')
        page.close()

        # --- bez uprawnienia nic nie widać ---
        page = view_only.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + '/drukulator/panel.html')
        page.wait_for_selector('#orderList .order-row')
        page.click(f'[data-order="{eta}"]')
        page.wait_for_selector('#orderDetail h2')
        check(page.locator('#purgeOrder').count() == 0 and page.locator('#pickTop').is_hidden(), 'podgląd bez pełnego dostępu nie widzi opcji usuwania')
        page.close()
        check(not errors, 'błędy JS: ' + '; '.join(errors))
        browser.close()


if __name__ == '__main__':
    w.main(run)
