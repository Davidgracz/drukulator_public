"""Produkcja: godziny otwarcia drukarni i dni wolne (terminy nie wypadają w weekend ani po zamknięciu).

Działa na prawdziwym PHP (php -S) z prawdziwym kodem Produkcji na atrapie WordPressa (tests/wizualki_stub). Czas serwera jest
zamrożony plikiem now.txt (czas lokalny Europe/Warsaw), więc wyniki nie zależą od dnia, w którym test działa.
Sprawdza: zapis i walidację godzin (uprawnienia, błędne dane, dni wolne), termin automatyczny liczony w dniach otwartych
(piątek + 1 dzień = poniedziałek, dni wolne, wcześniejsze zamknięcie, otwarta sobota, zlecenie złożone w sobotę), wpis w historii,
termin wpisany ręcznie (zostaje bez zmian), oraz przyciski terminu w aplikacji (Za 2 godz., Jutro, +1 godz.) w piątek wieczorem,
w sobotę i w zwykły dzień, podpowiedź przy terminie poza godzinami i kartę godzin w ustawieniach tablicy.
Użycie: python3 tests/produkcja_godziny_e2e.py"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wizualki_e2e as w  # noqa: E402

check = w.check

USER = "array('id'=>7,'username'=>'dawid','display_name'=>'Dawid Gracz','permissions'=>array('proofs_manage','orders_view','orders_production'),'is_admin'=>false)"
FRIDAY, SATURDAY, TUESDAY = '2026-12-04', '2026-12-05', '2026-12-08'


def freeze(local):
    (w.stub / 'now.txt').write_text(local)


def php(code):
    return w.php_cli("d24_jobs_install();" + code)


def create(name, title='Ulotki A5', **extra):
    """Zlecenie złożone „teraz” (czas zamrożony); zwraca id i termin ustawiony automatycznie."""
    extra_php = ''.join(f", '{k}' => {json.dumps(v)}" for k, v in extra.items())
    out = php("$r = d24_jobs_create(array('customer_name' => " + json.dumps(name, ensure_ascii=False) + ", 'items' => array(array('title' => " + json.dumps(title, ensure_ascii=False) + ", 'price' => '100', 'qty' => 1)), 'total' => '100'" + extra_php + "), " + USER + ");"
              "$id = $r[3]['order_id']; $row = d24_jobs_row($id); echo $id, '|', $row['due_at'];")
    order_id, due = out.split('|')
    return order_id, due


def pj(value):
    """Wartość Pythona jako wyrażenie PHP (tablica z JSON-a)."""
    return "json_decode('" + json.dumps(value).replace('\\', '\\\\').replace("'", "\\'") + "', true)"


def set_hours(week, closed=()):
    return php("$r = d24_jobs_save_hours(" + pj(week) + ", " + pj(list(closed)) + "); echo json_encode($r, JSON_UNESCAPED_UNICODE);")


def week(open_days=(0, 1, 2, 3, 4), start='08:00', end='18:00', **override):
    days = []
    for i in range(7):
        days.append({'open': i in open_days, 'from': start, 'to': end})
    for index, value in override.items():
        days[int(index)] = value
    return days


def run(base):
    api = base + '/drukulator/produkcja/api.php'
    php("")   # tabele

    # --- ustawienia domyślne ---
    out = php("echo json_encode(d24_jobs_hours());")
    hours = json.loads(out)
    check([d['open'] for d in hours['week']] == [True] * 5 + [False] * 2 and all(d['from'] == '08:00' and d['to'] == '18:00' for d in hours['week']) and hours['closed'] == [],
          'domyślnie poniedziałek–piątek 8:00–18:00, bez dni wolnych (jak na stronie): ' + out)

    # --- termin automatyczny w dniach otwartych ---
    freeze(f'{FRIDAY} 11:00:00')
    _, due = create('Klient z piątku')
    check(due == '2026-12-07 17:00:00', 'cyfra złożona w piątek: 1 dzień otwarty = poniedziałek 17:00, a nie sobota: ' + due)
    oid, due = create('Offset z piątku', 'Ulotki offsetowe 5000 szt.')
    check(due == '2026-12-15 17:00:00', 'offset (7 dni otwartych) z piątku = wtorek za półtora tygodnia, bez weekendów: ' + due)
    log = [r['message'] for r in w.db().execute('SELECT message FROM wp_drukulator_job_log WHERE order_id=?', (oid,))]
    check(any('offset, 7 dni otwarte od przyjęcia' in m for m in log), 'historia zlecenia mówi o dniach otwartych: ' + json.dumps(log, ensure_ascii=False))
    freeze(f'{SATURDAY} 11:00:00')
    _, due = create('Klient z soboty')
    check(due == '2026-12-07 17:00:00', 'zamówienie złożone w sobotę: dzień otwarty liczony od poniedziałku (pierwszy po sobocie): ' + due)
    freeze(f'{TUESDAY} 09:00:00')
    _, due = create('Klient z wtorku')
    check(due == '2026-12-09 17:00:00', 'zwykły dzień: wtorek + 1 = środa 17:00: ' + due)

    # --- termin wpisany ręcznie nie jest ruszany ---
    freeze(f'{FRIDAY} 11:00:00')
    due_ms = int(php("echo d24_jobs_ms('2026-12-05 20:00:00');"))
    out = php("$r = d24_jobs_create(array('customer_name' => 'Ręczny termin', 'due' => " + str(due_ms) + ", 'items' => array(array('title' => 'Ulotki', 'price' => '1', 'qty' => 1))), " + USER + "); echo d24_jobs_row($r[3]['order_id'])['due_at'];")
    check(out == '2026-12-05 20:00:00', 'termin wpisany ręcznie (sobota 20:00) zostaje, jak go ustawił człowiek: ' + out)

    # --- zapis i walidacja ---
    full = {'Cookie': 'staff=full'}
    noperm = {'Cookie': 'staff=noperm'}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(extra_http_headers=full, viewport={'width': 1400, 'height': 1000}, timezone_id='Europe/Warsaw')
        viewer = browser.new_context(extra_http_headers=noperm)

        def save(context, payload, token='tok-test'):
            r = context.request.post(api, data=json.dumps(dict({'action': 'hours', 'csrf': token}, **payload)), headers={'Content-Type': 'application/json'})
            return r.status, r.json()

        board = ctx.request.get(api).json()
        check(board['settings']['hours']['week'][0]['from'] == '08:00' and board['settings']['hours']['closed'] == [], 'tablica zwraca godziny otwarcia w ustawieniach')
        check(viewer.request.get(api).json()['settings']['hours']['week'][4]['to'] == '18:00', 'godziny dostaje też konto tylko z podglądem (potrzebne do przycisków)')
        status, body = save(viewer, {'week': week(), 'closed': []})
        check(status == 403, 'konto bez pełnego dostępu nie zmienia godzin: 403')
        status, body = save(ctx, {'week': week(), 'closed': []}, token='zly')
        check(status == 403, 'zły token sesji: 403')
        status, body = save(ctx, {'week': week(open_days=()), 'closed': []})
        check(status == 400 and 'Przynajmniej jeden dzień' in body['message'], 'wszystkie dni zamknięte: odrzucone (' + body['message'] + ')')
        status, body = save(ctx, {'week': week(start='18:00', end='08:00'), 'closed': []})
        check(status == 400 and 'zamknięcie musi być po otwarciu' in body['message'], 'zamknięcie przed otwarciem: odrzucone (' + body['message'] + ')')
        status, body = save(ctx, {'week': week(start='8', end='18'), 'closed': []})
        check(status == 400 and 'wpisz godziny' in body['message'], 'zły format godziny: odrzucony (' + body['message'] + ')')
        status, body = save(ctx, {'week': week()[:6], 'closed': []})
        check(status == 400, 'brak jednego dnia tygodnia: odrzucone')
        status, body = save(ctx, {'week': week(), 'closed': ['2026-13-40']})
        check(status == 400 and 'Nieprawidłowa data' in body['message'], 'zła data dnia wolnego: odrzucona (' + body['message'] + ')')
        status, body = save(ctx, {'week': week(), 'closed': [f'2027-01-{(i % 28) + 1:02d}' if i < 28 else f'2028-{(i // 28):02d}-{(i % 28) + 1:02d}' for i in range(201)]})
        check(status == 400, 'ponad 200 dni wolnych: odrzucone (duplikaty zlałyby się, więc różne daty)')
        check(json.loads(php("echo json_encode(d24_jobs_hours());"))['closed'] == [], 'odrzucone zapisy niczego nie zmieniły')
        status, body = save(ctx, {'week': week(open_days=(0, 1, 2, 3, 4, 5), **{'5': {'open': True, 'from': '10:00', 'to': '14:00'}}), 'closed': ['2026-12-25', '2026-12-24', '2026-12-25']})
        check(status == 200 and 'sob. 10:00–14:00' in body['message'] and 'dni wolne: 2' in body['message'], 'poprawny zapis (sobota 10–14, 2 dni wolne bez duplikatu): ' + body['message'])
        saved = json.loads(php("echo json_encode(d24_jobs_hours());"))
        check(saved['closed'] == ['2026-12-24', '2026-12-25'] and saved['week'][5] == {'open': True, 'from': '10:00', 'to': '14:00'} and saved['week'][6]['open'] is False, 'zapisane godziny: dni wolne posortowane, sobota otwarta')

        # --- te same zasady w terminie automatycznym ---
        freeze(f'{FRIDAY} 11:00:00')
        _, due = create('Z otwartą sobotą')
        check(due == '2026-12-05 14:00:00', 'sobota otwarta 10–14: piątek + 1 = sobota, a godzina 17:00 skrócona do zamknięcia 14:00: ' + due)
        freeze('2026-12-23 10:00:00')
        _, due = create('Przed świętami')
        check(due == '2026-12-26 14:00:00', 'dni wolne (24, 25.12) przeskakują: środa 23.12 + 1 = sobota 26.12 (otwarta 10–14), godzina 14:00: ' + due)
        set_hours(week(open_days=(0, 1, 2, 3, 4), end='16:00'), ['2026-12-07'])
        freeze(f'{FRIDAY} 11:00:00')
        _, due = create('Wcześniejsze zamknięcie')
        check(due == '2026-12-08 16:00:00', 'poniedziałek 7.12 wolny, zamknięcie o 16:00: piątek + 1 = wtorek 16:00 (nie 17:00): ' + due)
        date_only = php("echo d24_jobs_due(array('due_date' => '2026-12-09'), null), '|', d24_jobs_due(array('due_date' => '2026-12-06'), null);")
        check(date_only == '2026-12-09 16:00:00|2026-12-06 17:00:00', 'termin z samą datą: w dniu otwartym godzina mieści się w godzinach pracy, w dniu zamkniętym zostaje 17:00: ' + date_only)
        none_open = php("$h = array('week' => array_fill(0, 7, array('open' => false, 'from' => '08:00', 'to' => '18:00')), 'closed' => array()); var_dump(d24_jobs_open_days_after('2026-12-04', 1, $h));")
        check(none_open == 'NULL', 'gdyby żaden dzień nie był otwarty, funkcja nie zapętla się (zostaje dzień kalendarzowy)')

        # --- aplikacja: przyciski terminu ---
        set_hours(week())
        freeze(f'{FRIDAY} 17:30:00')
        job_id, _ = create('Zlecenie na piątek wieczór')
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
        missing = []
        page.on('response', lambda r: missing.append(f'{r.status} {r.url.split("/drukulator/")[-1]}') if r.status >= 400 else None)

        def parse(value):
            return value.replace('T', ' ')

        def due_in_form():
            return parse(page.input_value('#drawer input[name=due]'))

        def open_new():
            page.goto(base + '/drukulator/produkcja/')
            page.wait_for_selector('#newBtn, [data-open=new], #addBtn', state='attached')
            page.evaluate("document.querySelector('#newBtn, [data-open=new], #addBtn').click()")
            page.wait_for_selector('#drawer:not([hidden]) input[name=due]')

        open_new()
        labels = page.locator('#drawer [data-new-due]').all_inner_texts()
        check(labels == ['Za 2 godz.', 'Pon 10:00'], 'w piątek wieczorem przycisk „Jutro” pokazuje poniedziałek: ' + str(labels))
        page.click('#drawer [data-new-due="120"]')
        value = due_in_form()
        check('2026-12-07 09:30' <= value <= '2026-12-07 09:45', 'piątek 17:30 + 2 godz. pracy = poniedziałek ok. 9:30 (30 min piątku + 90 min poniedziałku): ' + value)
        check(page.inner_text('#newHoursNote') == '', 'termin w godzinach otwarcia nie ma ostrzeżenia')
        page.click('#drawer [data-new-due="tomorrow"]')
        check(due_in_form() == '2026-12-07 10:00', 'przycisk „Pon 10:00” ustawia poniedziałek 10:00: ' + due_in_form())
        page.fill('#drawer input[name=due]', '2026-12-05T20:00')
        page.wait_for_function("document.querySelector('#newHoursNote').textContent.length > 0")
        check(page.inner_text('#newHoursNote') == 'Drukarnia jest wtedy zamknięta (sobota).', 'sobota 20:00 wpisana ręcznie: podpowiedź o zamkniętej drukarni: ' + page.inner_text('#newHoursNote'))
        page.fill('#drawer input[name=due]', '2026-12-04T20:00')
        page.wait_for_function("document.querySelector('#newHoursNote').textContent.includes('8:00–18:00')")
        check(page.inner_text('#newHoursNote') == 'Poza godzinami otwarcia (8:00–18:00).', 'piątek 20:00: podpowiedź o godzinach: ' + page.inner_text('#newHoursNote'))
        page.screenshot(path=str(w.tmp / 'nowe-zlecenie-godziny.png'))

        # karta zlecenia: +1 godz. z terminu piątek 17:30
        page.goto(base + '/drukulator/produkcja/')
        page.wait_for_selector(f'.ticket[data-id="{job_id}"]')
        php("global $wpdb; $id = " + json.dumps(job_id) + "; $wpdb->update(drukulator_orders_table_name(), array('due_date' => '2026-12-04'), array('order_id' => $id)); $wpdb->update(d24_jobs_table('s'), array('due_at' => '2026-12-04 17:30:00'), array('order_id' => $id));")
        page.reload()
        page.wait_for_selector(f'.ticket[data-id="{job_id}"]')
        page.click(f'.ticket[data-id="{job_id}"]')
        page.wait_for_selector('#drawer:not([hidden]) input[data-field=due]')
        check(page.input_value('#drawer input[data-field=due]') == '2026-12-04T17:30', 'karta pokazuje termin piątek 17:30')
        check(page.inner_text('#zHoursNote') == '', 'termin w godzinach otwarcia: bez podpowiedzi')
        page.click('#drawer [data-plus="60"]')
        page.wait_for_function("document.querySelector('#drawer input[data-field=due]').value === '2026-12-07T08:30'")
        check(True, 'karta: piątek 17:30 + 1 godz. = poniedziałek 8:30 (pół godziny piątku + pół poniedziałku)')
        page.click('#drawer [data-plus="30"]')
        page.wait_for_function("document.querySelector('#drawer input[data-field=due]').value === '2026-12-07T09:00'")
        page.click('#drawer [data-tomorrow]')
        page.wait_for_function("document.querySelector('#drawer input[data-field=due]').value === '2026-12-07T10:00'")
        check(page.inner_text('#drawer [data-tomorrow]') == 'Pon 10:00', 'przycisk „Jutro” w karcie też pokazuje poniedziałek')
        check(w.db().execute('SELECT due_at FROM wp_drukulator_jobs WHERE order_id=?', (job_id,)).fetchone()[0] == '2026-12-07 10:00:00', 'termin zapisał się na serwerze')
        page.fill('#drawer input[data-field=due]', '2026-12-06T09:00')
        page.wait_for_function("document.querySelector('#zHoursNote').textContent.length > 0")
        check(page.inner_text('#zHoursNote') == 'Drukarnia jest wtedy zamknięta (niedziela).', 'niedziela wpisana ręcznie zostaje, z podpowiedzią: ' + page.inner_text('#zHoursNote'))
        page.wait_for_function("document.querySelector('#drawer input[data-field=due]').value === '2026-12-06T09:00'")
        page.wait_for_timeout(1600)
        check(w.db().execute('SELECT due_at FROM wp_drukulator_jobs WHERE order_id=?', (job_id,)).fetchone()[0] == '2026-12-06 09:00:00', 'ręczny termin w niedzielę zapisuje się bez zmian (człowiek ma ostatnie słowo)')

        # sobota rano: zamknięte
        freeze(f'{SATURDAY} 11:00:00')
        open_new()
        labels = page.locator('#drawer [data-new-due]').all_inner_texts()
        check(labels[1] == 'Pon 10:00', 'w sobotę „Jutro” to poniedziałek (niedziela też zamknięta): ' + str(labels))
        page.click('#drawer [data-new-due="120"]')
        value = due_in_form()
        check('2026-12-07 10:00' <= value <= '2026-12-07 10:15', 'sobota 11:00 + 2 godz. = poniedziałek 10:00 (od otwarcia 8:00): ' + value)

        # zwykły dzień: bez zmian względem dawnego zachowania
        freeze(f'{TUESDAY} 12:00:00')
        open_new()
        labels = page.locator('#drawer [data-new-due]').all_inner_texts()
        check(labels == ['Za 2 godz.', 'Jutro 10:00'], 'we wtorek „Jutro 10:00” jak dawniej: ' + str(labels))
        page.click('#drawer [data-new-due="120"]')
        value = due_in_form()
        check('2026-12-08 14:00' <= value <= '2026-12-08 14:15', 'wtorek 12:00 + 2 godz. = 14:00: ' + value)
        page.click('#drawer [data-new-due="tomorrow"]')
        check(due_in_form() == '2026-12-09 10:00', 'jutro 10:00 = środa 10:00')

        # --- karta godzin w ustawieniach ---
        page.goto(base + '/drukulator/produkcja/')
        page.wait_for_selector('#settingsBtn:not([hidden])')
        page.click('#settingsBtn')
        page.wait_for_selector('#hoursCard')
        rows = page.locator('#hoursCard .hrow')
        check(rows.count() == 7 and 'Poniedziałek' in rows.nth(0).inner_text() and 'Niedziela' in rows.nth(6).inner_text(), 'karta godzin: 7 dni od poniedziałku')
        check(page.locator('#hoursCard .hrow').nth(5).locator('input[type=time]').first.is_disabled(), 'zamknięty dzień ma wyłączone godziny')
        page.locator('#hoursCard .hrow').nth(5).locator('input[data-h=open]').check()
        sat_from = page.locator('#hoursCard .hrow').nth(5).locator('input[data-h=from]')
        check(sat_from.is_enabled(), 'po zaznaczeniu soboty godziny się odblokowują')
        sat_from.fill('09:00')
        page.locator('#hoursCard .hrow').nth(5).locator('input[data-h=to]').fill('13:00')
        page.fill('#hoursClosedDate', '2026-12-24')
        page.click('[data-hours-add]')
        page.fill('#hoursClosedDate', '2026-12-31')
        page.click('[data-hours-add]')
        page.fill('#hoursClosedDate', '2026-12-24')
        page.click('[data-hours-add]')
        check(page.locator('#hoursClosed .chip').count() == 2 and '24.12.2026' in page.inner_text('#hoursClosed'), 'dni wolne dodane z listy (bez duplikatu), posortowane')
        page.click('[data-hours-del="2026-12-31"]')
        check(page.locator('#hoursClosed .chip').count() == 1, 'dzień wolny można usunąć')
        page.screenshot(path=str(w.tmp / 'ustawienia-godziny.png'), full_page=True)
        page.click('[data-hours-save]')
        page.wait_for_selector('.toast:has-text("Godziny otwarcia zapisane")')
        saved = json.loads(php("echo json_encode(d24_jobs_hours());"))
        check(saved['week'][5] == {'open': True, 'from': '09:00', 'to': '13:00'} and saved['closed'] == ['2026-12-24'], 'karta zapisała sobotę 9–13 i dzień wolny 24.12: ' + json.dumps(saved))
        page.locator('#hoursCard .hrow').nth(4).locator('input[data-h=to]').fill('')
        page.click('[data-hours-save]')
        page.wait_for_selector('.toast:has-text("wpisz godziny")')
        check(json.loads(php("echo json_encode(d24_jobs_hours());"))['week'][4]['to'] == '18:00', 'puste pole godziny: komunikat, nic się nie zapisało')

        # telefon
        phone = browser.new_context(extra_http_headers=full, viewport={'width': 390, 'height': 800}, timezone_id='Europe/Warsaw').new_page()
        phone.goto(base + '/drukulator/produkcja/')
        phone.wait_for_selector('#settingsBtn:not([hidden])')
        phone.click('#settingsBtn')
        phone.wait_for_selector('#hoursCard')
        over = phone.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
        check(not over, 'karta godzin mieści się na telefonie bez przewijania w poziomie')
        phone.locator('#hoursCard').scroll_into_view_if_needed()
        phone.screenshot(path=str(w.tmp / 'ustawienia-godziny-telefon.png'))
        check(not errors, 'aplikacja bez błędów JS: ' + str(errors))
        unexpected = [m for m in missing if not m.startswith('400 produkcja/api.php') and not m.startswith('404 js/calculators.js')]   # 400: pusta godzina w teście; calculators.js nie ma w atrapie strony
        check(not unexpected, 'strona nie dostaje innych błędów 4xx: ' + str(sorted(set(unexpected))))
        browser.close()


if __name__ == '__main__':
    w.main(run)
