"""Wizualki: kilka obrazów w jednej wysyłce do klienta (obraz główny + obrazy dodatkowe).

Działa na prawdziwym PHP (php -S) z atrapą WordPressa (tests/wizualki_stub). Sprawdza: aktualizację bazy z wersji 1.1,
dodawanie plików i dołączanie innych wizualizacji (limity, błędy, blokada po odpowiedzi klienta), usuwanie, mail z wieloma
obrazami i załącznikami, stronę klienta (wszystkie obrazy, dostęp tylko do wysłanych, jedna odpowiedź na całość), powiadomienie
biura, dziedziczenie zestawu przez nową wersję, sprzątanie plików przy usunięciu oraz obsługę w aplikacji (wiele plików naraz,
okno dołączania, okno wysyłki).
Użycie: python3 tests/wizualki_zestaw_e2e.py"""
import io
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wizualki_e2e as w  # noqa: E402

check = w.check


def jpeg(color, size=(900, 600), noise=True):
    base = Image.new('RGB', size, color)
    if noise:
        base = Image.blend(base, Image.effect_noise(size, 60).convert('RGB'), 0.25)
    ImageDraw.Draw(base).rectangle((size[0] // 4, size[1] // 4, size[0] * 3 // 4, size[1] * 3 // 4), outline=(255, 255, 255), width=8)
    buf = io.BytesIO()
    base.save(buf, 'JPEG', quality=85)
    return buf.getvalue()


def part(data, name='wizualizacja.jpg'):
    return {'name': name, 'mimeType': 'image/jpeg', 'buffer': data}


def wiz_files():
    return sorted((w.stub / 'files/wizualki').glob('*.jpg'))


def run(base):
    api = base + '/drukulator/wizualki/api.php'
    page_url = base + '/drukulator/wizualka.php'
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        staff = browser.new_context(viewport={'width': 1400, 'height': 1100})
        anon = browser.new_context()

        def save(title, color, email='anna@example.com', **extra):
            r = staff.request.post(api, multipart=dict({'action': 'save', 'csrf': 'tok-test', 'id': '0', 'title': title, 'customer_name': 'Kinderland', 'customer_email': email, 'kind': 'image', 'image': part(jpeg(color))}, **extra))
            return r.json()

        def call(action, **fields):
            r = staff.request.post(api, data=dict({'action': action, 'csrf': 'tok-test'}, **{k: str(v) for k, v in fields.items()}))
            return r.status, r.json()

        def add(proof_id, data, name='obraz.jpg', label='plik'):
            r = staff.request.post(api, multipart={'action': 'extra_add', 'csrf': 'tok-test', 'id': str(proof_id), 'label': label, 'image': part(data, name)})
            return r.status, r.json()

        def detail(proof_id):
            return staff.request.get(api + f'?action=detail&id={proof_id}').json()['proof']

        a = save('Koszulki czerwone', (200, 40, 50))['id']
        b = save('Koszulki niebieskie', (40, 80, 200))['id']
        c = save('Koszulki zielone', (30, 160, 80))['id']
        other = save('Ktoś inny', (120, 120, 120), email='ktos@example.com')['id']

        # --- aktualizacja bazy z wersji 1.1: tabeli obrazów jeszcze nie ma, wizualizacje już są ---
        w.php_cli("global $wpdb; $wpdb->query('DROP TABLE ' . d24_proofs_images_table()); update_option('d24_proofs_db_version', '1.1');")
        listed = staff.request.get(api).json()
        tables = [r[0] for r in w.db().execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%proof_images'")]
        check(tables == ['wp_drukulator_proof_images'] and len(listed['proofs']) == 4, 'baza 1.1 → 1.2: dopisana tabela obrazów, wizualizacje zostały')
        check(detail(a)['versions'][0]['extras'] == [], 'wizualizacja bez dodatkowych obrazów ma pustą listę')

        # --- dodawanie plików ---
        before = len(wiz_files())
        st, r = add(a, jpeg((255, 200, 0)), label='Wariant żółty')
        check(st == 200 and r['images'] == 2 and len(wiz_files()) == before + 1, 'dodany plik: zestaw ma 2 obrazy, plik leży na dysku: ' + r['message'])
        st, r = add(a, b'to nie jest obraz' * 100, 'x.jpg')
        check(st == 422, 'plik, który nie jest JPG: 422 (' + r['message'] + ')')
        st, r = add(a, jpeg((0, 0, 0), (300, 200)), 'maly.jpg')
        check(st == 422 and 'nietypowy rozmiar' in r['message'], 'za mały obraz: 422')
        st, r = call('extra_add', id=a)
        check(st == 400, 'brak pliku: 400')
        st, r = add(99999, jpeg((1, 2, 3)))
        check(st == 404, 'nieznana wizualizacja: 404')

        # --- dołączanie innych wizualizacji (kopia aktualnego obrazu) ---
        st, r = call('extra_attach', id=a, **{'from': b})
        check(st == 200 and r['images'] == 3 and 'niebieskie' in r['message'], 'dołączona wizualizacja B: ' + r['message'])
        st, r = call('extra_attach', id=a, **{'from': c})
        check(st == 200 and r['images'] == 4, 'dołączona wizualizacja C')
        check(call('extra_attach', id=a, **{'from': a})[0] == 422, 'nie można dołączyć wizualizacji do samej siebie')
        check(call('extra_attach', id=a, **{'from': 99999})[0] == 404, 'dołączenie nieistniejącej: 404')
        d = detail(a)
        x = d['versions'][0]['extras']
        check([e['label'] for e in x] == ['Wariant żółty', 'Koszulki niebieskie', 'Koszulki zielone'] and x[1]['from_proof'] == b and x[0]['from_proof'] == 0, 'kolejność i opisy obrazów dodatkowych: ' + json.dumps([e['label'] for e in x], ensure_ascii=False))
        src_b = wiz_files()
        check(len({p.read_bytes() for p in src_b}) >= 5, 'dołączona wizualizacja to osobna kopia pliku')
        check(detail(b)['versions'][0]['extras'] == [], 'dołączenie niczego nie zmienia w tamtej wizualizacji')

        # --- usuwanie z zestawu ---
        n_files = len(wiz_files())
        st, r = call('extra_remove', id=a, image_id=x[0]['id'])
        check(st == 200 and r['images'] == 3 and len(wiz_files()) == n_files - 1, 'usunięty obraz znika z zestawu i z dysku')
        check(call('extra_remove', id=a, image_id=x[0]['id'])[0] == 404, 'usunięcie drugi raz: 404')
        check(call('extra_remove', id=other, image_id=x[1]['id'])[0] == 404, 'obraz cudzej wizualizacji nie da się usunąć przez inne id: 404')
        st, r = add(a, jpeg((255, 200, 0)), label='Wariant żółty')
        x = detail(a)['versions'][0]['extras']
        check(len(x) == 3, 'obraz dodany z powrotem (zestaw: główny + 3)')

        # --- limity zestawu ---
        lim = w.php_cli("echo json_encode(array(d24_proofs_set_limits(array('bytes' => 15000000), array(array('bytes' => 5000000)), 1000000)[1], d24_proofs_set_limits(array('bytes' => 100), array_fill(0, 7, array('bytes' => 100)), 100)[1], d24_proofs_set_limits(array('bytes' => 100), array(), 100)), JSON_UNESCAPED_UNICODE);")
        lim = json.loads(lim)
        check('za dużo' in lim[0] and 'najwyżej 8 obrazów' in lim[1] and lim[2] is None, 'limity: rozmiar zestawu i liczba obrazów: ' + json.dumps(lim, ensure_ascii=False))
        for i in range(4):
            add(other, jpeg((i * 30, 90, 90), (600, 400)))
        st, r = add(other, jpeg((9, 9, 9), (600, 400)))
        for i in range(2):
            add(other, jpeg((i * 30, 40, 90), (600, 400)))
        st, r = add(other, jpeg((1, 1, 1), (600, 400)))
        check(len(detail(other)['versions'][0]['extras']) == 7 and st == 422 and 'najwyżej 8 obrazów' in r['message'], 'ósmy obraz dodatkowy odrzucony: ' + r['message'])

        # --- wysyłka ---
        row = staff.request.get(api).json()['proofs']
        token = [p['token'] for p in row if p['id'] == a][0]
        extra_ids = [e['id'] for e in detail(a)['versions'][0]['extras']]
        r = anon.request.get(f'{page_url}?t={token}&img=1&x={extra_ids[0]}')
        check(r.status == 404, 'obraz dodatkowy szkicu nie jest dostępny dla klienta')
        st, r = call('send', id=a, subject='Wizualizacje do akceptacji', message='Dzień dobry,\n\nPrzesyłam 4 wizualizacje.\n\nPozdrawiam')
        check(st == 200, 'wysyłka zestawu: ' + r['message'])
        sent = w.mails()
        check(len(sent) == 1 and sent[0]['category'] == 'customer_proof', 'poszedł jeden mail do klienta')
        mail = sent[0]
        names = [t['name'] for t in mail['attachments']]
        check(names == [f'druk24-koszulki-czerwone-v1-{i}.jpg' for i in range(1, 5)] and all(t['exists'] and t['jpeg'] for t in mail['attachments']), 'cztery załączniki JPG z numerami: ' + json.dumps(names))
        body = mail['message']
        check(all(f'img=1&amp;x={i}' in body for i in extra_ids) and 'Obraz 4 z 4' in body and 'Czy wizualizacje są w porządku?' in body, 'mail pokazuje wszystkie obrazy z numerami i pytaniem w liczbie mnogiej')
        check('Wszystkie obrazy (4) są też w załącznikach' in body and 'odpowiedź dotyczy wszystkich obrazów razem' in body, 'mail tłumaczy, że odpowiedź dotyczy całości')
        check([h for h in mail['headers'] if h.lower().startswith('bcc:')] == ['Bcc: koszulki@druk24.szczecin.pl'], 'ukryta kopia jak przy pojedynczej wizualizacji')
        check('From: Druk24 <koszulki@druk24.szczecin.pl>' in mail['headers'] and 'Reply-To: Druk24 <koszulki@druk24.szczecin.pl>' in mail['headers'], 'zestaw: nadawca i adres do odpowiedzi to koszulki@')

        # --- strona klienta ---
        client = browser.new_context(viewport={'width': 420, 'height': 900})
        cp = client.new_page()
        cerrors = []
        cp.on('pageerror', lambda e: cerrors.append(str(e)))
        cp.goto(f'{page_url}?t={token}')
        cp.wait_for_selector('.shot img')
        cp.wait_for_function('[...document.querySelectorAll(".shot img")].every(i => i.complete && i.naturalWidth > 0)')
        check(cp.locator('.shot img').count() == 4 and cp.locator('.setno').count() == 4, 'klient widzi wszystkie 4 obrazy z numerami')
        check('Obraz 3 z 4' in cp.inner_text('.card') and 'Czy wizualizacje są w porządku?' in cp.inner_text('.card'), 'strona klienta: numeracja i pytanie w liczbie mnogiej')
        check('wszystkich 4 obrazów razem' in cp.inner_text('.card'), 'strona klienta tłumaczy, że odpowiedź dotyczy całości')
        cp.click('[data-pick=ok]')
        check('Akceptujesz wszystkie 4 wizualizacje' in cp.inner_text('#panel-ok'), 'potwierdzenie akceptacji mówi o wszystkich obrazach')
        cp.screenshot(path=str(w.tmp / 'klient-zestaw.png'), full_page=True)
        rb = anon.request.get(f'{page_url}?t={[p["token"] for p in row if p["id"] == b][0]}&img=1&x={extra_ids[0]}')
        check(rb.status == 404, 'obraz dodatkowy cudzej wizualizacji nie otwiera się innym tokenem')
        check(anon.request.get(f'{page_url}?t={token}&img=1&x=99999').status == 404, 'nieznany obraz dodatkowy: 404')
        check(anon.request.get(f'{page_url}?t={token}&img=2&x={extra_ids[0]}').status == 404, 'obraz dodatkowy innej wersji: 404')
        okimg = anon.request.get(f'{page_url}?t={token}&img=1&x={extra_ids[1]}')
        check(okimg.status == 200 and okimg.headers['content-type'] == 'image/jpeg' and okimg.headers.get('content-security-policy') == 'sandbox', 'wysłany obraz dodatkowy wraca jako JPG w piaskownicy')
        cp.fill('#okName', 'Anna Kowalska')
        cp.click('#panel-ok .send')
        cp.wait_for_selector('.banner.ok:has-text("zaakceptowana")')
        check(not cerrors, 'strona klienta bez błędów JS: ' + str(cerrors))
        office = [m for m in w.mails() if m['category'] == 'office_proof']
        check(len(office) == 1 and 'Wysyłka miała <strong>4 obrazy</strong>' in office[0]['message'], 'biuro dostaje informację, że odpowiedź dotyczy zestawu 4 obrazów')
        check(w.db().execute('SELECT status FROM wp_drukulator_proofs WHERE id=?', (a,)).fetchone()[0] == 'approved', 'jedna odpowiedź zatwierdza całość')

        # --- po odpowiedzi klienta zestaw jest zablokowany ---
        st, r = add(a, jpeg((5, 5, 5)))
        check(st == 409 and 'Klient już odpowiedział' in r['message'], 'dodanie po odpowiedzi klienta: 409')
        check(call('extra_remove', id=a, image_id=extra_ids[0])[0] == 409, 'usunięcie po odpowiedzi klienta: 409')
        check(call('extra_attach', id=a, **{'from': c})[0] == 409, 'dołączenie po odpowiedzi klienta: 409')

        # --- nowa wersja dziedziczy zestaw (kopie plików) ---
        files_v1 = {p.name for p in wiz_files()}
        r2 = staff.request.post(api, multipart={'action': 'save', 'csrf': 'tok-test', 'id': str(a), 'title': 'Koszulki czerwone', 'customer_name': 'Kinderland', 'customer_email': 'anna@example.com', 'kind': 'image', 'image': part(jpeg((220, 60, 70)))}).json()
        d = detail(a)
        v1, v2 = d['versions'][0]['extras'], d['versions'][1]['extras']
        check(r2['version'] == 2 and [e['label'] for e in v2] == [e['label'] for e in v1] and len(v2) == 3, 'wersja 2 dziedziczy 3 obrazy dodatkowe: ' + json.dumps([e['label'] for e in v2], ensure_ascii=False))
        check({e['id'] for e in v1}.isdisjoint({e['id'] for e in v2}) and len({p.name for p in wiz_files()} - files_v1) == 4, 'wersja 2 ma własne kopie plików (obraz główny + 3)')
        check(anon.request.get(f'{page_url}?t={token}&img=1&x={extra_ids[0]}').status == 200, 'wersja 1 nadal otwiera się klientowi')
        cp.goto(f'{page_url}?t={token}')
        check(cp.locator('.shot img').count() == 4, 'dopóki wersja 2 nie wyjdzie do klienta, widzi on wersję 1 ze wszystkimi obrazami')
        st, r = add(a, jpeg((77, 77, 77)), label='Dodatkowy w wersji 2')
        check(st == 200 and len(detail(a)['versions'][1]['extras']) == 4 and len(detail(a)['versions'][0]['extras']) == 3, 'nowy obraz trafia tylko do wersji 2')
        st, r = call('send', id=a, subject='Poprawione', message='Poprawione wizualizacje.')
        check(st == 200 and len(w.mails()[-1]['attachments']) == 5, 'wersja 2 wychodzi z 5 załącznikami')
        cp.goto(f'{page_url}?t={token}')
        check(cp.locator('.shot img').count() == 5 and 'wersja 2' in cp.inner_text('.card'), 'klient widzi 5 obrazów wersji 2')

        # --- usunięcie wizualizacji sprząta wszystkie pliki zestawu ---
        n_before = len(wiz_files())
        in_a = w.db().execute('SELECT (SELECT COUNT(*) FROM wp_drukulator_proof_versions WHERE proof_id=?) + (SELECT COUNT(*) FROM wp_drukulator_proof_images WHERE proof_id=?)', (a, a)).fetchone()[0]
        st, r = call('delete', id=a)
        left = w.db().execute('SELECT COUNT(*) FROM wp_drukulator_proof_images WHERE proof_id=?', (a,)).fetchone()[0]
        check(st == 200 and left == 0 and len(wiz_files()) == n_before - in_a, f'usunięcie kasuje obrazy zestawu razem z plikami ({in_a} plików)')

        # --- aplikacja ---
        page = staff.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        paths = []
        for i, color in enumerate([(240, 120, 20), (120, 20, 240), (20, 200, 200)]):
            p = w.tmp / f'plik{i}.jpg'
            p.write_bytes(jpeg(color))
            paths.append(str(p))
        new_id = save('Koszulki do zestawu', (10, 10, 10))['id']
        page.goto(base + f'/drukulator/wizualki/?id={new_id}')
        page.wait_for_selector('#setBox')
        check('Obrazy w tej wysyłce (1)' in page.inner_text('#setBox') and page.locator('[data-act=extraPick]').count() == 1, 'szczegóły: sekcja zestawu z przyciskami dodawania')
        page.set_input_files('#extraFiles', paths[:2])
        page.wait_for_function('document.querySelectorAll("#setBox .setlist li").length === 3')
        check('Obrazy w tej wysyłce (3)' in page.inner_text('#setBox'), 'dwa pliki wybrane naraz trafiają do zestawu')
        page.click('[data-act=extraAttach]')
        page.wait_for_selector('#attachDlg[open]')
        listing = page.inner_text('#attachList')
        check('Koszulki zielone' in listing and 'Koszulki niebieskie' in listing and 'Koszulki do zestawu' not in listing, 'okno dołączania: inne wizualizacje, bez bieżącej')
        check('ten sam klient lub zlecenie' in listing, 'okno dołączania zaznacza wizualizacje tego samego klienta')
        page.fill('#attachQ', 'zielone')
        check(page.locator('#attachList li').count() == 1, 'wyszukiwanie zawęża listę')
        page.check('#attachList input')
        check(page.is_enabled('#attachGo') and 'Dołącz zaznaczone (1)' in page.inner_text('#attachGo'), 'przycisk pokazuje liczbę zaznaczonych')
        page.screenshot(path=str(w.tmp / 'okno-dolaczania.png'))
        page.click('#attachGo')
        page.wait_for_function('document.querySelectorAll("#setBox .setlist li").length === 4')
        check(not page.locator('#attachDlg[open]').count(), 'okno dołączania zamknięte po dodaniu')
        page.screenshot(path=str(w.tmp / 'szczegoly-zestaw.png'), full_page=True)
        page.once('dialog', lambda d: d.accept())
        page.locator('[data-act=extraRemove]').last.click()
        page.wait_for_function('document.querySelectorAll("#setBox .setlist li").length === 3')
        check(True, 'usunięcie obrazu z zestawu w aplikacji')
        page.click('[data-act=send]')
        page.wait_for_selector('#sendDlg[open]')
        check(page.locator('#sendThumbs img').count() == 3 and '3 obrazy w tej wysyłce' in page.inner_text('#sendSetNote'), 'okno wysyłki pokazuje wszystkie obrazy zestawu')
        msg = page.input_value('#sendMessage')
        check('Przesyłam wizualizacje (3 obrazy) do akceptacji, proszę o potwierdzenie albo wskazanie wybranej.' in msg, 'domyślna treść dla zestawu: ' + repr(msg))
        check('w załącznikach' in page.inner_text('#sendNote'), 'opis wysyłki mówi o załącznikach')
        page.screenshot(path=str(w.tmp / 'okno-wysylki-zestaw.png'))
        page.click('#sendEditSet')
        page.wait_for_function('!document.querySelector("#sendDlg").open')
        page.click('[data-act=send]')
        page.wait_for_selector('#sendDlg[open]')
        page.click('#sendGo')
        page.wait_for_function('!document.querySelector("#sendDlg").open')
        last = w.mails()[-1]
        check(last['category'] == 'customer_proof' and len(last['attachments']) == 3, 'z aplikacji wychodzi mail z 3 załącznikami')
        check(page.locator('#setBox [data-act=extraRemove]').count() == 2 and page.locator('#setBox [data-act=extraPick]').count() == 1, 'wysłana wersja bez odpowiedzi nadal pozwala zmieniać zestaw (klient jeszcze nie odpowiedział)')

        # --- „Wgraj gotowy obraz” z kilkoma plikami naraz ---
        page.click('#newImage')
        page.wait_for_selector('#imgFile', state='attached')
        page.fill('#fTitle', 'Trzy gotowe wizualki')
        page.fill('#fEmail', 'jan@example.com')
        page.set_input_files('#imgFile', paths)
        check('Dodatkowe w tej samej wysyłce (2)' in page.inner_text('#imgMore') and 'plik1.jpg' in page.inner_text('#imgMore'), 'formularz pokazuje, że 2 pliki pójdą jako dodatkowe')
        page.screenshot(path=str(w.tmp / 'formularz-wiele-plikow.png'))
        page.click('[data-act=save]')
        page.wait_for_selector('#setBox')
        page.wait_for_function('document.querySelectorAll("#setBox .setlist li").length === 3')
        check('Trzy gotowe wizualki' in page.inner_text('.dhead'), 'zapis z trzema plikami: wizualizacja z zestawem 3 obrazów')
        page.screenshot(path=str(w.tmp / 'szczegoly-trzy-pliki.png'), full_page=True)
        check(not errors, 'aplikacja bez błędów JS: ' + str(errors))
        browser.close()


if __name__ == '__main__':
    w.main(run)
