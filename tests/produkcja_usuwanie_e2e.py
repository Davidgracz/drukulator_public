"""Produkcja: trwałe usuwanie zleceń (np. próbnych), 0.26.42v.

Na prawdziwym PHP (php -S) z atrapą WordPressa (tests/wizualki_stub). Sprawdza: uprawnienia (tylko pełny dostęp), usunięcie zlecenia
razem z plikami z dysku, historią, numerem i wpisami produkcji, nietykalność innych zleceń, nieznane zlecenie, oraz kartę w aplikacji:
przycisk „Usuń zlecenie…” (jest tylko z pełnym dostępem), dwustopniowe potwierdzenie, zniknięcie karty i zlecenia z tablicy.
Odejmowanie od statystyk sklepu sprawdza osobno tests/analytics_forget_02642_harness.php.
Użycie: python3 tests/produkcja_usuwanie_e2e.py"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wizualki_e2e as w  # noqa: E402

check = w.check

USER = "array('id'=>7,'username'=>'dawid','display_name'=>'Dawid Gracz','permissions'=>array('proofs_manage','orders_view','orders_production'),'is_admin'=>false)"


def count(table, order_id):
    return w.db().execute(f'SELECT COUNT(*) FROM {table} WHERE order_id=?', (order_id,)).fetchone()[0]


def rows(order_id):
    """Ile wierszy zlecenie ma w każdej tabeli (zamówienie, zlecenie, pliki, dziennik, numer, wpisy produkcji)."""
    tables = ('wp_drukulator_orders', 'wp_drukulator_jobs', 'wp_drukulator_job_files', 'wp_drukulator_job_log', 'wp_drukulator_job_numbers', 'wp_drukulator_production_events')
    out = {}
    for t in tables:
        try:
            out[t] = count(t, order_id)
        except Exception:
            out[t] = None
    return out


def run(base):
    api = base + '/drukulator/produkcja/api.php'
    ids = json.loads(w.php_cli(
        "d24_jobs_install(); $u = " + USER + ";"
        "$mk = function ($name, $title) use ($u) { $r = d24_jobs_create(array('customer_name' => $name, 'items' => array(array('title' => $title, 'price' => '100', 'qty' => 1)), 'total' => '100'), $u); return $r[3]['order_id']; };"
        "echo json_encode(array('a' => $mk('Test Próbny', 'Wizytówki'), 'b' => $mk('Klient Prawdziwy', 'Ulotki A5'), 'c' => $mk('Drugi Próbny', 'Plakaty')));"))
    a, b, c = ids['a'], ids['b'], ids['c']
    folder = w.stub / 'files' / a
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'f1.bin').write_bytes(b'%PDF-1.4 test')
    w.php_cli("d24_jobs_register_file(" + json.dumps(a) + ", 'f1.bin', 'projekt.pdf', 13, 'klient', 'test');")
    before_a, before_b = rows(a), rows(b)
    check(None not in before_a.values(), f'wszystkie sprawdzane tabele istnieją: {before_a}')
    check(before_a['wp_drukulator_orders'] == 1 and before_a['wp_drukulator_jobs'] == 1 and before_a['wp_drukulator_job_files'] == 1
          and before_a['wp_drukulator_job_log'] >= 1 and before_a['wp_drukulator_production_events'] >= 1, f'zlecenie próbne ma dane we wszystkich tabelach: {before_a}')
    check((folder / 'f1.bin').exists(), 'plik zlecenia leży na dysku')

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        full = browser.new_context(extra_http_headers={'Cookie': 'staff=full'}, viewport={'width': 1400, 'height': 1000})
        view_only = browser.new_context(extra_http_headers={'Cookie': 'staff=noperm'}, viewport={'width': 1400, 'height': 900})
        anon = browser.new_context(extra_http_headers={'Cookie': 'staff=off'})

        def purge(ctx, order_id):
            r = ctx.request.post(api, data=json.dumps({'action': 'purge', 'order_id': order_id, 'csrf': 'tok-test'}), headers={'Content-Type': 'application/json'})
            return r.status, r.json()

        # --- uprawnienia: tylko pełny dostęp ---
        status, body = purge(view_only, a)
        check(status == 403 and not body['success'], f'podgląd bez pełnego dostępu nie usuwa: {status}')
        status, body = purge(anon, a)
        check(status == 401, f'niezalogowany nie usuwa: {status}')
        check(rows(a) == before_a and (folder / 'f1.bin').exists(), 'po odmowach zlecenie i plik są nietknięte')
        status, body = purge(full, 'D24-NIE-MA')
        check(status == 404, f'nieznane zlecenie: {status}')

        # --- usunięcie przez API ---
        status, body = purge(full, a)
        check(status == 200 and body['success'] and body['order_id'] == a and 'usunięte na stałe' in body['message'], f'usunięcie zlecenia: {status} {body}')
        after_a = rows(a)
        check(all(not v for v in after_a.values()), f'po usunięciu nie ma po zleceniu śladu w tabelach: {after_a}')
        check(not (folder / 'f1.bin').exists() and not folder.exists(), 'plik i folder zlecenia usunięte z dysku')
        check(rows(b) == before_b, 'inne zlecenie nietknięte')
        board = {j['id'] for j in full.request.get(api).json()['jobs']}
        check(a not in board and b in board and c in board, 'tablica: zniknęło tylko usunięte zlecenie')
        status, body = purge(full, a)
        check(status == 404, f'drugie usunięcie tego samego: {status}')

        # --- aplikacja: przycisk i potwierdzenie ---
        page = view_only.new_page()
        page.goto(base + '/drukulator/produkcja/')
        page.wait_for_selector(f'.ticket[data-id="{b}"]')
        page.click(f'.ticket[data-id="{b}"]')
        page.wait_for_selector('#drawer:not([hidden]) #zEnd', state='attached')
        check(page.locator('#drawer [data-purge]').count() == 0, 'podgląd bez pełnego dostępu nie widzi przycisku usuwania')
        page.close()

        page = full.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + '/drukulator/produkcja/')
        page.wait_for_selector(f'.ticket[data-id="{c}"]')
        page.click(f'.ticket[data-id="{c}"]')
        page.wait_for_selector('#drawer:not([hidden]) [data-purge]')
        button = page.locator('#drawer [data-purge]')
        check(button.inner_text().startswith('Usuń zlecenie'), 'przycisk „Usuń zlecenie…” na karcie')
        button.click()
        check('Na pewno' in button.inner_text() and rows(c)['wp_drukulator_orders'] == 1, 'pierwsze kliknięcie tylko pyta o potwierdzenie')
        page.screenshot(path=str(w.tmp / 'usuwanie-potwierdzenie.png'))
        button.click()
        page.wait_for_selector('#drawer', state='hidden')
        page.wait_for_selector(f'.ticket[data-id="{c}"]', state='detached')
        page.wait_for_selector('.toast')
        check('usunięte na stałe' in page.locator('.toast').first.inner_text(), 'komunikat o usunięciu: ' + page.locator('.toast').first.inner_text())
        check(all(not v for v in rows(c).values()), 'drugie kliknięcie usuwa zlecenie z bazy')
        check(page.locator(f'.ticket[data-id="{b}"]').count() >= 1, 'inne zlecenie zostaje na tablicy')
        check(not errors, 'błędy JS: ' + '; '.join(errors))
        page.close()
        browser.close()


if __name__ == '__main__':
    w.main(run)
