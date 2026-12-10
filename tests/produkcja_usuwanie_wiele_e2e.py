"""Produkcja: usuwanie wielu zleceń naraz (0.26.43v), na prawdziwym PHP z atrapą WordPressa (tests/wizualki_stub).
API: uprawnienia, pusta lista, nieznane id, podsumowanie. Tablica: tryb „Zaznacz i usuń zlecenia” (zaznaczanie bez otwierania karty,
licznik, „Zaznacz widoczne”, „Odznacz”, dwustopniowe potwierdzenie, zniknięcie kart, koniec trybu). Archiwum: pola wyboru, „Zaznacz
wszystkie”, usunięcie zaznaczonych, reszta zostaje. Użycie: python3 tests/produkcja_usuwanie_wiele_e2e.py"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wizualki_e2e as w  # noqa: E402

check = w.check

USER = "array('id'=>7,'username'=>'dawid','display_name'=>'Dawid Gracz','permissions'=>array('proofs_manage','orders_view','orders_production'),'is_admin'=>false)"


def exists(order_id):
    return w.db().execute('SELECT COUNT(*) FROM wp_drukulator_orders WHERE order_id=?', (order_id,)).fetchone()[0] == 1


def make(names):
    code = ("d24_jobs_install(); $u = " + USER + "; $out = array();"
            "foreach (" + json.dumps(names, ensure_ascii=False).replace('[', 'array(').replace(']', ')').replace(':', '=>') + " as $n) {"
            " $r = d24_jobs_create(array('customer_name' => $n, 'items' => array(array('title' => 'Zlecenie ' . $n, 'price' => '50', 'qty' => 1)), 'total' => '50'), $u); $out[] = $r[3]['order_id']; }"
            "echo json_encode($out);")
    return json.loads(w.php_cli(code))


def run(base):
    api = base + '/drukulator/produkcja/api.php'
    ids = make(['Alfa', 'Beta', 'Gamma', 'Delta', 'Epsilon', 'Zeta', 'Eta'])
    alfa, beta, gamma, delta, eps, zeta, eta = ids
    folder = w.stub / 'files' / alfa
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'p.bin').write_bytes(b'x')
    w.php_cli("d24_jobs_register_file(" + json.dumps(alfa) + ", 'p.bin', 'p.pdf', 1, 'klient', 'test');")

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        full = browser.new_context(extra_http_headers={'Cookie': 'staff=full'}, viewport={'width': 1400, 'height': 1000})
        view_only = browser.new_context(extra_http_headers={'Cookie': 'staff=noperm'}, viewport={'width': 1400, 'height': 900})

        def post(ctx, body):
            body = dict(body, csrf='tok-test')
            r = ctx.request.post(api, data=json.dumps(body), headers={'Content-Type': 'application/json'})
            return r.status, r.json()

        # --- API ---
        status, body = post(view_only, {'action': 'purge_many', 'order_ids': [alfa]})
        check(status == 403 and exists(alfa), f'podgląd bez pełnego dostępu nie usuwa wielu: {status}')
        status, body = post(full, {'action': 'purge_many', 'order_ids': []})
        check(status == 400, f'pusta lista: {status}')
        status, body = post(full, {'action': 'purge_many'})
        check(status == 400, f'brak listy: {status}')
        status, body = post(full, {'action': 'purge_many', 'order_ids': ['D24-NIE-MA', 'D24-TEZ-NIE']})
        check(status == 404, f'same nieznane: {status}')
        status, body = post(full, {'action': 'purge_many', 'order_ids': [alfa, alfa, 'D24-NIE-MA', beta]})
        check(status == 200 and body['success'] and sorted(body['removed']) == sorted([alfa, beta]),
              f'usunięcie dwóch (z duplikatem i nieznanym): {status} {body}')
        check('Usunięto na stałe 2 zlecenia' in body['message'] and 'Już nie istniało: 1' in body['message'], 'komunikat: ' + body['message'])
        check(not exists(alfa) and not exists(beta) and exists(gamma), 'usunięte dwa, trzecie zostaje')
        check(not (folder / 'p.bin').exists(), 'plik usuniętego zlecenia zniknął z dysku')

        # --- tablica ---
        page = full.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + '/drukulator/produkcja/')
        page.wait_for_selector(f'.ticket[data-id="{gamma}"]')
        check(page.locator('#selbar').is_hidden(), 'pasek zaznaczania ukryty na starcie')
        check(page.locator('#selectBtn').is_visible(), 'przycisk „Zaznacz i usuń zlecenia” widoczny dla pełnego dostępu')
        page.click('#selectBtn')
        page.wait_for_selector('#selbar:not([hidden])')
        check(page.locator('.ticket .pick').count() >= 5, 'karty mają pola wyboru')
        check(page.locator('#selDelete').is_disabled(), 'usuwanie wyłączone, dopóki nic nie zaznaczono')
        page.click(f'.ticket[data-id="{gamma}"] .name')
        check(page.locator('#drawer').is_hidden(), 'kliknięcie karty w trybie zaznaczania nie otwiera szuflady')
        check(page.locator(f'.ticket[data-id="{gamma}"]').evaluate("e => e.classList.contains('picked')") and page.locator('#selCount').inner_text() == 'Zaznaczono: 1', 'karta zaznaczona, licznik 1')
        page.click(f'.ticket[data-id="{delta}"] .pick')
        check(page.locator('#selCount').inner_text() == 'Zaznaczono: 2', 'zaznaczenie polem wyboru: licznik 2')
        page.click(f'.ticket[data-id="{gamma}"] .pick')
        check(page.locator('#selCount').inner_text() == 'Zaznaczono: 1' and not page.locator(f'.ticket[data-id="{gamma}"] .pick').is_checked(), 'odznaczenie polem wyboru')
        page.click('#selAll')
        n_visible = page.locator('.ticket.picked').count()
        check(n_visible == page.locator('.ticket').count() and n_visible >= 5, f'„Zaznacz widoczne” zaznacza wszystkie karty na ekranie ({n_visible})')
        page.click('#selNone')
        check(page.locator('.ticket.picked').count() == 0 and page.locator('#selDelete').is_disabled(), '„Odznacz” czyści zaznaczenie')
        for oid in (gamma, delta, eps):
            page.click(f'.ticket[data-id="{oid}"] .name')
        page.click('#selDelete')
        check('Na pewno usunąć 3' in page.locator('#selDelete').inner_text() and exists(gamma), 'pierwsze kliknięcie tylko pyta')
        page.click(f'.ticket[data-id="{zeta}"] .name')
        check('Usuń zaznaczone' in page.locator('#selDelete').inner_text(), 'zmiana zaznaczenia cofa potwierdzenie')
        page.click(f'.ticket[data-id="{zeta}"] .name')
        page.screenshot(path=str(w.tmp / 'usuwanie-wiele-tablica.png'))
        page.click('#selDelete')
        page.click('#selDelete')
        page.wait_for_selector(f'.ticket[data-id="{gamma}"]', state='detached')
        page.wait_for_selector('.toast')
        check('Usunięto na stałe 3 zlecenia' in page.locator('.toast').first.inner_text(), 'komunikat: ' + page.locator('.toast').first.inner_text())
        check(not exists(gamma) and not exists(delta) and not exists(eps) and exists(zeta) and exists(eta), 'usunięte trzy, pozostałe zostają')
        check(page.locator('#selbar').is_hidden() and page.locator('.ticket .pick').count() == 0, 'tryb zaznaczania kończy się po usunięciu')
        check(page.locator(f'.ticket[data-id="{zeta}"]').count() == 1, 'niezaznaczone zlecenie zostaje na tablicy')
        # w zwykłym trybie karta znów się otwiera
        page.click(f'.ticket[data-id="{zeta}"] .name')
        page.wait_for_selector('#drawer:not([hidden])')
        page.click('#drawer [data-close]')
        page.close()

        # --- brak przycisku bez pełnego dostępu ---
        page = view_only.new_page()
        page.goto(base + '/drukulator/produkcja/')
        page.wait_for_selector(f'.ticket[data-id="{zeta}"]')
        check(page.locator('#selectBtn').is_hidden(), 'podgląd bez pełnego dostępu nie widzi „Zaznacz i usuń”')
        page.close()

        # --- archiwum ---
        for oid in (zeta, eta):
            status, body = post(full, {'action': 'move', 'order_id': oid, 'stage': 'done'})
            check(status == 200, f'zlecenie {oid} przeniesione do wydanych: {status} {body.get("message")}')
        extra = make(['Teta', 'Jota'])
        for oid in extra:
            post(full, {'action': 'move', 'order_id': oid, 'stage': 'cancelled'})
        page = full.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + '/drukulator/produkcja/')
        page.wait_for_selector('#archiveBtn')
        page.click('#archiveBtn')
        page.wait_for_selector('#archiveList [data-apick]')
        check(page.locator('#archiveList [data-apick]').count() == 4, 'archiwum: cztery wiersze z polami wyboru')
        check(page.locator('[data-apick-delete]').is_disabled(), 'archiwum: usuwanie wyłączone bez zaznaczenia')
        page.check(f'[data-apick="{zeta}"]')
        check(page.locator('#archCount').inner_text() == 'Zaznaczono: 1', 'archiwum: licznik 1')
        page.click('[data-apick-all]')
        check(page.locator('#archCount').inner_text() == 'Zaznaczono: 4' and page.locator('#archiveList [data-apick]:checked').count() == 4, 'archiwum: „Zaznacz wszystkie”')
        page.click('[data-apick-none]')
        check(page.locator('#archCount').inner_text().startswith('Zaznacz zlecenia') and page.locator('[data-apick-delete]').is_disabled(), 'archiwum: „Odznacz”')
        page.check(f'[data-apick="{eta}"]')
        page.check(f'[data-apick="{extra[0]}"]')
        page.click('[data-apick-delete]')
        check('Na pewno usunąć 2' in page.locator('[data-apick-delete]').inner_text() and exists(eta), 'archiwum: pierwsze kliknięcie pyta')
        page.screenshot(path=str(w.tmp / 'usuwanie-wiele-archiwum.png'))
        page.click('[data-apick-delete]')
        page.wait_for_selector(f'[data-apick="{eta}"]', state='detached')
        check(not exists(eta) and not exists(extra[0]) and exists(zeta) and exists(extra[1]), 'archiwum: usunięte dwa zaznaczone, reszta zostaje')
        check(page.locator('#archiveList [data-apick]').count() == 2 and page.locator('#drawer').is_visible(), 'archiwum: lista odświeżona, szuflada nadal otwarta')
        check(page.locator('#archCount').inner_text().startswith('Zaznacz zlecenia'), 'archiwum: licznik wyzerowany')
        page.close()
        # --- telefon: pasek zaznaczania mieści się, „Zaznacz widoczne” bierze tylko bieżący etap ---
        mobil = make(['Mobil A', 'Mobil B'])
        phone = browser.new_context(extra_http_headers={'Cookie': 'staff=full'}, viewport={'width': 390, 'height': 800}, has_touch=True)
        page = phone.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + '/drukulator/produkcja/')
        page.wait_for_selector(f'.ticket[data-id="{mobil[0]}"]')
        page.click('#selectBtn')
        page.click('#selAll')
        check(page.locator('#selCount').inner_text() == 'Zaznaczono: 2', 'telefon: „Zaznacz widoczne” zaznacza karty bieżącego etapu: ' + page.locator('#selCount').inner_text())
        box = page.locator('#selbar').bounding_box()
        check(box['x'] >= 0 and box['x'] + box['width'] <= 391 and box['y'] + box['height'] <= 801, f'telefon: pasek mieści się na ekranie {box}')
        check(page.evaluate('document.documentElement.scrollWidth') <= 391, 'telefon: brak poziomego przewijania')
        page.screenshot(path=str(w.tmp / 'usuwanie-wiele-telefon.png'))
        page.close()
        check(not errors, 'błędy JS: ' + '; '.join(errors))
        browser.close()


if __name__ == '__main__':
    w.main(run)
