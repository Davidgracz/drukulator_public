"""Produkcja: miniatura zlecenia na kafelku i w karcie (pierwszy obraz z plików albo plik wybrany ręcznie).

Działa na prawdziwym PHP (php -S) z prawdziwym kodem Produkcji na atrapie WordPressa (tests/wizualki_stub).
Sprawdza: aktualizację bazy z wersji 1.1 (kolumna cover), wybór pliku przez automat, endpoint thumb.php (typy po zawartości,
EXIF, SVG, uprawnienia, nagłówki, ETag/304, zapis miniatury na dysku, kasowanie razem z plikiem, ochrona pamięci),
akcję „cover” (auto / none / plik, uprawnienia, cudze i nieobrazowe pliki, cofnięcie, usunięty plik wybrany ręcznie)
oraz wygląd i obsługę na tablicy i w karcie zlecenia.
Użycie: python3 tests/produkcja_cover_e2e.py"""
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


def put(order_id, storage, data=None, image=None, **save):
    folder = w.stub / 'files' / order_id
    folder.mkdir(parents=True, exist_ok=True)
    if image is not None:
        image.save(folder / storage, **save)
    else:
        (folder / storage).write_bytes(data if isinstance(data, bytes) else data.encode())


def register(order_id, names):
    w.php_cli("$o = " + json.dumps(order_id) + "; foreach (" + json.dumps(names, ensure_ascii=False) + " as $n) { d24_jobs_register_file($o, $n[0], $n[1], (int) filesize(d24_jobs_dir($o) . '/' . $n[0]), $n[2], $n[2] === 'klient' ? 'Klient' : 'Dawid Gracz'); }")


def build_files(a, c, d, other):
    logo = Image.new('RGBA', (800, 600), (0, 0, 0, 0))
    ImageDraw.Draw(logo).ellipse((40, 40, 760, 560), fill=(230, 40, 60, 255))
    photo = Image.new('RGB', (400, 200), (200, 60, 60))
    ImageDraw.Draw(photo).rectangle((0, 0, 60, 60), fill=(255, 255, 255))   # biały róg: po obrocie EXIF ma być w prawym górnym
    exif = Image.Exif()
    exif[0x0112] = 6
    put(a, 'f1.bin', b'%PDF-1.4 test')
    put(a, 'f2.bin', image=logo, format='PNG')
    put(a, 'f3.bin', image=photo, format='JPEG', exif=exif, quality=90)
    register(a, [('f1.bin', 'projekt.pdf', 'klient'), ('f2.bin', 'logo klienta.png', 'klient'), ('f3.bin', 'zdjęcie z telefonu.jpg', 'zespol')])
    put(c, 'g1.bin', b'%PDF-1.4 test')
    register(c, [('g1.bin', 'tylko-pdf.pdf', 'klient')])
    put(d, 'h1.bin', 'to wcale nie jest obraz')
    put(d, 'h2.bin', '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="120"><circle cx="60" cy="60" r="50" fill="#0a0"/></svg>')
    register(d, [('h1.bin', 'falsz.png', 'klient'), ('h2.bin', 'ikona.svg', 'klient')])
    put(other, 'o1.bin', image=Image.new('RGB', (300, 300), (20, 20, 200)), format='JPEG')
    register(other, [('o1.bin', 'cudze.jpg', 'klient')])


def file_ids(order_id):
    con = w.db()
    return {r['original_name']: r['id'] for r in con.execute('SELECT id, original_name FROM wp_drukulator_job_files WHERE order_id=? AND removed_at IS NULL', (order_id,))}


def job_log(order_id):
    return [dict(r) for r in w.db().execute('SELECT actor_name, message FROM wp_drukulator_job_log WHERE order_id=? ORDER BY id', (order_id,))]


