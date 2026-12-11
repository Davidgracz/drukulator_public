"""Wizualki: strony w edytorze koszulek (wiele wizualizacji w jednym zamachu).

Działa na prawdziwym PHP (php -S) z atrapą WordPressa (tests/wizualki_stub) i w prawdziwej przeglądarce. Sprawdza:
pasek stron (dodaj, powiel, nazwa, kolejność, usuwanie z pytaniem, limit), zapis wielu stron jako jednego zestawu
(strona 1 = obraz główny, strony 2… = obrazy dodatkowe z numerem strony), wspólną pulę grafik w opisie, ponowne otwarcie
i poprawkę bez tworzenia nowej wersji, kolejność obrazów (strony przed plikami), wysyłkę mailem i stronę klienta,
nową wersję po odpowiedzi klienta (strony wgrywane od nowa, pliki dodane ręcznie dziedziczone), limit stron pomniejszony
o pliki ręczne, API (numer strony, zastępowanie tej samej strony, blokada po odpowiedzi, zapis z polem „pages”),
aktualizację bazy z wersji 1.2 oraz zgodność ze starym opisem jednej koszulki.
Użycie: python3 tests/wizualki_strony_e2e.py"""
import json
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wizualki_e2e as w  # noqa: E402
from wizualki_zestaw_e2e import jpeg, part, wiz_files  # noqa: E402

check = w.check
SHIRT_POINT = (22 + 601, 101 + 1030)   # korpus przodu koszulki, pod nadrukiem


def pixel(file_name, point=SHIRT_POINT):
    im = Image.open(w.stub / 'files/wizualki' / file_name).convert('RGB')
    return im.getpixel(point)


