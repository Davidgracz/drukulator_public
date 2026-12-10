"""Produkcja: „Nowe zlecenie” jako okienko na środku ekranu (0.26.44v), na prawdziwym PHP z atrapą WordPressa.
Sprawdza: okienko jest na środku (komputer, mały laptop) i na cały ekran na telefonie bez poziomego przewijania; aktywne pole to klient;
formularz wysyła się z okienka (klient, telefon, pozycja, termin z przycisku, pilne, notatka, kwota, numer, plik); przycisk „Dodaj zlecenie”
i kwota są zawsze widoczne na dole; zamykanie (Zamknij, Anuluj, Esc, kliknięcie w tło) pyta o odrzucenie tylko przy wpisanych danych;
walidacja pustego klienta; „Więcej opcji” (nazwa, źródło, kto robi); import też w okienku; karta zlecenia i archiwum dalej z boku.
Użycie: python3 tests/produkcja_nowe_okno_e2e.py"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wizualki_e2e as w  # noqa: E402

check = w.check


def centered(page, tolerance=3):
    vp = page.viewport_size
    box = page.locator('#drawer').bounding_box()
    return (abs(box['x'] + box['width'] / 2 - vp['width'] / 2) <= tolerance and abs(box['y'] + box['height'] / 2 - vp['height'] / 2) <= tolerance
            and box['x'] > 0 and box['y'] > 0 and box['x'] + box['width'] < vp['width'] and box['y'] + box['height'] < vp['height']), box


def run(base):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(extra_http_headers={'Cookie': 'staff=full'}, viewport={'width': 1400, 'height': 900})
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + '/drukulator/produkcja/')
        page.wait_for_selector('#newBtn:not([hidden])')

        # --- okienko na środku ---
        page.click('#newBtn')
        page.wait_for_selector('#drawer.modal input[name=customer_name]')
        page.wait_for_timeout(300)
        ok, box = centered(page)
        check(ok, f'okienko jest na środku ekranu (komputer): {box}')
        check(box['width'] <= 1040 and box['width'] > 700, f'okienko ma rozsądną szerokość: {box["width"]}')
        check(page.evaluate("document.activeElement && document.activeElement.name") == 'customer_name', 'od razu aktywne jest pole „Imię i nazwisko lub firma”')
        check(page.locator('#drawer .modal-foot [type=submit]').is_visible() and page.locator('#drawer input[name=total]').is_visible(), 'przycisk „Dodaj zlecenie” i kwota widoczne na dole')
        titles = page.locator('#drawer .card h4').all_inner_texts()
        check(titles == ['Klient', 'Termin i odbiór', 'Co robimy', 'Pliki i notatka'], 'sekcje: ' + str(titles))
        check(not page.locator('#drawer details.more').evaluate('e => e.open'), '„Więcej opcji” zwinięte na start')
        number = page.input_value('#drawer input[name=number]')
        check(number == '001', 'numer podpowiada się sam: ' + number)
        page.screenshot(path=str(w.tmp / 'nowe-okno-komputer.png'))

        # --- zamykanie: bez danych od razu ---
        page.click('#drawer button[data-close]:has-text("Zamknij")')
        check(page.locator('#drawer').is_hidden() and page.locator('#shade').is_hidden(), '„Zamknij” bez wpisanych danych zamyka od razu')
        page.click('#newBtn')
        page.wait_for_selector('#drawer.modal input[name=customer_name]')
        page.keyboard.press('Escape')
        check(page.locator('#drawer').is_hidden(), 'Esc zamyka puste okienko')
        check(not page.evaluate("document.querySelector('#drawer').classList.contains('modal')"), 'po zamknięciu okienko traci klasę modal')

        # --- walidacja ---
        page.click('#newBtn')
        page.wait_for_selector('#drawer.modal input[name=customer_name]')
        page.fill('#drawer [data-it="title"]', 'Ulotki A5')
        page.click('#drawer [type=submit]')
        page.wait_for_selector('.toast')
        check('Wpisz, dla kogo' in page.locator('.toast').first.inner_text(), 'pusty klient: ' + page.locator('.toast').first.inner_text())
        check(page.evaluate("document.activeElement.name") == 'customer_name', 'po błędzie aktywny jest klient')

        # --- zamykanie z danymi: pyta ---
        page.click('#drawer button[data-close]:has-text("Anuluj")')
        page.wait_for_selector('.toast:has-text("Zamknąć bez dodania")')
        check(page.locator('#drawer').is_visible(), 'z wpisanymi danymi „Anuluj” najpierw pyta')
        page.click('.toast button:has-text("Wróć do formularza")')
        page.mouse.click(10, 450)   # kliknięcie w tło poza okienkiem
        page.wait_for_selector('.toast:has-text("Zamknąć bez dodania")')
        check(page.locator('#drawer').is_visible(), 'kliknięcie w tło też pyta, gdy są dane')
        page.click('.toast button:has-text("Wróć do formularza")')
        check(page.input_value('#drawer [data-it="title"]') == 'Ulotki A5', 'po „Wróć do formularza” dane zostają')

        # --- wypełnienie i wysłanie ---
        page.fill('#drawer input[name=customer_name]', 'Bistro Zielone')
        page.fill('#drawer input[name=customer_phone]', '600 100 200')
        page.fill('#drawer [data-it="qty"]', '500')
        page.fill('#drawer [data-it="price"]', '149,90')
        check(page.input_value('#drawer input[name=total]') == '149,90', 'kwota razem liczy się z pozycji: ' + page.input_value('#drawer input[name=total]'))
        page.click('#drawer [data-new-due="tomorrow"]')
        check(page.input_value('#drawer input[name=due]') != '', 'przycisk terminu wypełnia datę')
        page.check('#drawer input[name=urgent]')
        page.fill('#drawer textarea[name=internal_note]', 'Zrobić na kredzie')
        page.click('#drawer details.more summary')
        page.fill('#drawer input[name=title]', 'Ulotki dla Bistro')
        page.select_option('#drawer select[name=source]', 'Telefon')
        up = w.tmp / 'projekt.txt'
        up.write_bytes(b'plik projektu')
        page.set_input_files('#drawer input[name=files]', str(up))
        page.click('#drawer [type=submit]')
        page.wait_for_selector('#drawer', state='hidden')
        page.wait_for_selector('.toast:has-text("Zlecenie")')
        row = w.db().execute('SELECT order_id, customer_name, customer_phone, total, order_name FROM wp_drukulator_orders ORDER BY created_at DESC LIMIT 1').fetchone()
        check(row[1] == 'Bistro Zielone' and row[2] == '600 100 200' and abs(float(row[3]) - 149.90) < 0.001 and row[4] == 'Ulotki dla Bistro', f'zlecenie zapisane z danymi z okienka: {tuple(row)}')
        priority = w.db().execute('SELECT priority FROM wp_drukulator_orders WHERE order_id=?', (row[0],)).fetchone()[0]
        source = w.db().execute('SELECT source FROM wp_drukulator_jobs WHERE order_id=?', (row[0],)).fetchone()[0]
        check(priority == 'urgent' and source == 'Telefon', f'pilne i źródło z „Więcej opcji” zapisane: {priority} {source}')
        page.wait_for_function("document.querySelectorAll('.ticket').length >= 1")
        page.wait_for_timeout(800)
        check(w.db().execute('SELECT COUNT(*) FROM wp_drukulator_job_files WHERE order_id=?', (row[0],)).fetchone()[0] == 1, 'plik z okienka dołączony do zlecenia')

        # --- karta zlecenia i archiwum zostają z boku ---
        page.click(f'.ticket[data-id="{row[0]}"] .name')
        page.wait_for_selector('#drawer:not([hidden]) [data-close]')
        box = page.locator('#drawer').bounding_box()
        check(not page.evaluate("document.querySelector('#drawer').classList.contains('modal')") and abs(box['x'] + box['width'] - 1400) <= 1 and box['height'] >= 890,
              f'karta zlecenia nadal jest szufladą z boku: {box}')
        page.click('#drawer [data-close]')
        page.click('#archiveBtn')
        page.wait_for_selector('#archiveSearch')
        box = page.locator('#drawer').bounding_box()
        check(abs(box['x'] + box['width'] - 1400) <= 1, 'archiwum nadal z boku')
        page.click('#drawer [data-close]')

        # --- import w okienku ---
        page.click('#importBtn')
        page.wait_for_selector('#drawer.modal.narrow')
        page.wait_for_timeout(300)
        ok, box = centered(page)
        check(ok, f'import też otwiera się na środku: {box}')
        page.screenshot(path=str(w.tmp / 'nowe-okno-import.png'))
        page.click('#drawer [data-close]')

        # --- mały laptop: okienko mieści się, a przycisk zostaje na dole ---
        page.set_viewport_size({'width': 1100, 'height': 640})
        page.click('#newBtn')
        page.wait_for_selector('#drawer.modal input[name=customer_name]')
        page.wait_for_timeout(300)
        ok, box = centered(page)
        sub = page.locator('#drawer .modal-foot [type=submit]').bounding_box()
        check(ok and sub['y'] + sub['height'] <= 640, f'mały laptop: okienko na środku, przycisk na dole widoczny: {box} {sub}')
        check(page.evaluate("(() => { const b = document.querySelector('#drawer .modal-body'); return b.scrollHeight > b.clientHeight; })()"), 'mały laptop: treść przewija się wewnątrz okienka')
        page.keyboard.press('Escape')

        # --- telefon: cały ekran ---
        phone = browser.new_context(extra_http_headers={'Cookie': 'staff=full'}, viewport={'width': 390, 'height': 800}, has_touch=True)
        p2 = phone.new_page()
        p2.on('pageerror', lambda e: errors.append(str(e)))
        p2.goto(base + '/drukulator/produkcja/')
        p2.wait_for_selector('#newBtn:not([hidden])')
        p2.click('#newBtn')
        p2.wait_for_selector('#drawer.modal input[name=customer_name]')
        p2.wait_for_timeout(300)
        box = p2.locator('#drawer').bounding_box()
        check(box['x'] == 0 and box['y'] == 0 and abs(box['width'] - 390) <= 1 and abs(box['height'] - 800) <= 1, f'telefon: okienko na cały ekran: {box}')
        check(p2.evaluate('document.documentElement.scrollWidth') <= 391, 'telefon: brak poziomego przewijania')
        sub = p2.locator('#drawer .modal-foot [type=submit]').bounding_box()
        close = p2.locator('#drawer .d-top button').bounding_box()
        check(sub['y'] + sub['height'] <= 800 and close['x'] + close['width'] <= 391, f'telefon: przycisk „Dodaj zlecenie” i „Zamknij” na ekranie: {sub} {close}')
        p2.screenshot(path=str(w.tmp / 'nowe-okno-telefon.png'))
        p2.close()

        check(not errors, 'błędy JS: ' + '; '.join(errors))
        browser.close()


if __name__ == '__main__':
    w.main(run)
