"""Produkcja: teczki, czyli zlecenia połączone w grupę (0.26.51v), na prawdziwym PHP z atrapą WordPressa (tests/wizualki_stub).
API: uprawnienia, zakładanie, powtórzona nazwa, dodawanie, wyjmowanie, zmiana nazwy, przesuwanie całej teczki (z pominięciem cudzych zleceń),
rozwiązywanie, historia i cofanie, szukanie w archiwum po nazwie teczki. Użycie: python3 tests/produkcja_teczki_e2e.py"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wizualki_e2e as w  # noqa: E402

check = w.check

FULL = "array('id'=>7,'username'=>'dawid','display_name'=>'Dawid Gracz','permissions'=>array('proofs_manage','orders_view','orders_production'),'is_admin'=>false)"


def make(names):
    code = ("d24_jobs_install(); $u = " + FULL + "; $out = array();"
            "foreach (" + json.dumps(names, ensure_ascii=False).replace('[', 'array(').replace(']', ')') + " as $n) {"
            " $r = d24_jobs_create(array('customer_name' => $n, 'items' => array(array('title' => 'Zlecenie ' . $n, 'price' => '50', 'qty' => 1)), 'total' => '50'), $u); $out[] = $r[3]['order_id']; }"
            "echo json_encode($out);")
    return json.loads(w.php_cli(code))

import os
from pathlib import Path
SHOTS = Path(os.environ.get('TECZKI_SHOTS') or w.tmp)


def run(base):
    api = base + '/drukulator/produkcja/api.php'
    a, b, c, d, e, f = make(['Pasta A', 'Pasta B', 'Pasta C', 'Pasta D', 'Pasta E', 'Pasta F'])

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        full = browser.new_context(extra_http_headers={'Cookie': 'staff=full'}, viewport={'width': 1400, 'height': 1000})
        view_only = browser.new_context(extra_http_headers={'Cookie': 'staff=noperm'})
        worker = browser.new_context(extra_http_headers={'Cookie': 'staff=worker'})

        def post(ctx, body):
            r = ctx.request.post(api, data=json.dumps(dict(body, csrf='tok-test')), headers={'Content-Type': 'application/json'})
            return r.status, r.json()

        def board(ctx):
            return {j['id']: j for j in ctx.request.get(api + '?action=board').json()['jobs']}

        def detail(ctx, oid):
            return ctx.request.get(api + '?action=job&order_id=' + oid).json()['job']

        # --- uprawnienia i walidacja ---
        status, body = post(view_only, {'action': 'folder_create', 'name': 'X', 'order_ids': [a]})
        check(status == 403, f'sam podgląd nie zakłada teczek: {status}')
        status, body = post(full, {'action': 'folder_create', 'name': '   ', 'order_ids': [a]})
        check(status == 400 and 'nazwę' in body['message'], f'pusta nazwa: {status} {body}')
        status, body = post(full, {'action': 'folder_create', 'name': 'X'})
        check(status == 400, f'brak zleceń: {status}')
        status, body = post(full, {'action': 'folder_create', 'name': 'X', 'order_ids': ['D24-NIE-MA']})
        check(status == 404, f'same nieznane zlecenia: {status}')
        check(not any(j['folder'] for j in board(full).values()), 'nieudane zakładanie nie zostawia teczki')

        # --- zakładanie ---
        status, body = post(worker, {'action': 'folder_create', 'name': '  PastaMio ', 'order_ids': [a, b, c, 'D24-NIE-MA', a]})
        check(status == 200 and body['changed'] == 3 and 'Teczka „PastaMio”: 3 zlecenia.' == body['message'], f'założenie przez pracownika bez pełnego dostępu: {status} {body}')
        fid = body['folder_id']
        jobs = board(full)
        check(all(jobs[x]['folder'] == fid and jobs[x]['folder_name'] == 'PastaMio' for x in (a, b, c)), 'trzy zlecenia mają teczkę i jej nazwę')
        check(jobs[d]['folder'] == 0 and jobs[d]['folder_name'] == '', 'czwarte zlecenie bez teczki')
        status, body = post(full, {'action': 'folder_create', 'name': 'pastamio', 'order_ids': [d]})
        check(status == 409 and 'już jest' in body['message'], f'ta sama nazwa (inna wielkość liter) jest odrzucona: {status} {body}')
        check(board(full)[d]['folder'] == 0, 'odrzucone zakładanie nie rusza zleceń')

        # --- historia i cofanie ---
        info = detail(full, a)
        check(any('Dodano do teczki „PastaMio”' in x['text'] for x in info['log']) and info['folder_name'] == 'PastaMio', 'historia zlecenia: dodano do teczki')
        check(info['undo_id'] > 0, 'dodanie do teczki można cofnąć')
        status, body = post(full, {'action': 'undo', 'order_id': a, 'log_id': info['undo_id']})
        check(status == 200 and board(full)[a]['folder'] == 0, f'cofnięcie wyjmuje z teczki: {status} {body}')
        status, body = post(full, {'action': 'folder_add', 'folder_id': fid, 'order_ids': [a, b]})
        check(status == 200 and body['changed'] == 1 and board(full)[a]['folder'] == fid, f'dodanie (jedno już było): {status} {body}')
        status, body = post(full, {'action': 'folder_add', 'folder_id': fid, 'order_ids': [a, b]})
        check(status == 409 and 'już są' in body['message'], f'dodanie tych samych drugi raz: {status} {body}')
        status, body = post(full, {'action': 'folder_add', 'folder_id': 99999, 'order_ids': [d]})
        check(status == 404, f'dodanie do nieistniejącej teczki: {status}')

        # --- zmiana nazwy ---
        status, body = post(full, {'action': 'folder_create', 'name': 'Inna', 'order_ids': [d]})
        other = body['folder_id']
        status, body = post(full, {'action': 'folder_rename', 'folder_id': fid, 'name': 'inna'})
        check(status == 409, f'zmiana na zajętą nazwę: {status}')
        status, body = post(full, {'action': 'folder_rename', 'folder_id': fid, 'name': 'Pasta Mio – grudzień'})
        check(status == 200 and board(full)[b]['folder_name'] == 'Pasta Mio – grudzień', f'zmiana nazwy widoczna na zleceniach: {status} {body}')

        # --- wyjmowanie, znikanie pustej teczki ---
        status, body = post(full, {'action': 'folder_remove', 'order_ids': [d]})
        check(status == 200 and board(full)[d]['folder'] == 0, f'wyjęcie z teczki: {status} {body}')
        status, body = post(full, {'action': 'folder_remove', 'order_ids': [d]})
        check(status == 409, f'wyjęcie zlecenia bez teczki: {status}')
        left = w.db().execute('SELECT COUNT(*) FROM wp_drukulator_job_folders WHERE id=?', (other,)).fetchone()[0]
        check(left == 0, 'pusta teczka znika z bazy')

        # --- przesuwanie całej teczki ---
        w.php_cli("$u = " + FULL + "; d24_jobs_apply(" + json.dumps(c) + ", array('assignee_id' => 99, 'assignee_name' => 'Ktoś Inny'), $u, 'przypisano');")
        before = {x: board(full)[x]['stage'] for x in (a, b, c)}
        status, body = post(worker, {'action': 'folder_move', 'folder_id': fid, 'stage': 'print'})
        check(status == 200 and body['changed'] == 2 and body['skipped'] == 1 and 'Pominięto 1' in body['message'], f'pracownik przesuwa swoje i wolne, cudze pomija: {status} {body}')
        now = board(full)
        check(now[a]['stage'] == 'print' and now[b]['stage'] == 'print' and now[c]['stage'] == before[c], f'etapy po przesunięciu: {[now[x]["stage"] for x in (a, b, c)]}')
        status, body = post(worker, {'action': 'folder_move', 'folder_id': fid, 'stage': 'print'})
        check(status == 403, f'cudze zlecenie samo nie przesuwa się (zostaje tylko ono): {status} {body}')
        status, body = post(full, {'action': 'folder_move', 'folder_id': fid, 'stage': 'finish'})
        check(status == 200 and body['changed'] == 3 and board(full)[c]['stage'] == 'finish', f'pełny dostęp przesuwa wszystkie trzy: {status} {body}')
        status, body = post(full, {'action': 'folder_move', 'folder_id': fid, 'stage': 'nie-ma'})
        check(status == 400, f'nieznany etap: {status}')
        status, body = post(full, {'action': 'folder_move', 'folder_id': fid, 'stage': 'finish'})
        check(status == 409, f'wszystkie już na etapie: {status}')

        # --- archiwum szuka po nazwie teczki ---
        status, body = post(full, {'action': 'folder_move', 'folder_id': fid, 'stage': 'done'})
        check(status == 200 and body['changed'] == 3, f'teczka wydana w całości: {status} {body}')
        check(a not in board(full), 'wydane zniknęły z tablicy')
        found = full.request.get(api + '?action=archive&q=' + 'grudzie').json()['jobs']
        check({x['id'] for x in found} == {a, b, c} and found[0]['folder_name'] == 'Pasta Mio – grudzień', f'archiwum po fragmencie nazwy teczki: {[x["id"] for x in found]}')

        # --- rozwiązywanie ---
        status, body = post(full, {'action': 'folder_create', 'name': 'Do rozwiązania', 'order_ids': [e, f]})
        dis = body['folder_id']
        status, body = post(worker, {'action': 'folder_dissolve', 'folder_id': dis})
        check(status == 200 and body['changed'] == 2, f'rozwiązanie teczki: {status} {body}')
        jobs = board(full)
        check(e in jobs and f in jobs and jobs[e]['folder'] == 0 and jobs[f]['folder'] == 0, 'zlecenia zostają na tablicy bez teczki')
        check(any('Rozwiązano teczkę' in x['text'] for x in detail(full, e)['log']), 'historia: rozwiązano teczkę')
        check(w.db().execute('SELECT COUNT(*) FROM wp_drukulator_job_folders WHERE id=?', (dis,)).fetchone()[0] == 0, 'teczka znika z bazy')
        status, body = post(full, {'action': 'folder_dissolve', 'folder_id': dis})
        check(status == 404, f'rozwiązanie nieistniejącej: {status}')

        # ================= tablica =================
        g1, g2, g3, g4, g5 = make(['Klient Uno', 'Klient Uno', 'Klient Uno', 'Klient Dos', 'Klient Tres'])
        errors = []
        page = full.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + '/drukulator/produkcja/')
        page.wait_for_selector(f'.ticket[data-id="{g1}"]')
        check(page.locator('#folders').is_visible() and page.locator('#folderBtn').is_visible(), 'pasek teczek widoczny z przyciskiem łączenia, choć nie ma jeszcze teczek')
        check('Teczka łączy zlecenia' in page.locator('#folders').inner_text(), 'podpowiedź przy braku teczek')
        check(page.locator('.fchip').count() == 0, 'brak chipów teczek')

        # tryb łączenia
        page.click('#folderBtn')
        page.wait_for_selector('#foldbar:not([hidden])')
        check(page.locator('#selbar').is_hidden() and page.locator('#foldGo').is_disabled(), 'pasek łączenia, bez paska usuwania, przycisk wyłączony')
        page.click(f'.ticket[data-id="{g1}"] .name')
        check(page.locator('#drawer').is_hidden(), 'kliknięcie karty w trybie łączenia nie otwiera szuflady')
        check(page.locator('#foldCount').inner_text() == 'Zaznaczono: 1' and page.locator('#foldName').input_value() == 'Klient Uno', 'licznik 1, nazwa podpowiedziana z klienta')
        check(page.locator('#foldGo').is_enabled() and page.locator('#foldGo').inner_text() == 'Utwórz teczkę', 'można utworzyć')
        page.click(f'.ticket[data-id="{g2}"] .name'); page.click(f'.ticket[data-id="{g3}"] .name')
        check(page.locator('#foldCount').inner_text() == 'Zaznaczono: 3', 'trzy zaznaczone')
        page.screenshot(path=str(SHOTS / 'teczki-laczenie.png'))
        page.fill('#foldName', 'Klient Uno – grudzień')
        page.click('#foldGo')
        page.wait_for_selector('.fchip')
        check(page.locator('#foldbar').is_hidden(), 'tryb łączenia zamknięty po utworzeniu')
        check(page.locator('.fchip').count() == 1 and 'Klient Uno – grudzień' in page.locator('.fchip').inner_text() and page.locator('.fchip b').inner_text() == '3', 'chip teczki z licznikiem 3')
        check(page.locator('.ticket .tag.folder').count() == 3 and page.locator(f'.ticket[data-id="{g1}"].in-folder').count() == 1, 'trzy kafelki mają znacznik teczki')
        check(page.locator(f'.ticket[data-id="{g4}"] .tag.folder').count() == 0, 'czwarty bez znacznika')
        check('Teczka „Klient Uno – grudzień”: 3 zlecenia.' in page.locator('#toasts').inner_text(), 'komunikat o utworzeniu')

        # otwarcie teczki = filtr
        page.click('.fchip')
        page.wait_for_selector('.fo-open')
        shown = page.locator('#board .ticket').count()
        check(shown == 3 and page.locator(f'.ticket[data-id="{g4}"]').count() == 0, f'po otwarciu teczki na tablicy tylko jej zlecenia: {shown}')
        check('3 zlecenia na tablicy' in page.locator('.fo-open').inner_text() and '150,00' in page.locator('.fo-open').inner_text(), 'pasek teczki: liczba i suma: ' + page.locator('.fo-open .meta').inner_text())
        page.screenshot(path=str(SHOTS / 'teczki-otwarta.png'))

        # zmiana nazwy
        page.click('[data-fo-rename]')
        check(page.evaluate("document.activeElement && document.activeElement.hasAttribute('data-fo-name')"), 'pole nazwy aktywne po „Zmień nazwę”')
        page.fill('[data-fo-name]', 'Uno')
        page.press('[data-fo-name]', 'Enter')
        page.wait_for_function("document.querySelector('.fo-name') && document.querySelector('.fo-name').textContent.trim() === 'Uno'")
        check(page.locator('.fchip span').inner_text() == 'Uno' and page.locator(f'.ticket[data-id="{g1}"] .tag.folder').inner_text().strip() == 'Uno', 'nowa nazwa na chipie i kafelkach')

        # przesunięcie wszystkich
        check(page.locator('[data-fo-move]').is_disabled(), 'przycisk „Przesuń” wyłączony bez wyboru etapu')
        page.select_option('[data-fo-stage]', 'print')
        check(page.locator('[data-fo-move]').is_enabled(), 'przycisk „Przesuń” po wyborze etapu')
        page.click('[data-fo-move]')
        page.wait_for_selector(f'.lane[data-stage="print"] .ticket[data-id="{g3}"]')
        check(page.locator('.lane[data-stage="print"] .ticket').count() == 3, 'wszystkie trzy w kolumnie Druk')

        # karta zlecenia: sekcja Teczka
        page.click(f'.ticket[data-id="{g2}"] .name')
        page.wait_for_selector('#zFolder')
        check('Uno' in page.locator('#zFolder').inner_text() and '3 zlecenia w tej teczce' in page.locator('#zFolder').inner_text(), 'karta: zlecenie jest w teczce Uno (3)')
        page.click('[data-folder-leave]')
        page.wait_for_function("document.querySelector('#zFolder') && !document.querySelector('#zFolder [data-folder-leave]')")
        check(page.locator('#zFolder [data-folder-pick]').count() == 1 or page.locator('#zFolder [data-folder-new]').count() == 1, 'karta: po wyjęciu są pola dodawania do teczki')
        page.click('[data-close]')
        check(page.locator('.fchip b').inner_text() == '2' and page.locator(f'.ticket[data-id="{g2}"]').count() == 0, 'wyjęte zlecenie znika z otwartej teczki (zostały 2)')
        page.click('.fo-open [data-fo-close]')
        check(page.locator('.fo-open').count() == 0 and page.locator(f'.ticket[data-id="{g4}"]').count() == 1, 'zamknięcie teczki przywraca całą tablicę')

        # karta zlecenia: dodanie do istniejącej i założenie nowej
        page.click(f'.ticket[data-id="{g4}"] .name')
        page.wait_for_selector('#zFolder [data-folder-pick]')
        page.select_option('#zFolder [data-folder-pick]', label='Uno (2)')
        page.click('[data-folder-add]')
        page.wait_for_function("document.querySelector('#zFolder [data-folder-leave]')")
        page.click('[data-close]')
        check(page.locator(f'.ticket[data-id="{g4}"] .tag.folder').count() == 1 and page.locator('.fchip b').inner_text() == '3', 'dodanie z karty do istniejącej teczki')
        page.click(f'.ticket[data-id="{g5}"] .name')
        page.wait_for_selector('#zFolder [data-folder-new]')
        check(page.locator('#zFolder [data-folder-new]').input_value() == 'Klient Tres', 'nazwa nowej teczki podpowiedziana z klienta')
        page.press('#zFolder [data-folder-new]', 'Enter')
        page.wait_for_function("document.querySelector('#zFolder [data-folder-leave]')")
        page.click('[data-close]')
        check(page.locator('.fchip').count() == 2, 'druga teczka założona z karty (Enter w polu nazwy)')

        # dodanie w trybie łączenia do istniejącej
        g6, = make(['Klient Szósty'])
        page.reload()
        page.wait_for_selector(f'.ticket[data-id="{g6}"]')
        page.click('#folderBtn')
        page.select_option('#foldTarget', label='Uno (3)')
        check(page.locator('#foldName').is_hidden(), 'przy istniejącej teczce pole nazwy znika')
        page.click(f'.ticket[data-id="{g6}"] .name')
        check(page.locator('#foldGo').inner_text() == 'Dodaj do teczki' and page.locator('#foldGo').is_enabled(), 'przycisk „Dodaj do teczki”')
        page.click('#foldGo')
        page.wait_for_function("[...document.querySelectorAll('.fchip')].some(c => c.textContent.includes('Uno') && c.querySelector('b').textContent === '4')")
        check(True, 'dodanie w trybie łączenia do istniejącej teczki')

        # szukajka zna nazwę teczki
        page.fill('#search', 'klient tres')
        check(page.locator('#board .ticket').count() == 1, 'szukanie po nazwie klienta / teczki')
        page.fill('#search', '')

        # rozwiązanie teczki (dwa kliknięcia)
        page.click('.fchip:has-text("Uno")')
        page.wait_for_selector('.fo-open')
        page.click('[data-fo-dissolve]')
        check('Na pewno' in page.locator('[data-fo-dissolve]').inner_text(), 'rozwiązanie pyta o potwierdzenie')
        page.click('[data-fo-dissolve]')
        page.wait_for_function("!document.querySelector('.fo-open')")
        check(page.locator('.fchip').count() == 1 and page.locator(f'.ticket[data-id="{g1}"]').count() == 1 and page.locator(f'.ticket[data-id="{g1}"] .tag.folder').count() == 0, 'teczka rozwiązana, zlecenia zostają bez znacznika')
        page.close()

        # ================= tylko podgląd =================
        v = view_only.new_page()
        v.on('pageerror', lambda e: errors.append(str(e)))
        v.goto(base + '/drukulator/produkcja/')
        v.wait_for_selector('.fchip')
        check(v.locator('#folderBtn').count() == 0, 'podgląd: brak przycisku łączenia')
        v.click('.fchip')
        v.wait_for_selector('.fo-open')
        check(v.locator('[data-fo-rename], [data-fo-move], [data-fo-dissolve]').count() == 0 and v.locator('[data-fo-close]').count() == 1, 'podgląd: pasek teczki bez zmian, tylko „Zamknij”')
        v.click('.ticket .name')
        v.wait_for_selector('#zFolder')
        check(v.locator('#zFolder button:not([data-folder-show])').count() == 0, 'podgląd: karta zlecenia nie ma przycisków zmiany teczki')
        v.close()

        # ================= telefon =================
        phone = browser.new_context(extra_http_headers={'Cookie': 'staff=full'}, viewport={'width': 390, 'height': 800}, has_touch=True)
        m = phone.new_page()
        m.on('pageerror', lambda e: errors.append(str(e)))
        m.goto(base + '/drukulator/produkcja/')
        m.wait_for_selector('.fchip')
        m.click('.fchip')
        m.wait_for_selector('.fo-open')
        check(m.evaluate('document.documentElement.scrollWidth') <= 391, 'telefon: pasek teczki bez poziomego przewijania')
        m.screenshot(path=str(SHOTS / 'teczki-telefon.png'))
        m.click('.fo-open [data-fo-close]')
        m.click('#folderBtn')
        m.wait_for_selector('#foldbar:not([hidden])')
        box = m.locator('#foldbar').bounding_box()
        check(box['x'] >= 0 and box['x'] + box['width'] <= 391 and box['y'] + box['height'] <= 801, f'telefon: pasek łączenia mieści się {box}')
        check(m.evaluate('document.documentElement.scrollWidth') <= 391, 'telefon: pasek łączenia bez poziomego przewijania')
        m.screenshot(path=str(SHOTS / 'teczki-telefon-laczenie.png'))
        m.close()
        check(not errors, 'błędy JS: ' + '; '.join(errors))
        browser.close()


if __name__ == '__main__':
    w.main(run)
