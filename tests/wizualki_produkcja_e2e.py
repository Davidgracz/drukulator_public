"""Wizualki ↔ Produkcja: powiązanie wizualizacji ze zleceniem, grafiki ze zlecenia w edytorze, przejścia w obie strony.

Działa na prawdziwym PHP (php -S) z prawdziwym kodem Produkcji (zlecenia, pliki, dziennik) na atrapie WordPressa
(tests/wizualki_stub: SQLite, poczta do pliku). Sprawdza: uprawnienia (wizualizacje + zlecenia), listę i wyszukiwanie zleceń,
pliki zlecenia (miniatury, EXIF, rozpoznawanie po zawartości), zapis z powiązaniem, wpisy w historii zlecenia,
sekcję „Wizualizacje” w karcie zlecenia, znacznik na tablicy, wejścia ?order= w obu aplikacjach, wybór zlecenia w edytorze,
usunięte zlecenie oraz aktualizację bazy z wersji 1.0.
Użycie: python3 tests/wizualki_produkcja_e2e.py"""
import io
import json
import sqlite3
import sys
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wizualki_e2e as w  # noqa: E402

check = w.check

USER = "array('id'=>7,'username'=>'dawid','display_name'=>'Dawid Gracz','permissions'=>array('proofs_manage','orders_view','orders_production'),'is_admin'=>false)"


def jpeg_bytes(size=(800, 600), color=(40, 120, 200)):
    buf = io.BytesIO()
    Image.new('RGB', size, color).save(buf, 'JPEG', quality=88)
    return buf.getvalue()


def make_order_files(order_id):
    folder = w.stub / 'files' / order_id
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'logo.png').write_bytes((w.tmp / 'logo.png').read_bytes())
    photo = Image.new('RGB', (400, 200), (200, 60, 60))
    ImageDraw.Draw(photo).rectangle((0, 0, 60, 60), fill=(255, 255, 255))   # biały róg: po obrocie EXIF ma być w prawym górnym
    exif = Image.Exif()
    exif[0x0112] = 6   # obrót o 90° w prawo
    photo.save(folder / 'zdjecie.jpg', exif=exif, quality=90)
    (folder / 'projekt.pdf').write_bytes(b'%PDF-1.4 test')
    (folder / 'falsz.png').write_text('to wcale nie jest obraz')
    (folder / 'ikona.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" width="120" height="120"><circle cx="60" cy="60" r="50" fill="#0a0"/></svg>')
    names = [('logo.png', 'logo klienta.png'), ('zdjecie.jpg', 'zdjęcie z telefonu.jpg'), ('projekt.pdf', 'projekt.pdf'), ('falsz.png', 'falsz.png'), ('ikona.svg', 'ikona.svg')]
    w.php_cli("$o = " + json.dumps(order_id) + "; foreach (" + json.dumps(names, ensure_ascii=False) + " as $n) { d24_jobs_register_file($o, $n[0], $n[1], (int) filesize(d24_jobs_dir($o) . '/' . $n[0]), 'klient', 'Klient'); }")


def job_log(order_id):
    con = w.db()
    return [dict(r) for r in con.execute('SELECT actor_name, message FROM wp_drukulator_job_log WHERE order_id=? ORDER BY id', (order_id,))]