def run(base):
    jobs_api = base + '/drukulator/produkcja/api.php'
    thumb = base + '/drukulator/produkcja/thumb.php'
    ids = json.loads(w.php_cli(
        "d24_jobs_install(); $u = " + USER + ";"
        "$mk = function ($name, $title) use ($u) { $r = d24_jobs_create(array('customer_name' => $name, 'items' => array(array('title' => $title, 'price' => '100', 'qty' => 1)), 'total' => '100'), $u); return $r[3]['order_id']; };"
        "echo json_encode(array('a' => $mk('Kinderland', 'Koszulki z nadrukiem'), 'b' => $mk('Hotel Neptun', 'Ulotki A5'), 'c' => $mk('Biuro Rachunkowe', 'Wizytówki'), 'd' => $mk('Pizzeria Roma', 'Menu'), 'o' => $mk('Inny Klient', 'Plakaty')));"))
    a, b, c, d, other = ids['a'], ids['b'], ids['c'], ids['d'], ids['o']
    build_files(a, c, d, other)

    # --- aktualizacja bazy z wersji 1.1: kolumny cover jeszcze nie ma, zlecenia już są ---
    con = sqlite3.connect(w.stub / 'db.sqlite')
    con.execute('ALTER TABLE wp_drukulator_jobs DROP COLUMN cover')
    con.commit()
    con.close()
    w.php_cli("update_option('d24_jobs_db_version', '1.1');")

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        full = browser.new_context(extra_http_headers={'Cookie': 'staff=full'}, viewport={'width': 1400, 'height': 1000})
        view_only = browser.new_context(extra_http_headers={'Cookie': 'staff=noperm'}, viewport={'width': 1400, 'height': 900})
        proofs_only = browser.new_context()
        anon = browser.new_context(extra_http_headers={'Cookie': 'staff=off'})

        board = {j['id']: j for j in full.request.get(jobs_api).json()['jobs']}
        cols = [r[1] for r in w.db().execute('PRAGMA table_info(wp_drukulator_jobs)')]
        check('cover' in cols and 'folder_id' in cols and w.php_cli("echo get_option('d24_jobs_db_version');") == w.php_cli("echo D24_JOBS_DB_VERSION;"), 'baza 1.1 → bieżąca: dopisane kolumny cover i folder_id, zlecenia zostały')
        check(len(board) == 5 and all(j['cover'] == '' for j in board.values()), 'istniejące zlecenia mają miniaturę automatyczną (pusta wartość)')

        # --- automat: pierwszy obraz z plików ---
        fa = file_ids(a)
        check(board[a]['cover_id'] == fa['logo klienta.png'], 'automat pomija PDF i bierze pierwszy obraz (logo): ' + str(board[a]['cover_id']))
        check(board[b]['cover_id'] is None, 'zlecenie bez plików nie ma miniatury')
        check(board[c]['cover_id'] is None, 'zlecenie z samym PDF nie ma miniatury')
        fd = file_ids(d)
        check(board[d]['cover_id'] == fd['falsz.png'], 'automat idzie po nazwie, a nie po zawartości (sprawdza to dopiero miniatura)')
        detail = full.request.get(jobs_api + '?action=job&order_id=' + a).json()['job']
        check([f['image'] for f in detail['files']] == [False, True, True] and detail['cover_id'] == fa['logo klienta.png'] and detail['cover'] == '', 'karta zlecenia: znacznik „image” przy plikach i bieżąca miniatura')

        # --- thumb.php ---
        t = full.request.get(f"{thumb}?id={fa['logo klienta.png']}")
        img = Image.open(__import__('io').BytesIO(t.body()))
        check(t.status == 200 and t.headers['content-type'] == 'image/png' and max(img.size) == 240 and img.mode == 'RGBA', f'miniatura PNG 240 px z przezroczystością: {t.status} {img.size} {img.mode}')
        check(t.headers.get('x-content-type-options') == 'nosniff' and t.headers.get('content-security-policy') == 'sandbox', 'miniatura w piaskownicy i z nosniff')
        check('private' in t.headers['cache-control'] and 'max-age=86400' in t.headers['cache-control'] and t.headers.get('etag'), 'miniatura może być trzymana w przeglądarce (private, ETag)')
        again = full.request.get(f"{thumb}?id={fa['logo klienta.png']}", headers={'If-None-Match': t.headers['etag']})
        check(again.status == 304 and again.body() == b'', 'ten sam ETag: 304 bez treści')
        check((w.stub / 'files' / '_thumbs' / f"{fa['logo klienta.png']}.png").is_file(), 'miniatura zapisana na dysku w folderze _thumbs')
        rot = Image.open(__import__('io').BytesIO(full.request.get(f"{thumb}?id={fa['zdjęcie z telefonu.jpg']}").body())).convert('RGB')
        check(rot.size == (120, 240), f'miniatura uwzględnia obrót EXIF (400×200 → pionowa): {rot.size}')
        corner = rot.getpixel((rot.size[0] - 8, 8))
        check(min(corner) > 220, 'biały róg po obrocie jest w prawym górnym rogu: ' + str(corner))
        svg = full.request.get(f"{thumb}?id={fd['ikona.svg']}")
        check(svg.status == 200 and svg.headers['content-type'] == 'image/svg+xml' and b'<circle' in svg.body(), 'SVG wraca bez zmian, w piaskownicy')
        check(full.request.get(f"{thumb}?id={fa['projekt.pdf']}").status == 415, 'PDF nie ma miniatury: 415')
        check(full.request.get(f"{thumb}?id={fd['falsz.png']}").status == 415, 'plik .png bez obrazu w środku: 415')
        check(full.request.get(f"{thumb}?id=99999").status == 404, 'nieznany plik: 404')
        check(full.request.get(f"{thumb}?id=abc").status == 404, 'zły identyfikator: 404')
        check(view_only.request.get(f"{thumb}?id={fa['logo klienta.png']}").status == 200, 'konto z podglądem zleceń widzi miniatury')
        check(proofs_only.request.get(f"{thumb}?id={fa['logo klienta.png']}").status == 403, 'konto bez dostępu do zleceń: 403')
        check(anon.request.get(f"{thumb}?id={fa['logo klienta.png']}").status == 401, 'wylogowany: 401')
        guard = w.php_cli("ini_set('memory_limit', '24M'); $big = sys_get_temp_dir() . '/d24-big.jpg'; $im = imagecreatetruecolor(3000, 2000); imagejpeg($im, $big); imagedestroy($im);"
                          "var_dump(d24_jobs_thumb_build($big, 'image/jpeg')); @unlink($big);")
        check(guard == 'NULL', 'za duży obraz przy małym limicie pamięci: bez miniatury zamiast błędu pamięci: ' + guard)

        # --- akcja „cover” ---
        def cover(ctx, order, value, token='tok-test'):
            r = ctx.request.post(jobs_api, data={'action': 'cover', 'order_id': order, 'value': value, 'csrf': token})
            return r.status, r.json()

        status, body = cover(full, a, str(fa['zdjęcie z telefonu.jpg']))
        board = {j['id']: j for j in full.request.get(jobs_api).json()['jobs']}
        check(status == 200 and board[a]['cover_id'] == fa['zdjęcie z telefonu.jpg'] and board[a]['cover'] == str(fa['zdjęcie z telefonu.jpg']), 'wybrany plik staje się miniaturą: ' + body['message'])
        check(job_log(a)[-1]['message'] == 'Miniatura: zdjęcie z telefonu.jpg', 'wybór miniatury zapisany w historii zlecenia')
        undo = body['log_id']
        r = full.request.post(jobs_api, data={'action': 'undo', 'order_id': a, 'log_id': str(undo), 'csrf': 'tok-test'})
        board = {j['id']: j for j in full.request.get(jobs_api).json()['jobs']}
        check(r.status == 200 and board[a]['cover_id'] == fa['logo klienta.png'] and board[a]['cover'] == '', 'cofnięcie przywraca poprzednią miniaturę')
        check(cover(full, a, str(fa['projekt.pdf']))[0] == 409, 'PDF nie może być miniaturą: 409')
        check(cover(full, a, str(file_ids(other)['cudze.jpg']))[0] == 409, 'plik z innego zlecenia nie może być miniaturą: 409')
        check(cover(full, a, '99999')[0] == 409, 'nieistniejący plik: 409')
        check(cover(full, a, 'abc')[0] == 400, 'nieprawidłowa wartość: 400')
        check(cover(view_only, a, 'none')[0] == 403, 'konto z samym podglądem nie ustawia miniatury: 403')
        check(cover(full, a, 'none', token='zly')[0] == 403, 'bez ważnego tokenu: 403')
        status, body = cover(full, a, 'none')
        board = {j['id']: j for j in full.request.get(jobs_api).json()['jobs']}
        check(status == 200 and board[a]['cover_id'] is None and board[a]['cover'] == 'none', 'wyłączona miniatura: nic na kafelku')
        status, body = cover(full, a, 'none')
        check(status == 200 and body['log_id'] == 0, 'to samo ustawienie drugi raz niczego nie zmienia')
        cover(full, a, 'auto')
        # wybrany plik zostaje usunięty: wracamy do automatu, a miniatura znika z dysku
        cover(full, a, str(fa['zdjęcie z telefonu.jpg']))
        full.request.get(f"{thumb}?id={fa['zdjęcie z telefonu.jpg']}")
        cached = w.stub / 'files' / '_thumbs' / f"{fa['zdjęcie z telefonu.jpg']}.jpg"
        check(cached.is_file(), 'miniatura zdjęcia zapisana na dysku')
        r = full.request.post(jobs_api, data={'action': 'file_remove', 'file_id': str(fa['zdjęcie z telefonu.jpg']), 'csrf': 'tok-test'})
        board = {j['id']: j for j in full.request.get(jobs_api).json()['jobs']}
        check(r.status == 200 and board[a]['cover_id'] == fa['logo klienta.png'], 'po usunięciu wybranego pliku miniaturą znów jest pierwszy obraz')
        check(not cached.exists(), 'zapisana miniatura znika razem z plikiem')
        check(full.request.get(f"{thumb}?id={fa['zdjęcie z telefonu.jpg']}").status == 404, 'usunięty plik nie ma już miniatury: 404')
        cover(full, a, 'auto')
        # plik dodany później i wybrany ręcznie
        put(a, 'f4.bin', image=Image.new('RGB', (500, 300), (10, 160, 90)), format='JPEG')
        register(a, [('f4.bin', 'nowy-projekt.jpg', 'zespol')])
        cover(full, a, str(file_ids(a)['nowy-projekt.jpg']))
        cover(full, a, 'auto')

        # --- tablica i karta ---
        page = full.new_page()
        page.goto(base + '/drukulator/produkcja/')
        page.wait_for_selector(f'.ticket[data-id="{a}"]')
        tile = page.locator(f'.ticket[data-id="{a}"]')
        page.wait_for_function("(id) => { const i = document.querySelector('.ticket[data-id=\"' + id + '\"] img.cover'); return i && i.complete && i.naturalWidth > 0; }", arg=a)
        check(tile.locator('img.cover').get_attribute('src') == f"thumb.php?id={fa['logo klienta.png']}", 'kafelek pokazuje miniaturę pierwszego obrazu')
        check(page.locator(f'.ticket[data-id="{b}"] img.cover').count() == 0 and page.locator(f'.ticket[data-id="{c}"] img.cover').count() == 0, 'zlecenia bez obrazów nie mają miniatury')
        page.wait_for_function("(id) => !document.querySelector('.ticket[data-id=\"' + id + '\"] img.cover')", arg=d)
        check(True, 'miniatura, której serwer nie umiał zrobić (fałszywy PNG), znika z kafelka')
        flags = tile.locator('img.cover').evaluate("e => [e.draggable, getComputedStyle(e).pointerEvents, e.getBoundingClientRect().width]")
        check(flags[0] is False and flags[1] == 'none' and flags[2] <= 60, 'obrazek nie przechwytuje przeciągania ani kliknięć: ' + str(flags))
        check(tile.locator('.name').inner_text().strip().startswith('26.') and tile.locator('[data-act="next"]').count() == 1, 'nazwa i przyciski kafelka nadal na miejscu')
        page.screenshot(path=str(w.tmp / 'tablica-z-miniaturami.png'))
        requests = []
        page.on('request', lambda rq: requests.append(rq.url) if 'thumb.php' in rq.url else None)
        page.wait_for_timeout(300)

        tile.locator('.name').click()
        page.wait_for_selector('#drawer:not([hidden]) #zFiles .fthumb')
        check(page.locator('#zFiles .fthumb').count() == 2, 'karta: miniatury przy dwóch obrazach (logo, nowy projekt), bez PDF-a: ' + str(page.locator('#zFiles .fthumb').count()))
        check('Miniatura na tablicy: pierwszy obraz z plików.' in page.inner_text('#zFiles') and page.locator('#zFiles [data-cover="auto"]').count() == 0, 'karta: opis automatu bez zbędnego przycisku „Automatycznie”')
        check(page.locator('#zFiles li:has-text("logo klienta") :text("miniatura na tablicy")').count() == 1, 'karta: przy logo adnotacja „miniatura na tablicy”')
        page.locator('#zFiles').scroll_into_view_if_needed()
        page.screenshot(path=str(w.tmp / 'karta-z-miniaturami.png'))
        new_id = file_ids(a)['nowy-projekt.jpg']
        page.click(f'#zFiles [data-cover="{new_id}"]')
        page.wait_for_selector('.toast:has-text("Miniatura: nowy-projekt.jpg")')
        page.wait_for_function("(src) => document.querySelector('.ticket[data-id=\"" + a + "\"] img.cover')?.getAttribute('src') === src", arg=f'thumb.php?id={new_id}')
        check('wybrany plik' in page.inner_text('#zFiles') and page.locator('#zFiles [data-cover="auto"]').count() == 1, 'wybór z karty zmienia kafelek, a karta oferuje powrót do automatu')
        page.click('#zFiles [data-cover="none"]')
        page.wait_for_function("() => !document.querySelector('.ticket[data-id=\"" + a + "\"] img.cover')")
        page.wait_for_function("() => document.querySelector('#zFiles') && document.querySelector('#zFiles').innerText.includes('wyłączona')")   # karta przerysowuje się chwilę po kafelku
        check('wyłączona' in page.inner_text('#zFiles'), 'wyłączenie miniatury usuwa ją z kafelka')
        page.click('#zFiles [data-cover="auto"]')
        page.wait_for_function("(src) => document.querySelector('.ticket[data-id=\"" + a + "\"] img.cover')?.getAttribute('src') === src", arg=f"thumb.php?id={fa['logo klienta.png']}")
        check(True, 'powrót do automatu przywraca pierwszy obraz')
        # wiele odświeżeń tablicy nie ładuje miniatur od nowa (ETag + max-age) i nie pyta o plik, który już raz zawiódł
        page.wait_for_timeout(1500)
        refetched = [u for u in requests if f"id={fd['falsz.png']}" in u]
        check(len(refetched) <= 1, 'plik bez miniatury nie jest pytany przy każdym odświeżeniu: ' + str(len(refetched)))

        # --- konto z samym podglądem: widzi miniatury, nie dostaje przycisków ---
        viewer = view_only.new_page()
        viewer.goto(base + '/drukulator/produkcja/')
        viewer.wait_for_selector(f'.ticket[data-id="{a}"]')
        viewer.locator(f'.ticket[data-id="{a}"] .name').click()
        viewer.wait_for_selector('#drawer:not([hidden]) #zFiles .fthumb')
        check(viewer.locator('#zFiles [data-cover]').count() == 0, 'konto bez uprawnień do zlecenia nie widzi przycisków wyboru miniatury')

        # --- telefon ---
        phone = browser.new_context(extra_http_headers={'Cookie': 'staff=full'}, viewport={'width': 390, 'height': 800}).new_page()
        phone.goto(base + '/drukulator/produkcja/')
        phone.wait_for_selector(f'.ticket[data-id="{a}"] img.cover')
        box = phone.locator(f'.ticket[data-id="{a}"]').bounding_box()
        name = phone.locator(f'.ticket[data-id="{a}"] .name').bounding_box()
        img = phone.locator(f'.ticket[data-id="{a}"] img.cover').bounding_box()
        check(img['x'] + img['width'] <= box['x'] + box['width'] + 1 and name['x'] + name['width'] <= img['x'] + 1, 'telefon: tekst kafelka i miniatura mieszczą się obok siebie')
        phone.screenshot(path=str(w.tmp / 'tablica-telefon.png'))
        browser.close()


if __name__ == '__main__':
    w.main(run)