def near(a, b, tol=14):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def run(base):
    api = base + '/drukulator/wizualki/api.php'
    page_url = base + '/drukulator/wizualka.php'
    swatches = {s['name'][:2]: s['hex'] for s in json.load(open(w.root / 'wizualki/swatches.json'))}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        staff = browser.new_context(viewport={'width': 1500, 'height': 1100})
        anon = browser.new_context()

        def call(action, **fields):
            r = staff.request.post(api, data=dict({'action': action, 'csrf': 'tok-test'}, **{k: str(v) for k, v in fields.items()}))
            return r.status, r.json()

        def save(title, color=(120, 120, 120), **extra):
            fields = {'action': 'save', 'csrf': 'tok-test', 'id': '0', 'title': title, 'customer_name': 'Kinderland', 'customer_email': 'anna@example.com', 'kind': 'image', 'image': part(jpeg(color))}
            fields.update(extra)
            r = staff.request.post(api, multipart=fields)
            return r.json()

        def add(proof_id, data=None, label='plik', **extra):
            fields = {'action': 'extra_add', 'csrf': 'tok-test', 'id': str(proof_id), 'label': label, 'image': part(data or jpeg((10, 90, 160)))}
            fields.update({k: str(v) for k, v in extra.items()})
            r = staff.request.post(api, multipart=fields)
            return r.status, r.json()

        def detail(proof_id):
            return staff.request.get(api + f'?action=detail&id={proof_id}').json()['proof']

        def rows(proof_id, version=None):
            sql = 'SELECT * FROM wp_drukulator_proof_images WHERE proof_id=?' + (' AND version=?' if version else '') + ' ORDER BY (page=0), page, pos, id'
            return [dict(r) for r in w.db().execute(sql, (proof_id, version) if version else (proof_id,))]

        # --- baza 1.2 → 1.3: kolumna „page”, istniejące obrazy zostają ---
        old = save('Stara wizualizacja', (30, 30, 30))['id']
        add(old, label='stary plik')
        w.php_cli("global $wpdb; $wpdb->query('ALTER TABLE ' . d24_proofs_images_table() . ' DROP COLUMN page'); update_option('d24_proofs_db_version', '1.2');")
        cols = [r[1] for r in w.db().execute('PRAGMA table_info(wp_drukulator_proof_images)')]
        check('page' not in cols, 'przygotowana baza 1.2 bez kolumny page')
        listed = staff.request.get(api).json()
        cols = [r[1] for r in w.db().execute('PRAGMA table_info(wp_drukulator_proof_images)')]
        check('page' in cols and len(listed['proofs']) == 1, 'baza 1.2 → 1.3: dopisana kolumna page, wizualizacja została')
        r = rows(old)
        check(len(r) == 1 and r[0]['page'] == 0 and r[0]['label'] == 'stary plik', 'dotychczasowy obraz dodatkowy zachowany jako ręczny (page=0)')
        check(detail(old)['versions'][0]['extras'][0]['page'] == 0, 'API zwraca page=0 dla ręcznych obrazów')

        # --- API: numer strony, zastępowanie, kolejność ---
        a = save('Zestaw API')['id']
        st, r = add(a, label='ręczny', page=1)
        check(st == 422 and 'od 2 do 8' in r['message'], 'strona 1 nie jest obrazem dodatkowym: 422')
        st, r = add(a, label='ręczny', page=9)
        check(st == 422, 'strona 9 poza zakresem: 422')
        st, r = add(a, label='ręczny')
        st, r = add(a, jpeg((200, 30, 30)), label='', page=3)
        check(st == 200 and 'stronę 3' in r['message'] and r['images'] == 3, 'strona 3 dodana: ' + r['message'])
        st, r = add(a, jpeg((30, 200, 30)), label='Zielone', page=2)
        x = detail(a)['versions'][0]['extras']
        check([(e['page'], e['label']) for e in x] == [(2, 'Zielone'), (3, 'Strona 3'), (0, 'ręczny')], 'kolejność: strony z edytora (2, 3), potem plik ręczny; pusta nazwa → „Strona 3”: ' + json.dumps([(e['page'], e['label']) for e in x], ensure_ascii=False))
        n_files = len(wiz_files())
        first = {e['page']: e['id'] for e in x}
        st, r = add(a, jpeg((30, 30, 200)), label='Zielone v2', page=2)
        x2 = detail(a)['versions'][0]['extras']
        check(st == 200 and len(x2) == 3 and len(wiz_files()) == n_files and x2[0]['label'] == 'Zielone v2' and x2[0]['id'] != first[2], 'ponowny zapis strony 2 zastępuje obraz (bez przybywania plików)')
        # limit: 7 dodatkowych + główny; zastąpienie strony nie liczy się podwójnie
        for i in range(4):
            add(a, label=f'r{i}')
        st, r = add(a, jpeg((1, 2, 3)), label='nadmiar')
        check(st == 422 and 'najwyżej 8 obrazów' in r['message'], 'ósmy obraz dodatkowy odrzucony')
        st, r = add(a, jpeg((9, 9, 200)), label='Zielone v3', page=2)
        check(st == 200, 'przy pełnym zestawie można nadal zastąpić stronę z edytora: ' + r['message'])
        # zapis z polem pages: strony z edytora znikają (aplikacja wgra je od nowa), pliki ręczne zostają
        n_files = len(wiz_files())
        r = staff.request.post(api, multipart={'action': 'save', 'csrf': 'tok-test', 'id': str(a), 'title': 'Zestaw API', 'customer_name': 'Kinderland', 'customer_email': 'anna@example.com', 'kind': 'image', 'image': part(jpeg((77, 77, 77))), 'pages': '1'}).json()
        left = rows(a)
        check(r['success'] and r['version'] == 1 and [x['page'] for x in left] == [0] * 5, 'zapis z pages=1 w niewysłanej wersji kasuje strony z edytora, zostają 5 ręcznych: ' + str([x['page'] for x in left]))
        check(len(wiz_files()) == n_files - 2, f'pliki skasowanych stron usunięte z dysku ({n_files} → {len(wiz_files())})')
        add(a, jpeg((1, 40, 40)), label='S2', page=2)
        r = staff.request.post(api, multipart={'action': 'save', 'csrf': 'tok-test', 'id': str(a), 'title': 'Zestaw API – tytuł', 'customer_name': 'Kinderland', 'customer_email': 'anna@example.com', 'kind': 'image', 'image': part(jpeg((88, 88, 88)))}).json()
        check(r['success'] and any(x['page'] == 2 for x in rows(a)), 'zapis bez pola pages (stary sposób) nie rusza stron z edytora')

        # --- edytor w przeglądarce ---
        page = staff.new_page()
        page.set_default_timeout(25000)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.goto(base + '/drukulator/wizualki/')
        page.wait_for_selector('#plist')
        page.click('#newTshirt')
        page.wait_for_selector('.ed-canvas')
        page.wait_for_function('document.querySelectorAll(".ed-swatch").length === 46')
        tabs = page.locator('.ed-ptab')
        check(tabs.count() == 1 and 'Strona 1' in tabs.first.inner_text(), 'nowy edytor: jedna strona')
        check(page.is_enabled('[data-pact=add]') and page.is_enabled('[data-pact=dup]') and page.is_disabled('[data-pact=del]') and page.is_disabled('[data-pact=left]') and page.is_disabled('[data-pact=right]'),
              'jedna strona: można dodać i powielić, nie można usunąć ani przesunąć')
        check('Dodaj kolejną stronę' in page.inner_text('.ed-pinfo'), 'podpowiedź zachęca do dodania strony: ' + page.inner_text('.ed-pinfo'))
        page.fill('#fTitle', 'Koszulki w trzech kolorach')
        page.fill('#fName', 'Anna Kowalska')
        page.fill('#fEmail', 'anna@example.com')
        page.click('.ed-swatch[title^="05"]')
        page.set_input_files('.ed-file', str(w.tmp / 'logo.png'))
        page.wait_for_selector('.ed-layers li:not(.ed-empty)')
        page.click('[data-add=txt]')
        page.fill('.ed-props textarea[data-prop=text]', 'TATA JEST OK')
        dot1 = page.eval_on_selector('.ed-ptab[data-page="0"] .dot', 'e => getComputedStyle(e).backgroundColor')

        # powielenie strony: ten sam nadruk, inny kolor
        page.click('[data-pact=dup]')
        check(page.locator('.ed-ptab').count() == 2 and page.get_attribute('.ed-ptab[data-page="1"]', 'aria-selected') == 'true', 'powielona strona jest druga i zaznaczona')
        check(page.locator('.ed-layers li:not(.ed-empty)').count() == 2, 'kopia ma te same warstwy')
        page.click('.ed-swatch[title^="25"]')
        dot2 = page.eval_on_selector('.ed-ptab[data-page="1"] .dot', 'e => getComputedStyle(e).backgroundColor')
        dot1b = page.eval_on_selector('.ed-ptab[data-page="0"] .dot', 'e => getComputedStyle(e).backgroundColor')
        check(dot1b == dot1 and dot2 != dot1, 'zmiana koloru kopii nie rusza pierwszej strony (kropki na zakładkach)')
        page.fill('.ed-pnameinput', 'Granatowe')
        check('Granatowe' in page.inner_text('.ed-ptab[data-page="1"]'), 'nazwa strony widoczna na zakładce')
        # zmiana tekstu na kopii nie dotyka oryginału
        page.click('.ed-layers li:first-child .ed-pick')
        page.fill('.ed-props textarea[data-prop=text]', 'TATA GRANAT')
        page.click('.ed-ptab[data-page="0"]')
        page.click('.ed-layers li:first-child .ed-pick')
        check(page.input_value('.ed-props textarea[data-prop=text]') == 'TATA JEST OK', 'strona 1 zachowała swój napis')
        check(page.input_value('.ed-pnameinput') == '', 'pole nazwy pokazuje nazwę bieżącej strony')

        # nowa pusta strona
        page.click('.ed-ptab[data-page="1"]')
        page.click('[data-pact=add]')
        check(page.locator('.ed-ptab').count() == 3 and 'nie ma jeszcze nadruku' in page.inner_text('.ed-layers'), 'dodana strona jest pusta')
        dot3 = page.eval_on_selector('.ed-ptab[data-page="2"] .dot', 'e => getComputedStyle(e).backgroundColor')
        check(dot3 == dot2, 'nowa strona dziedziczy kolor bieżącej')
        page.click('[data-add=txt]')
        page.fill('.ed-props textarea[data-prop=text]', 'TRZECIA')
        page.click('[data-pact=left]')
        check('Granatowe' in page.inner_text('.ed-ptab[data-page="2"]') and 'Granatowe' not in page.inner_text('.ed-ptab[data-page="1"]'), 'przesunięcie w lewo zamienia strony miejscami')
        check(page.get_attribute('.ed-ptab[data-page="1"]', 'aria-selected') == 'true', 'zaznaczenie idzie za przesuniętą stroną')
        page.click('[data-pact=right]')
        check('Granatowe' in page.inner_text('.ed-ptab[data-page="1"]'), 'przesunięcie w prawo wraca na miejsce')

        # usuwanie z pytaniem
        page.click('.ed-ptab[data-page="2"]')
        page.click('[data-pact=add]')
        page.click('[data-add=txt]')
        check(page.locator('.ed-ptab').count() == 4, 'cztery strony')
        page.once('dialog', lambda d: d.dismiss())
        page.click('[data-pact=del]')
        check(page.locator('.ed-ptab').count() == 4, 'odmowa w pytaniu zostawia stronę z nadrukiem')
        page.once('dialog', lambda d: (check('Usunąć stronę 4' in d.message, 'pytanie wymienia numer strony: ' + d.message), d.accept()))
        page.click('[data-pact=del]')
        check(page.locator('.ed-ptab').count() == 3, 'po potwierdzeniu strona znika')

        # limit stron: 8, pusta strona usuwa się bez pytania
        for _ in range(5):
            page.click('[data-pact=add]')
        check(page.locator('.ed-ptab').count() == 8 and page.is_disabled('[data-pact=add]') and page.is_disabled('[data-pact=dup]'), 'limit 8 stron blokuje dodawanie')
        check('limit 8 stron' in page.inner_text('.ed-pinfo'), 'komunikat o limicie: ' + page.inner_text('.ed-pinfo'))
        for _ in range(5):
            page.click('[data-pact=del]')
        check(page.locator('.ed-ptab').count() == 3 and page.is_enabled('[data-pact=add]'), 'puste strony usuwają się bez pytania, dodawanie znów możliwe')
        page.click('.ed-ptab[data-page="0"]')
        page.screenshot(path=str(w.tmp / 'edytor-strony.png'), full_page=True)

        # zapis
        before_files = len(wiz_files())
        page.click('[data-act=save]')
        page.wait_for_selector('#setBox')
        page.wait_for_function('document.querySelectorAll("#setBox .setlist li").length === 3')
        check('Obrazy w tej wysyłce (3)' in page.inner_text('#setBox'), 'po zapisie zestaw ma 3 obrazy')
        proof = [p for p in w.proofs() if p['title'] == 'Koszulki w trzech kolorach'][0]
        pid = proof['id']
        v = w.versions(pid)
        check(len(v) == 1 and v[0]['width'] == 2576 and v[0]['height'] == 1449, 'jedna wersja, obraz główny 2576×1449')
        ex = rows(pid)
        check([(e['page'], e['label'], e['width'], e['height']) for e in ex] == [(2, 'Granatowe', 2576, 1449), (3, 'Strona 3', 2576, 1449)], 'strony 2 i 3 zapisane jako obrazy dodatkowe z numerem: ' + json.dumps([(e['page'], e['label']) for e in ex], ensure_ascii=False))
        check(len(wiz_files()) == before_files + 3, 'trzy pliki JPG na dysku')
        spec = json.loads(v[0]['spec'])
        check(spec['v'] == 2 and len(spec['pages']) == 3 and [p['name'] for p in spec['pages']] == ['', 'Granatowe', ''], 'opis v2: trzy strony z nazwami')
        imgs = [l for p in spec['pages'] for sd in ('front', 'back') for l in p[sd] if l['t'] == 'img']
        check(len(spec['images']) == 1 and len(imgs) == 2 and all('src' not in l and l['img'] in spec['images'] for l in imgs), 'ta sama grafika na dwóch stronach leży w opisie raz (wspólna pula)')
        check(spec['pages'][1]['color']['hex'].lower() == swatches['25'].lower() and spec['pages'][0]['color']['hex'].lower() == swatches['05'].lower(), 'kolory stron w opisie zgodne z wybranymi')
        c1, c2, c3 = pixel(v[0]['file']), pixel(ex[0]['file']), pixel(ex[1]['file'])
        check(near(c1, hex_rgb(swatches['05'])) and near(c2, hex_rgb(swatches['25'])) and near(c3, hex_rgb(swatches['25'])), f'kolory koszulek na obrazach zgodne ze stronami: {c1} {c2} {c3}')
        txt = page.inner_text('#setBox')
        check('Granatowe' in txt and 'Strona 3' in txt and txt.count('(strona z edytora)') == 2, 'szczegóły oznaczają strony z edytora')
        page.screenshot(path=str(w.tmp / 'szczegoly-strony.png'), full_page=True)

        # --- ponowne otwarcie: strony wracają, poprawka na miejscu (wersja jeszcze nie wysłana) ---
        page.click('[data-act=edit]')
        page.wait_for_selector('.ed-canvas')
        page.wait_for_function('document.querySelectorAll(".ed-ptab").length === 3')
        check('Granatowe' in page.inner_text('.ed-ptab[data-page="1"]') and page.get_attribute('.ed-ptab[data-page="0"]', 'aria-selected') == 'true', 'edycja wczytuje strony i ich nazwy')
        counts = []
        for i in range(3):
            page.click(f'.ed-ptab[data-page="{i}"]')
            counts.append(page.locator('.ed-layers li:not(.ed-empty)').count())
        check(counts == [2, 2, 1], 'warstwy wszystkich stron wróciły: ' + str(counts))
        page.click('.ed-ptab[data-page="1"]')
        page.click('.ed-layers li:first-child [data-act=del]')
        check(page.locator('.ed-layers li:not(.ed-empty)').count() == 1, 'usunięta warstwa na stronie 2')
        old_ids = {e['page']: e['id'] for e in rows(pid)}
        before_files = len(wiz_files())
        old_bytes = (w.stub / 'files/wizualki' / rows(pid)[0]['file']).read_bytes()
        page.click('[data-act=save]')
        page.wait_for_selector('#setBox')
        page.wait_for_function('document.querySelectorAll("#setBox .setlist li").length === 3')
        ex = rows(pid)
        check(len(w.versions(pid)) == 1 and [e['page'] for e in ex] == [2, 3], 'poprawka niewysłanej wersji zostaje w wersji 1, strony 2 i 3 na miejscu')
        check(len(wiz_files()) == before_files, 'stare pliki stron usunięte, nowe zapisane (liczba plików bez zmian)')
        check({e['page']: e['id'] for e in ex} != old_ids and (w.stub / 'files/wizualki' / ex[0]['file']).read_bytes() != old_bytes, 'strona 2 została odrysowana')

        # --- ręczny plik obok stron: kolejność i wysyłka ---
        st, r = add(pid, jpeg((200, 100, 0)), label='Własny plik')
        x = detail(pid)['versions'][0]['extras']
        check(st == 200 and [e['page'] for e in x] == [2, 3, 0], 'plik ręczny ląduje po stronach z edytora')
        st, r = call('send', id=pid, subject='Trzy kolory koszulek', message='Dzień dobry,\n\nw załączeniu trzy kolory.\n\nPozdrawiam')
        sent = w.mails()[-1]
        names = [t['name'] for t in sent['attachments']]
        check(st == 200 and names == [f'druk24-koszulki-w-trzech-kolorach-v1-{i}.jpg' for i in range(1, 5)] and all(t['exists'] and t['jpeg'] for t in sent['attachments']), 'mail: 4 załączniki w kolejności strona 1, 2, 3, plik: ' + json.dumps(names))
        check('Obraz 4 z 4' in sent['message'], 'mail numeruje obrazy')
        cp = anon.new_page()
        cp.goto(f"{page_url}?t={proof['token']}")
        check(cp.locator('.shot img').count() == 4, 'klient widzi 4 obrazy')
        first_extra = detail(pid)['versions'][0]['extras'][0]['id']
        r = anon.request.get(f"{page_url}?t={proof['token']}&img=1&x={first_extra}")
        check(r.status == 200 and r.body()[:3] == b'\xff\xd8\xff', 'obraz strony 2 dostępny dla klienta po wysyłce')

        # odpowiedź klienta blokuje zmiany zestawu, także stron
        out = w.php_cli(f"$p = d24_proofs_get({pid}); $r = d24_proofs_respond($p, 1, 'changes', 'Granatowe ciemniejsze, a trzecią stronę zamieńcie na białą.', 'Anna'); echo $r[0] ? 'ok' : $r[1];")
        check(out == 'ok', 'klient prosi o poprawki: ' + out)
        st, r = add(pid, jpeg((5, 5, 5)), label='x', page=2)
        check(st == 409 and 'Klient już odpowiedział' in r['message'], 'po odpowiedzi klienta strona nie zmienia się w tej wersji: 409')

        # --- poprawka (nowa wersja): strony wgrywane od nowa, plik ręczny dziedziczony, limit stron mniejszy o pliki ręczne ---
        page.goto(base + f'/drukulator/wizualki/?id={pid}')
        page.wait_for_selector('[data-act=edit]')
        check('Popraw (nowa wersja)' in page.inner_text('[data-act=edit]'), 'przycisk poprawki po wysyłce')
        page.click('[data-act=edit]')
        page.wait_for_function('document.querySelectorAll(".ed-ptab").length === 3')
        page.click('.ed-ptab[data-page="2"]')
        for _ in range(4):
            page.click('[data-pact=add]')
        check(page.locator('.ed-ptab').count() == 7 and page.is_disabled('[data-pact=add]') and 'limit 7 stron' in page.inner_text('.ed-pinfo'),
              'z jednym plikiem ręcznym stron może być 7: ' + page.inner_text('.ed-pinfo'))
        page.screenshot(path=str(w.tmp / 'limit-stron-z-plikiem.png'), full_page=True)
        for _ in range(4):
            page.click('[data-pact=del]')
        page.click('.ed-ptab[data-page="2"]')
        page.once('dialog', lambda d: d.accept())
        page.click('[data-pact=del]')
        check(page.locator('.ed-ptab').count() == 2, 'trzecia strona usunięta')
        page.click('[data-act=save]')
        page.wait_for_function('document.querySelectorAll("#setBox .setlist li").length === 3')
        check(len(w.versions(pid)) == 2, 'poprawka po wysyłce tworzy wersję 2')
        r2 = rows(pid, 2)
        check([(e['page'], e['label']) for e in r2] == [(2, 'Granatowe'), (0, 'Własny plik')], 'wersja 2: strona 2 odrysowana, plik ręczny odziedziczony, strony 3 nie ma: ' + json.dumps([(e['page'], e['label']) for e in r2], ensure_ascii=False))
        check(len(rows(pid, 1)) == 3, 'wersja 1 zachowała swój zestaw (2 strony + plik)')
        check(all((w.stub / 'files/wizualki' / e['file']).is_file() for e in rows(pid)), 'wszystkie pliki obu wersji na dysku')
        spec2 = json.loads(w.versions(pid)[1]['spec'])
        check(len(spec2['pages']) == 2, 'opis wersji 2 ma dwie strony')

        # --- zgodność ze starym opisem jednej koszulki, wczytywanie i zapis w formacie v1 ---
        page.goto(base + '/drukulator/wizualki/')
        page.wait_for_selector('#plist')
        res = page.evaluate('''async () => {
          const host = document.createElement('div'); document.body.appendChild(host);
          const ed = D24Editor.create({root: host, assetBase: 'assets/', swatches: []});
          await ed.ready;
          ed.load({v: 1, kind: 'tshirt', color: {name: 'x', hex: '#4979b7'}, front: [{t: 'txt', text: 'A', font: 'Arial', bold: true, color: '#ffffff', cx: 0.5, cy: 0.3, size: 0.07, rot: 0}], back: []});
          const old = ed.getSpec();
          const pagesBefore = ed.pageCount();
          const blob = await ed.exportBlob(20000000);
          ed.load({v: 2, pages: [{name: 'a', color: {name: '', hex: '#112233'}, front: [], back: []}, {name: 'b', color: {name: '', hex: '#445566'}, front: [{t: 'img', name: 'g', img: 'i1', cx: 0.5, cy: 0.3, w: 0.3, rot: 0}], back: []}], images: {i1: 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=='}});
          const n = ed.pageCount(), names = [0, 1].map(i => ed.pageName(i)), s2 = ed.getSpec();
          const empty = ed.emptyPages();
          const pages = await ed.exportPages(20000000);
          ed.load({}); const blank = ed.getSpec();
          return {old, pagesBefore, size: blob.size, n, names, s2, empty, exported: pages.map(p => [p.name, p.blob.size > 1000]), blank};
        }''')
        check(res['old']['v'] == 1 and res['old']['color']['hex'] == '#4979b7' and len(res['old']['front']) == 1 and res['pagesBefore'] == 1 and res['size'] > 1000, 'stary opis (jedna koszulka) wczytuje się i zapisuje jak dawniej')
        check(res['n'] == 2 and res['names'] == ['a', 'b'] and res['s2']['v'] == 2 and res['s2']['images'] == {'i1': 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=='} and res['empty'] == [1], 'opis v2 z pulą grafik wczytuje się, zapis go odtwarza, puste strony wykrywane')
        check(res['exported'] == [['a', True], ['b', True]] and res['blank']['v'] == 1 and res['blank']['front'] == [], 'eksport wszystkich stron i pusty opis → jedna pusta koszulka')
        check(not [e for e in errors if 'ERR_' not in e and 'fonts.g' not in e], 'edytor bez błędów JS: ' + str(errors[:3]))

        # --- usunięcie wizualizacji sprząta pliki wszystkich stron ---
        n_before = len(wiz_files())
        in_p = w.db().execute('SELECT (SELECT COUNT(*) FROM wp_drukulator_proof_versions WHERE proof_id=?) + (SELECT COUNT(*) FROM wp_drukulator_proof_images WHERE proof_id=?)', (pid, pid)).fetchone()[0]
        st, r = call('delete', id=pid)
        check(st == 200 and not rows(pid) and len(wiz_files()) == n_before - in_p, f'usunięcie kasuje pliki wszystkich wersji i stron ({in_p})')
        browser.close()


if __name__ == '__main__':
    w.main(run)