def run(base):
    api = base + '/drukulator/wizualki/api.php'
    jobs_api = base + '/drukulator/produkcja/api.php'
    ids = json.loads(w.php_cli(
        "d24_jobs_install(); $u = " + USER + ";"
        "$mk = function ($name, $email, $title) use ($u) { $r = d24_jobs_create(array('customer_name' => $name, 'customer_email' => $email, 'items' => array(array('title' => $title, 'price' => '100', 'qty' => 1)), 'total' => '100'), $u); return $r[3]['order_id']; };"
        "echo json_encode(array('a' => $mk('Kinderland', 'k@example.com', 'Koszulki z nadrukiem'), 'b' => $mk('Hotel Neptun', '', 'Ulotki A5'), 'c' => $mk('Stary Klient', '', 'Plakaty')));"))
    a, b, c = ids['a'], ids['b'], ids['c']
    con = sqlite3.connect(w.stub / 'db.sqlite')
    con.execute("UPDATE wp_drukulator_orders SET status='cancelled' WHERE order_id=?", (c,))
    con.commit()
    con.close()
    make_order_files(a)

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        full = browser.new_context(extra_http_headers={'Cookie': 'staff=full'}, viewport={'width': 1400, 'height': 1000})
        proofs_only = browser.new_context(viewport={'width': 1400, 'height': 1000})            # tylko proofs_manage
        orders_only = browser.new_context(extra_http_headers={'Cookie': 'staff=noperm'})     # tylko orders_view
        anon = browser.new_context(extra_http_headers={'Cookie': 'staff=off'})

        # --- uprawnienia ---
        me = full.request.get(api).json()['me']
        check(me['can_orders'] is True, 'konto z zleceniami ma can_orders')
        check(proofs_only.request.get(api).json()['me']['can_orders'] is False, 'konto tylko z wizualkami nie ma can_orders')
        check(proofs_only.request.get(api + '?action=orders').status == 403, 'lista zleceń bez dostępu do zleceń: 403')
        check(proofs_only.request.get(api + '?action=order&order_id=' + a).status == 403, 'zlecenie bez dostępu do zleceń: 403')
        check(orders_only.request.get(api + '?action=orders').status == 403, 'lista zleceń bez uprawnienia do wizualek: 403')
        check(anon.request.get(api + '?action=orders').status == 401, 'lista zleceń wylogowanemu: 401')

        # --- lista i wyszukiwanie zleceń ---
        listed = full.request.get(api + '?action=orders').json()['orders']
        found = {o['id']: o for o in listed}
        check(a in found and b in found and c not in found, 'bez frazy: zlecenia z tablicy, bez anulowanych')
        check(found[a]['number'] == '26.12_001' or found[a]['number'].startswith('26.12_'), 'zlecenie ma numer z Produkcji: ' + found[a]['number'])
        check(found[a]['customer_name'] == 'Kinderland' and found[a]['files'] == 5, 'karta zlecenia: klient i liczba plików')
        by_name = [o['id'] for o in full.request.get(api + '?action=orders&q=neptun').json()['orders']]
        check(by_name == [b], 'szukanie po kliencie bez względu na wielkość liter: ' + str(by_name))
        archived = [o['id'] for o in full.request.get(api + '?action=orders&q=Stary').json()['orders']]
        check(archived == [c], 'wpisanie frazy znajduje też zakończone zlecenia')
        check(full.request.get(api + '?action=orders&q=zzzzzz').json()['orders'] == [], 'brak wyników dla nieistniejącej frazy')

        # --- pliki zlecenia ---
        detail = full.request.get(api + '?action=order&order_id=' + a).json()
        files = {f['name']: f for f in detail['files']}
        check(files['logo klienta.png']['image'] and files['ikona.svg']['image'], 'PNG i SVG da się wstawić do edytora')
        check(not files['projekt.pdf']['image'] and files['projekt.pdf']['reason'] == 'format', 'PDF oznaczony jako nie do podglądu')
        check(detail['proofs'] == [], 'zlecenie bez wizualizacji ma pustą listę')
        check(full.request.get(api + '?action=order&order_id=NIE-MA').status == 404, 'nieznane zlecenie: 404')
        fid = {f['name']: f['id'] for f in detail['files']}
        of = base + '/drukulator/wizualki/order-file.php'
        r = full.request.get(f"{of}?id={fid['logo klienta.png']}")
        check(r.status == 200 and r.headers['content-type'] == 'image/png' and r.body() == (w.tmp / 'logo.png').read_bytes(), 'oryginał PNG wraca bez zmian i z właściwym typem')
        check(r.headers.get('content-security-policy') == 'sandbox' and r.headers.get('x-content-type-options') == 'nosniff', 'plik zlecenia serwowany w piaskownicy')
        thumb = Image.open(io.BytesIO(full.request.get(f"{of}?id={fid['logo klienta.png']}&thumb=1").body()))
        check(max(thumb.size) == 240 and thumb.mode == 'RGBA', f'miniatura PNG 240 px z przezroczystością: {thumb.size} {thumb.mode}')
        rot = Image.open(io.BytesIO(full.request.get(f"{of}?id={fid['zdjęcie z telefonu.jpg']}&thumb=1").body())).convert('RGB')
        check(rot.size == (120, 240), f'miniatura uwzględnia obrót EXIF (400×200 → pionowa): {rot.size}')
        corner = rot.getpixel((rot.size[0] - 8, 8))
        check(corner[0] > 220 and corner[1] > 220 and corner[2] > 220, 'biały róg po obrocie jest w prawym górnym rogu: ' + str(corner))
        svg = full.request.get(f"{of}?id={fid['ikona.svg']}&thumb=1")
        check(svg.status == 200 and svg.headers['content-type'] == 'image/svg+xml', 'SVG jako miniatura: oryginał')
        check(full.request.get(f"{of}?id={fid['projekt.pdf']}").status == 415, 'PDF nie jest obrazem: 415')
        check(full.request.get(f"{of}?id={fid['falsz.png']}").status == 415, 'plik z rozszerzeniem .png, ale bez obrazu w środku: 415')
        check(full.request.get(f"{of}?id=99999").status == 404, 'nieznany plik: 404')
        check(proofs_only.request.get(f"{of}?id={fid['logo klienta.png']}").status == 403, 'plik zlecenia bez dostępu do zleceń: 403')
        check(anon.request.get(f"{of}?id={fid['logo klienta.png']}").status == 401, 'plik zlecenia wylogowanemu: 401')

        # --- zapis z powiązaniem (API) ---
        def save(ctx, **fields):
            form = {'action': 'save', 'csrf': 'tok-test', 'id': '0', 'title': 'Test', 'customer_name': '', 'customer_email': '', 'order_ref': '', 'order_id': '', 'kind': 'image',
                    'image': {'name': 'w.jpg', 'mimeType': 'image/jpeg', 'buffer': jpeg_bytes()}}
            form.update(fields)
            r = ctx.request.post(api, multipart=form)
            return r.status, r.json()
        status, out = save(full, title='Ulotki dla hotelu', order_id='NIE-MA')
        check(status == 422 and 'Nie znaleziono tego zlecenia' in out['message'], 'nieznane zlecenie przy zapisie: 422')
        status, out = save(proofs_only, title='Podszyt', order_id=a)
        check(status == 403 and 'dostępu do zleceń' in out['message'], 'bez dostępu do zleceń nie da się powiązać wizualizacji: 403')
        check(w.proofs() == [], 'nieudane zapisy niczego nie zostawiły w bazie')
        status, out = save(full, title='Ulotki dla hotelu', order_id=b, order_ref='cokolwiek')
        check(status == 200, 'zapis powiązany ze zleceniem: ' + str(out))
        first = w.proofs()[0]
        number_b = found[b]['number']
        check(first['order_id'] == b and first['order_ref'] == number_b, 'order_ref pochodzi z numeru zlecenia, a nie z wpisanego tekstu: ' + first['order_ref'])
        check(any('przypisana do zlecenia' in e['message'] and 'Ulotki dla hotelu' in e['message'] and e['actor_name'] == 'Dawid Gracz' for e in job_log(b)), 'w historii zlecenia jest wpis o przypisaniu')
        summary = [p for p in full.request.get(api).json()['proofs'] if p['id'] == first['id']][0]
        check(summary['order_id'] == b, 'lista wizualizacji zna id zlecenia')
        # zmiana tytułu bez order_id w żądaniu nie rozłącza zlecenia
        r = full.request.post(api, data={'action': 'save', 'csrf': 'tok-test', 'id': first['id'], 'title': 'Ulotki hotel', 'customer_email': 'h@example.com', 'order_ref': 'x', 'kind': 'image'})
        check(r.status == 200 and w.proofs()[0]['order_id'] == b and w.proofs()[0]['order_ref'] == number_b, 'żądanie bez order_id zostawia powiązanie')
        r = full.request.post(api, data={'action': 'save', 'csrf': 'tok-test', 'id': first['id'], 'title': 'Ulotki hotel', 'customer_email': 'h@example.com', 'order_ref': 'ręczny numer 7', 'order_id': '', 'kind': 'image'})
        check(r.status == 200 and w.proofs()[0]['order_id'] == '' and w.proofs()[0]['order_ref'] == 'ręczny numer 7', 'pusty order_id odpina zlecenie i zostawia wpisany numer')
        check(any('odpięta od zlecenia' in e['message'] for e in job_log(b)), 'w historii zlecenia jest wpis o odpięciu')
        r = proofs_only.request.post(api, data={'action': 'save', 'csrf': 'tok-test', 'id': first['id'], 'title': 'Ulotki hotel', 'order_id': a, 'kind': 'image'})
        check(r.status == 403, 'bez dostępu do zleceń nie da się podpiąć istniejącej wizualizacji')
        r = full.request.post(api, data={'action': 'delete', 'csrf': 'tok-test', 'id': first['id']})
        check(r.status == 200 and w.proofs() == [], 'usunięcie wizualizacji')

        errors = []

        def watch(page):
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.on('dialog', lambda d: d.accept())   # „Porzucić niezapisane zmiany?”
            return page

        # --- z Produkcji: karta zlecenia → nowa wizualizacja ---
        page = watch(full.new_page())
        page.goto(base + f'/drukulator/produkcja/?order={a}')
        page.wait_for_selector('#drawer:not([hidden]) #zProofs')
        check('?order=' not in page.url, 'adres po otwarciu zlecenia jest czyszczony z ?order=')
        check('Nie ma jeszcze wizualizacji' in page.inner_text('#zProofs'), 'karta zlecenia: brak wizualizacji')
        check(page.locator('header a[href="../wizualki/"]').count() == 1, 'nagłówek Produkcji ma link do Wizualek')
        href = page.get_attribute('#zProofs a:has-text("Nowa wizualizacja koszulek")', 'href')
        check(href == f'../wizualki/?order={a}&new=tshirt', 'przycisk prowadzi do edytora ze zleceniem: ' + str(href))
        page.click('#zProofs a:has-text("Nowa wizualizacja koszulek")')
        page.wait_for_selector('.ed-canvas')
        page.wait_for_selector('#oFiles .ofgrid li')
        check(page.input_value('#fTitle') == 'Koszulki z nadrukiem' and page.input_value('#fName') == 'Kinderland' and page.input_value('#fEmail') == 'k@example.com', 'dane zlecenia uzupełniły formularz')
        check(found[a]['number'] in page.inner_text('#orderBox') and page.locator('#fRef').count() == 0, 'blok zlecenia pokazuje powiązanie zamiast pola numeru')
        check('?order=' not in page.url, 'adres edytora jest czyszczony z ?order=')
        check(page.locator('#oFiles .ofgrid li').count() == 5, 'panel pokazuje 5 plików zlecenia')
        page.wait_for_function('document.querySelector("#oFiles .ofgrid li img") && document.querySelector("#oFiles .ofgrid li img").naturalWidth > 0')
        check(True, 'miniatury plików się wczytują')
        heights = page.evaluate('[...document.querySelectorAll("#oFiles .th img")].map(i => Math.round(i.getBoundingClientRect().height))')
        check(heights and max(heights) <= 84, f'miniatury mieszczą się w kafelku (wysokości {heights})')
        check(page.locator('#oFiles li.off').count() == 1 and 'PDF' in page.inner_text('#oFiles li.off'), 'PDF jest wyszarzony z podpowiedzią')
        page.click('#oFiles li:has-text("logo klienta.png") [data-act=useFile]')
        page.wait_for_selector('.ed-layers li:not(.ed-empty)')
        check(page.locator('.ed-layers li:not(.ed-empty)').count() == 1, 'grafika ze zlecenia trafiła na koszulkę jako warstwa')
        page.click('#oFiles li:has-text("falsz.png") [data-act=useFile]')
        page.wait_for_selector('.toast.err')
        check('415' in page.inner_text('.toasts') and page.locator('.ed-layers li:not(.ed-empty)').count() == 1, 'plik, który nie jest obrazem, daje błąd i nic nie dodaje')
        page.screenshot(path=str(w.tmp / 'zlecenie-w-edytorze.png'))
        page.click('[data-act=save]')
        page.wait_for_selector('.dhead h1:has-text("Koszulki z nadrukiem")', timeout=15000)
        row = w.proofs()[0]
        check(row['order_id'] == a and row['order_ref'] == found[a]['number'] and row['kind'] == 'tshirt', 'zapisana wizualizacja jest powiązana ze zleceniem')
        spec = json.loads(w.versions(row['id'])[0]['spec'])
        check(len(spec['front']) == 1 and spec['front'][0]['t'] == 'img', 'opis edytora ma grafikę ze zlecenia')
        check(page.locator('.dmeta a').count() == 1 and page.get_attribute('.dmeta a', 'href') == f'../produkcja/?order={a}', 'szczegóły: numer zlecenia jest linkiem do Produkcji')

        # --- wysyłka i odpowiedź klienta trafiają do historii zlecenia ---
        page.click('[data-act=send]')
        page.wait_for_selector('#sendDlg[open]')
        page.click('#sendGo')
        page.wait_for_function('!document.querySelector("#sendDlg").open')
        check(any('wysłana do klienta' in e['message'] and '(wersja 1)' in e['message'] for e in job_log(a)), 'wysyłka zapisana w historii zlecenia')
        token = w.proofs()[0]['token']
        client = browser.new_context(viewport={'width': 420, 'height': 900})
        cp = watch(client.new_page())
        cp.goto(base + f'/drukulator/wizualka.php?t={token}&a=ok')
        cp.wait_for_selector('#panel-ok.open')
        cp.click('#panel-ok .send')
        cp.wait_for_selector('.banner.ok:has-text("zaakceptowana")')
        check(any(e['actor_name'] == 'Klient' and 'klient zaakceptował' in e['message'] for e in job_log(a)), 'akceptacja klienta zapisana w historii zlecenia jako „Klient”')

        # --- z wizualki z powrotem do zlecenia ---
        page.reload()
        page.wait_for_selector('.dactions a:has-text("Otwórz zlecenie w Produkcji")')
        page.click('.dactions a:has-text("Otwórz zlecenie w Produkcji")')
        page.wait_for_selector('#drawer:not([hidden]) #zProofs')
        text = page.inner_text('#zProofs')
        check('Zaakceptowana' in text and 'Koszulki z nadrukiem' in text, 'karta zlecenia pokazuje wizualizację ze statusem: ' + text.replace('\n', ' | '))
        check(page.locator('#zProofs a[href^="../wizualki/?id="]').count() == 1, 'karta zlecenia linkuje do wizualizacji')
        hist = page.inner_text('#zHist')
        check('przypisana do zlecenia' in hist and 'wysłana do klienta' in hist and 'klient zaakceptował' in hist, 'historia zlecenia w Produkcji pokazuje przebieg wizualizacji')
        page.locator('#zProofs').scroll_into_view_if_needed()
        page.screenshot(path=str(w.tmp / 'karta-zlecenia.png'))
        page.click('#zProofs a[href^="../wizualki/?id="]')
        page.wait_for_selector('.dhead h1:has-text("Koszulki z nadrukiem")')
        check(True, 'link z karty zlecenia otwiera wizualizację')

        # --- tablica i API Produkcji ---
        board = full.request.get(jobs_api).json()['jobs']
        mark = [j for j in board if j['id'] == a][0]['proof']
        check(mark == {'count': 1, 'status': 'approved'}, 'kafelek zlecenia na tablicy ma stan wizualki: ' + json.dumps(mark))
        check([j for j in board if j['id'] == b][0]['proof'] is None, 'zlecenie bez wizualizacji nie ma znacznika')
        job = full.request.get(jobs_api + '?action=job&order_id=' + a).json()['job']
        check(job['proofs_can'] is True and len(job['proofs']) == 1 and 'token' not in job['proofs'][0], 'szczegóły zlecenia: lista wizualizacji bez tokenu klienta')
        job_o = orders_only.request.get(jobs_api + '?action=job&order_id=' + a).json()['job']
        check(job_o['proofs_can'] is False and job_o['proofs'] == [], 'konto bez uprawnienia do wizualek nie dostaje ich w szczegółach zlecenia')
        board_o = orders_only.request.get(jobs_api).json()['jobs']
        check(all(j['proof'] is None for j in board_o), 'konto bez uprawnienia do wizualek nie dostaje znaczników na tablicy')
        page.goto(base + '/drukulator/produkcja/')
        page.wait_for_selector(f'.ticket[data-id="{a}"]')
        tag = page.inner_text(f'.ticket[data-id="{a}"] .tag.proof')
        check('klient OK' in tag, 'kafelek na tablicy pokazuje „Wizualka: klient OK”: ' + tag)
        page.screenshot(path=str(w.tmp / 'tablica.png'))
        page_o = watch(orders_only.new_page())
        page_o.goto(base + '/drukulator/produkcja/')
        page_o.wait_for_selector(f'.ticket[data-id="{a}"]')
        check(page_o.locator('.tag.proof').count() == 0 and page_o.locator('header a[href="../wizualki/"]').count() == 0, 'bez uprawnienia: brak znaczników i linku do Wizualek')
        page_o.goto(base + f'/drukulator/produkcja/?order={a}')
        page_o.wait_for_selector('#drawer:not([hidden]) .d-body')
        check(page_o.locator('#zProofs').count() == 0, 'bez uprawnienia: karta zlecenia nie ma sekcji wizualizacji')
        page.goto(base + '/drukulator/produkcja/?order=NIE-MA')
        page.wait_for_selector('#toasts .toast, .toast', timeout=8000)
        check(page.locator('#drawer[hidden]').count() == 1, 'nieznane zlecenie z adresu: komunikat i zamknięta karta')

        # --- w Wizualkach: wybór zlecenia z listy ---
        pg = watch(full.new_page())
        pg.goto(base + '/drukulator/wizualki/')
        pg.wait_for_selector('#plist .item')
        check('zlecenie ' + found[a]['number'] in pg.inner_text('#plist'), 'lista wizualizacji pokazuje numer zlecenia')
        pg.click('#newTshirt')
        pg.wait_for_selector('.ed-canvas')
        pg.fill('#fTitle', 'Własna nazwa')
        pg.fill('#fRef', 'luzem 5')
        pg.click('[data-act=pickOrder]')
        pg.wait_for_selector('#orderDlg[open]')
        pg.wait_for_function('document.querySelectorAll("#orderList button").length >= 2')
        pg.fill('#orderQ', 'Neptun')
        pg.wait_for_function('document.querySelectorAll("#orderList button").length === 1')
        check('Hotel Neptun' in pg.inner_text('#orderList'), 'okno wyboru filtruje zlecenia')
        pg.fill('#orderQ', 'Stary')
        pg.wait_for_function('document.querySelectorAll("#orderList button").length === 1 && document.querySelector("#orderList button").innerText.includes("Plakaty")')
        check(True, 'okno wyboru znajduje też zakończone zlecenie')
        pg.fill('#orderQ', 'Neptun')
        pg.wait_for_function('document.querySelectorAll("#orderList button").length === 1 && document.querySelector("#orderList button").innerText.includes("Ulotki")')
        pg.click('#orderList button')
        pg.wait_for_selector('#orderBox .linked')
        check(found[b]['number'] in pg.inner_text('#orderBox'), 'wybrane zlecenie widać w bloku zlecenia')
        check(pg.input_value('#fTitle') == 'Własna nazwa' and pg.input_value('#fName') == 'Hotel Neptun', 'wpisana nazwa zostaje, puste pola uzupełnia zlecenie')
        check('nie ma jeszcze plików' in pg.inner_text('#oFiles'), 'zlecenie bez plików: podpowiedź w panelu')
        pg.click('#orderBox [data-act=unlink]')
        pg.wait_for_selector('#fRef')
        check(pg.input_value('#fRef') == found[b]['number'] and pg.locator('#oFiles:not([hidden])').count() == 0, 'odpięcie przywraca pole numeru (z numerem zlecenia) i chowa panel plików')
        pg.click('[data-act=cancel]')
        pg.wait_for_selector('.panel.empty')

        # --- własny obraz z pliku zlecenia ---
        pg.goto(base + f'/drukulator/wizualki/?order={a}&new=image')
        pg.wait_for_selector('#oFiles .ofgrid li')
        check(pg.locator('#imgPreview[hidden]').count() == 1, 'na starcie brak podglądu obrazu')
        pg.click('#oFiles li:has-text("zdjęcie z telefonu.jpg") [data-act=useFile]')
        pg.wait_for_selector('#imgPreview:not([hidden])')
        pg.click('[data-act=save]')
        pg.wait_for_selector('.dhead h1:has-text("Koszulki z nadrukiem")', timeout=15000)
        image_proof = [p for p in w.proofs() if p['kind'] == 'image'][0]
        check(image_proof['order_id'] == a, 'gotowy obraz ze zlecenia zapisany z powiązaniem')
        pg.goto(base + f'/drukulator/wizualki/?order={a}')
        pg.wait_for_selector('.dhead h1')
        check(pg.locator('.dhead h1').count() == 1 and pg.locator('.ed-canvas').count() == 0, '?order= bez „new” otwiera istniejącą wizualizację zlecenia zamiast nowej')

        # --- konto bez dostępu do zleceń ---
        po = watch(proofs_only.new_page())
        po.goto(base + f'/drukulator/wizualki/?order={a}&new=tshirt')
        po.wait_for_selector('.toast.err')
        check('dostępu do zleceń' in po.inner_text('.toasts') and po.locator('.panel.empty').count() == 1, 'bez dostępu do zleceń: komunikat zamiast edytora')
        po.click('#newTshirt')
        po.wait_for_selector('.ed-canvas')
        check(po.locator('#fRef').count() == 1 and po.locator('[data-act=pickOrder]').count() == 0 and po.locator('#oFiles:not([hidden])').count() == 0, 'bez dostępu do zleceń: wolne pole numeru, bez wyboru zlecenia i plików')

        # --- usunięte zlecenie nie psuje wizualizacji ---
        con = sqlite3.connect(w.stub / 'db.sqlite')
        con.execute('DELETE FROM wp_drukulator_orders WHERE order_id=?', (a,))
        con.commit()
        con.close()
        pg.goto(base + f"/drukulator/wizualki/?id={w.proofs()[0]['id']}")
        pg.wait_for_selector('[data-act=edit]')
        pg.click('[data-act=edit]')
        pg.wait_for_selector('#orderBox .linked')
        pg.wait_for_function('document.querySelector("#orderBox").innerText.includes("nie ma już tego zlecenia")')
        check(pg.locator('#oFiles:not([hidden])').count() == 0, 'usunięte zlecenie: brak panelu plików, jest informacja')
        pg.click('[data-act=save]')
        pg.wait_for_selector('.dhead h1')
        check(w.proofs()[0]['order_id'] == a, 'zapis wizualizacji z usuniętym zleceniem zostawia powiązanie bez błędu')
        check(not errors, 'brak błędów JS na stronach: ' + '; '.join(errors[:3]))

        # --- aktualizacja bazy z wersji 1.0 ---
        w.php_cli("global $wpdb; $wpdb->query('ALTER TABLE ' . d24_proofs_table() . ' DROP COLUMN order_id'); update_option('d24_proofs_db_version', '1.0');")
        cols = [r[1] for r in w.db().execute('PRAGMA table_info(wp_drukulator_proofs)')]
        check('order_id' not in cols, 'przygotowanie: baza w układzie z wersji 1.0')
        out = w.php_cli("var_dump(d24_proofs_install()); $l = d24_proofs_list(); echo count($l), '|', $l[0]['order_id'] === '' ? 'pusty' : 'ZLE', '|', get_option('d24_proofs_db_version');")
        cols = [r[1] for r in w.db().execute('PRAGMA table_info(wp_drukulator_proofs)')]
        check('order_id' in cols and out.endswith('|pusty|1.3'), 'aktualizacja dopisuje kolumnę order_id, stare wizualizacje zostają: ' + out.replace('\n', ' '))
        check(full.request.get(api).status == 200, 'API działa po aktualizacji')

        browser.close()


if __name__ == '__main__':
    w.main(run)
