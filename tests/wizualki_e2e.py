"""Wizualki: pełny obieg na prawdziwym PHP (php -S) z atrapą WordPressa (tests/wizualki_stub: SQLite, poczta do pliku).

Przechodzi: uprawnienia, edytor koszulek (kolor, grafika, napis, przeciąganie), zapis wersji, wysyłkę maila do klienta,
stronę akceptacji (GET niczego nie zmienia, uwagi, akceptacja, nieaktualna wersja), powiadomienie biura, listę z kropką
nowej odpowiedzi, poprawkę jako nową wersję, usuwanie plików oraz własny obraz zamiast generatora.
Opcjonalnie (D24_SAMPLE_BLUE=/ścieżka/przykład.jpg) porównuje rysunek koszulki z prawdziwą wizualką Druk24.
Użycie: python3 tests/wizualki_e2e.py"""
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
tmp = Path(tempfile.mkdtemp(prefix='d24-wizualki-'))
stub = tmp / 'stub'
site = tmp / 'site'
failures = []
passed = 0


def check(cond, msg):
    global passed
    if cond:
        passed += 1
    else:
        failures.append(msg)
        print('FAIL:', msg)


def build_tree():
    (stub / 'abspath/wp-admin/includes').mkdir(parents=True)
    (stub / 'abspath/wp-admin/includes/upgrade.php').write_text('<?php\n')
    (site / 'drukulator').mkdir(parents=True)
    shutil.copy(root / 'tests/wizualki_stub/wp-load.php', site / 'wp-load.php')
    for name in ('staff-auth-lib.php', 'mail-audit-lib.php'):
        shutil.copy(root / 'tests/wizualki_stub' / name, site / 'drukulator' / name)
    # prawdziwa Produkcja (zlecenia, pliki, dziennik) na atrapie WordPressa; atrapa dotyczy tylko WP, poczty i logowania
    for name in ('order-status-lib.php', 'production-lib.php'):
        shutil.copy(root / name, site / 'drukulator' / name)
    shutil.copytree(root / 'produkcja', site / 'drukulator/produkcja')
    shutil.copy(root / 'wizualki-lib.php', site / 'drukulator/wizualki-lib.php')
    shutil.copy(root / 'wizualka.php', site / 'drukulator/wizualka.php')
    shutil.copytree(root / 'wizualki', site / 'drukulator/wizualki')


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def make_assets():
    logo = Image.new('RGBA', (800, 600), (0, 0, 0, 0))
    d = ImageDraw.Draw(logo)
    d.ellipse((40, 40, 760, 560), fill=(230, 40, 60, 255))
    d.rectangle((250, 230, 550, 370), fill=(255, 255, 255, 255))
    logo.save(tmp / 'logo.png')
    photo = Image.new('RGB', (1800, 1000), (240, 240, 235))
    ImageDraw.Draw(photo).rectangle((200, 150, 1600, 850), fill=(30, 120, 200))
    photo.save(tmp / 'gotowa.jpg', quality=90)


def php_cli(code, mail_fail=False):
    """Uruchamia fragment PHP z załadowaną biblioteką i atrapą WordPressa (poza serwerem WWW)."""
    script = tmp / 'cli.php'
    script.write_text("<?php\n$_SERVER['HTTP_HOST'] = '127.0.0.1';\nrequire " + json.dumps(str(site / 'wp-load.php')) + ";\nrequire " + json.dumps(str(site / 'drukulator/wizualki-lib.php')) + ";\nd24_proofs_install();\n" + code + "\n")
    env = dict(os.environ, D24_STUB_DIR=str(stub), D24_STUB_MAIL_FAIL='1' if mail_fail else '0')
    done = subprocess.run(['php', str(script)], env=env, capture_output=True, text=True)
    if done.returncode != 0 or 'Warning' in done.stderr or 'Fatal' in done.stdout:
        failures.append('php cli: ' + done.stdout[-300:] + done.stderr[-300:])
    return done.stdout.strip()


def db():
    con = sqlite3.connect(stub / 'db.sqlite')
    con.row_factory = sqlite3.Row
    return con


def proofs():
    return [dict(r) for r in db().execute('SELECT * FROM wp_drukulator_proofs ORDER BY id')]


def versions(proof_id):
    return [dict(r) for r in db().execute('SELECT * FROM wp_drukulator_proof_versions WHERE proof_id=? ORDER BY version', (proof_id,))]


def mails():
    path = stub / 'mails.jsonl'
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def main(runner=None):
    build_tree()
    make_assets()
    port = free_port()
    base = f'http://127.0.0.1:{port}'
    env = dict(os.environ, D24_STUB_DIR=str(stub), PHP_CLI_SERVER_WORKERS='4')
    server = subprocess.Popen(['php', '-S', f'127.0.0.1:{port}', '-t', str(site)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        for _ in range(50):
            try:
                socket.create_connection(('127.0.0.1', port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.1)
        (runner or run)(base)
    finally:
        server.terminate()
        err = server.stderr.read().decode('utf-8', 'replace')
        php_errors = [line for line in err.splitlines() if re.search(r'PHP (Warning|Fatal|Notice|Parse|Deprecated)', line)]
        check(not php_errors, 'błędy PHP w logu serwera: ' + '; '.join(php_errors[:5]))
        if os.environ.get('D24_OUT'):
            out = Path(os.environ['D24_OUT'])
            out.mkdir(parents=True, exist_ok=True)
            for shot in tmp.glob('*.png'):
                if shot.name not in ('logo.png',):
                    shutil.copy(shot, out / shot.name)
        shutil.rmtree(tmp, ignore_errors=True)
    print(f'{passed} sprawdzeń OK, {len(failures)} błędów')
    sys.exit(1 if failures else 0)


def run(base):
    api = base + '/drukulator/wizualki/api.php'
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        # --- uprawnienia ---
        anon = browser.new_context(extra_http_headers={'Cookie': 'staff=off'})
        r = anon.request.get(api)
        check(r.status == 401, f'wylogowany dostaje 401, jest {r.status}')
        noperm = browser.new_context(extra_http_headers={'Cookie': 'staff=noperm'})
        r = noperm.request.get(api)
        check(r.status == 403, f'bez uprawnienia 403, jest {r.status}')
        r = noperm.request.get(base + '/drukulator/wizualki/image.php?id=1&v=1')
        check(r.status == 403, 'image.php bez uprawnienia: 403')
        r = browser.new_context().request.get(base + '/drukulator/wizualka.php?t=' + 'a' * 32)
        check(r.status == 404, 'nieznany token: 404')
        r = browser.new_context().request.get(base + '/drukulator/wizualka.php?t=../../etc')
        check(r.status == 404, 'podejrzany token: 404')

        staff = browser.new_context(viewport={'width': 1400, 'height': 1000})
        page = staff.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.goto(base + '/drukulator/wizualki/')
        page.wait_for_selector('#plist .empty')
        check('Nie ma jeszcze' in page.inner_text('#plist'), 'pusta lista pokazuje podpowiedź')
        check(page.inner_text('#meName') == 'Dawid Gracz', 'nazwa zalogowanego w nagłówku')

        # --- edytor koszulek ---
        page.click('#newTshirt')
        page.wait_for_selector('.ed-canvas')
        page.wait_for_function('document.querySelectorAll(".ed-swatch").length === 46')
        check(True, 'paleta ma 46 kolorów')
        page.fill('#fTitle', 'Koszulki Kinderland')
        page.fill('#fName', 'Anna Kowalska')
        page.fill('#fEmail', 'anna@example.com')
        page.fill('#fRef', 'D24-TEST-1')
        page.click('.ed-swatch[title^="05"]')
        check('05' in page.inner_text('.ed-cname'), 'wybrany kolor widoczny w podpisie: ' + page.inner_text('.ed-cname'))
        page.set_input_files('.ed-file', str(tmp / 'logo.png'))
        page.wait_for_selector('.ed-layers li:not(.ed-empty)')
        page.click('[data-add=txt]')
        page.fill('.ed-props textarea[data-prop=text]', 'TATA JEST OK')
        page.click('.ed-seg [data-side=back]')
        page.set_input_files('.ed-file', str(tmp / 'logo.png'))
        page.wait_for_selector('.ed-layers li:not(.ed-empty)')
        page.click('.ed-seg [data-side=front]')
        check(page.locator('.ed-layers li:not(.ed-empty)').count() == 2, 'przód ma 2 warstwy')

        # przeciąganie grafiki z przodu: zaznacz ją z listy, potem złap na podglądzie
        page.click('.ed-layers li:last-child .ed-pick')
        box = page.locator('.ed-canvas').bounding_box()
        sx, sy = box['width'] / 2576, box['height'] / 1449
        px, py = box['x'] + (22 + 0.5012 * 1203) * sx, box['y'] + (101 + 0.30 * 1212) * sy
        page.mouse.move(px, py)
        page.mouse.down()
        page.mouse.move(px + 70, py + 40, steps=6)
        page.mouse.up()
        check(page.locator('.ed-layers li.on').count() == 1, 'po przeciągnięciu warstwa nadal zaznaczona (kliknięcie w podgląd jej nie odznacza)')
        page.screenshot(path=str(tmp / 'edytor.png'))

        page.click('[data-act=save]')
        page.wait_for_selector('.dhead h1:has-text("Koszulki Kinderland")', timeout=15000)
        row = proofs()[0]
        check(row['status'] == 'draft' and row['version'] == 1, 'po zapisie: szkic, wersja 1')
        check(row['customer_email'] == 'anna@example.com' and row['order_ref'] == 'D24-TEST-1', 'dane klienta zapisane')
        v1 = versions(row['id'])[0]
        path = stub / 'files/wizualki' / v1['file']
        check(path.is_file() and path.read_bytes()[:3] == b'\xff\xd8\xff', 'plik JPG leży w katalogu poza stroną')
        check((v1['width'], v1['height']) == (2576, 1449), f"wymiary obrazu 2576×1449, jest {v1['width']}×{v1['height']}")
        check(v1['bytes'] <= 1800000 or v1['bytes'] <= 2000000, f"rozmiar JPG {v1['bytes']} mieści się w limicie plików hostingu")
        spec = json.loads(v1['spec'])
        check(len(spec['front']) == 2 and len(spec['back']) == 1, 'opis edytora ma warstwy: przód 2, tył 1')
        moved = [l for l in spec['front'] if l['t'] == 'txt'][0]   # napis leży na wierzchu, więc to jego łapie mysz
        check(moved['cx'] > 0.55 and moved['cy'] > 0.32, f"przeciągnięcie zmieniło położenie: {moved['cx']:.3f},{moved['cy']:.3f}")
        check(spec['color']['hex'].lower() != '#e7e9e7', 'kolor koszulki zmieniony w opisie')
        page.wait_for_function('document.querySelector(".dimg img") && document.querySelector(".dimg img").naturalWidth === 2576')
        check(True, 'szczegóły pokazują obraz 2576 px')
        check(page.locator('[data-act=send]').is_enabled(), 'przycisk wysyłki aktywny (jest e-mail)')

        # --- obraz niedostępny publicznie, dopóki nie wysłano ---
        r = browser.new_context().request.get(base + f"/drukulator/wizualka.php?t={row['token']}&img=1")
        check(r.status == 404, 'szkic nie jest dostępny dla klienta przez link z obrazem')
        r = browser.new_context().request.get(base + f"/drukulator/wizualka.php?t={row['token']}")
        check('w przygotowaniu' in r.text(), 'klient widzi, że wizualizacja jest w przygotowaniu')

        # --- wysyłka ---
        page.click('[data-act=send]')
        page.wait_for_selector('#sendDlg[open]')
        msg = page.input_value('#sendMessage')
        check(msg == 'Dzień dobry,\n\nPrzesyłam wizualizację koszulek do akceptacji, proszę o potwierdzenie.\n\nPozdrawiam,\nDawid Gracz', 'domyślna treść jak w mailach Andrzeja: ' + repr(msg))
        check(page.input_value('#sendSubject') == 'Wizualizacja do akceptacji – Koszulki Kinderland', 'domyślny temat')
        page.click('#sendGo')
        page.wait_for_function('!document.querySelector("#sendDlg").open')
        sent = mails()
        check(len(sent) == 1 and sent[0]['category'] == 'customer_proof', 'poszedł 1 mail do klienta')
        mail = sent[0]
        check(mail['to'] == 'anna@example.com', 'mail do klienta na właściwy adres')
        att = mail['attachments']
        check(len(att) == 1 and att[0]['exists'] and att[0]['jpeg'] and re.match(r'druk24-koszulki-kinderland-v1\.jpg$', att[0]['name']), 'załącznik JPG o czytelnej nazwie: ' + json.dumps(att))
        bcc = [h for h in mail['headers'] if h.lower().startswith('bcc:')]
        check(bcc == ['Bcc: koszulki@druk24.szczecin.pl'], 'ukryta kopia tylko na koszulki@ (nie na biuro@): ' + json.dumps(bcc))
        check(not any(h.lower().startswith('cc:') for h in mail['headers']), 'brak widocznej kopii (Cc)')
        check('From: Druk24 <koszulki@druk24.szczecin.pl>' in mail['headers'] and 'Reply-To: Druk24 <koszulki@druk24.szczecin.pl>' in mail['headers'], 'nadawca i adres do odpowiedzi to koszulki@ (odpowiedzi klientów nie idą do biura): ' + json.dumps([h for h in mail['headers'] if h.lower().startswith(('from:', 'reply-to:'))]))
        check('Dzień dobry' in mail['message'] and 'Pozdrawiam' in mail['message'], 'treść wiadomości w mailu')
        token = row['token']
        check(f'wizualka.php?t={token}&amp;a=ok' in mail['message'] and f'wizualka.php?t={token}&amp;a=changes' in mail['message'], 'przyciski OK i uwagi prowadzą na stronę klienta')
        check(f'img={1}' in mail['message'], 'podgląd obrazu w mailu')
        row = proofs()[0]
        check(row['status'] == 'sent' and versions(row['id'])[0]['send_count'] == 1, 'status „wysłano”')

        # --- strona klienta ---
        client = browser.new_context(viewport={'width': 420, 'height': 900})
        cp = client.new_page()
        cerrors = []
        cp.on('pageerror', lambda e: cerrors.append(str(e)))
        cp.goto(base + f'/drukulator/wizualka.php?t={token}&a=ok')
        cp.wait_for_selector('h1:has-text("Koszulki Kinderland")')
        cp.wait_for_function('document.querySelector(".shot img").naturalWidth === 2576')
        check(cp.locator('#panel-ok.open').count() == 1, 'przycisk „Wszystko OK” z maila otwiera potwierdzenie')
        check(versions(row['id'])[0]['response'] == '', 'samo otwarcie linku z maila niczego nie zatwierdza')
        cp.screenshot(path=str(tmp / 'klient-ok.png'), full_page=True)
        cp.click('[data-pick=changes]')
        cp.click('#panel-changes .send')
        cp.wait_for_selector('.banner.err')
        check('co mamy poprawić' in cp.inner_text('.banner.err').lower(), 'puste uwagi są odrzucone z podpowiedzią')
        cp.fill('#comment', 'Napis na plecach większy, a tło ciemniejsze.')
        cp.click('#panel-changes .send')
        cp.wait_for_selector('.banner.warn:has-text("uwagi dotarły")')
        v = versions(row['id'])[0]
        row = proofs()[0]
        check(v['response'] == 'changes' and 'Napis na plecach' in v['response_comment'] and row['status'] == 'changes' and row['unseen'] == 1, 'uwagi zapisane, status „poprawki”, nowa odpowiedź nieobejrzana')
        office = [m for m in mails() if m['category'] == 'office_proof']
        check(len(office) == 1 and 'Uwagi do wizualizacji' in office[0]['subject'] and 'Napis na plecach' in office[0]['message'], 'biuro dostało mail z uwagami')
        check(any('Reply-To: anna@example.com' == h for h in office[0]['headers']), 'odpowiedź do biura trafia do klienta')
        check(not cerrors, 'brak błędów JS na stronie klienta: ' + str(cerrors))

        # --- lista pokazuje nową odpowiedź ---
        page.goto(base + '/drukulator/wizualki/')
        page.wait_for_selector('#plist .item')
        check(page.locator('#plist .dot').count() == 1, 'lista: kropka przy nowej odpowiedzi')
        check('(1)' in page.title(), 'tytuł karty pokazuje liczbę nowych odpowiedzi')
        page.click('#plist .item')
        page.wait_for_selector('.answer.changes:has-text("prosi o poprawki")')
        check('Napis na plecach większy' in page.inner_text('.answer'), 'szczegóły pokazują uwagi klienta')
        page.screenshot(path=str(tmp / 'szczegoly.png'))
        check(proofs()[0]['unseen'] == 0, 'otwarcie szczegółów oznacza odpowiedź jako obejrzaną')
        check(page.locator('[data-act=send]').is_disabled(), 'po odpowiedzi klienta nie wysyłamy tej samej wersji ponownie')

        # --- poprawka jako nowa wersja ---
        page.click('[data-act=edit]')
        page.wait_for_selector('.ed-canvas')
        page.wait_for_function('document.querySelectorAll(".ed-layers li:not(.ed-empty)").length === 2')
        check(page.input_value('#fTitle') == 'Koszulki Kinderland', 'edycja wczytuje dane')
        check('Nowa wersja' in page.inner_text('.dhead h1'), 'nagłówek mówi, że powstanie nowa wersja')
        page.click('.ed-swatch[title^="01"]')
        page.click('[data-act=save]')
        page.wait_for_selector('.vers li:nth-child(2)')
        row = proofs()[0]
        vs = versions(row['id'])
        check(row['version'] == 2 and row['status'] == 'draft' and len(vs) == 2, 'powstała wersja 2 (szkic)')
        check(vs[0]['response'] == 'changes' and vs[1]['sent_at'] is None, 'wersja 1 zachowała odpowiedź klienta, wersja 2 nie jest wysłana')
        check(json.loads(vs[1]['spec'])['color']['hex'] != json.loads(vs[0]['spec'])['color']['hex'], 'nowa wersja ma inny kolor')
        # klient dalej widzi wersję 1 (szkic nowszej jest ukryty)
        cp.goto(base + f'/drukulator/wizualka.php?t={token}')
        check(cp.locator('.banner.warn:has-text("poprawki")').count() == 1 and 'wersja' not in cp.inner_text('.meta'), 'klient widzi jeszcze wersję 1 z jego uwagami')

        page.click('[data-act=send]')
        page.wait_for_selector('#sendDlg[open]')
        check('poprawioną wizualizację koszulek' in page.input_value('#sendMessage'), 'treść dla kolejnej wersji mówi o poprawionej wizualizacji')
        page.click('#sendGo')
        page.wait_for_function('!document.querySelector("#sendDlg").open')
        check(len([m for m in mails() if m['category'] == 'customer_proof']) == 2, 'wysłano drugi mail')
        check('v2.jpg' in mails()[-1]['attachments'][0]['name'], 'załącznik wersji 2')

        # --- klient odpowiada na starą wersję (formularz sprzed nowej wersji) i potem akceptuje nową ---
        cp.goto(base + f'/drukulator/wizualka.php?t={token}')
        cp.wait_for_selector('.choice')
        check('wersja 2' in cp.inner_text('.meta'), 'klient widzi wersję 2')
        stale = cp.evaluate('''async (t) => { const f=new FormData(); f.set('t',t); f.set('version','1'); f.set('response','ok'); f.set('comment','');
            const csrf=document.querySelector('input[name=csrf]').value; f.set('csrf',csrf); const r=await fetch(location.pathname,{method:'POST',body:f}); return [r.status, await r.text()]; }''', token)
        check(stale[0] in (400, 409) and 'wymaga' not in stale[1] or stale[0] == 409 or 'wygasł' in stale[1], f'odpowiedź na starą wersję jest odrzucona (status {stale[0]})')
        check(versions(row['id'])[1]['response'] == '', 'stara odpowiedź nie trafiła do wersji 2')
        bad = cp.evaluate('''async (t) => { const f=new FormData(); f.set('t',t); f.set('version','2'); f.set('response','ok'); f.set('csrf','zly'); const r=await fetch(location.pathname,{method:'POST',body:f}); return [r.status, await r.text()]; }''', token)
        check('wygasł' in bad[1] and versions(row['id'])[1]['response'] == '', 'zły token formularza odrzucony')
        cp.click('[data-pick=ok]')
        cp.fill('#okName', 'Anna Kowalska')
        cp.click('#panel-ok .send')
        cp.wait_for_selector('.banner.ok:has-text("zaakceptowana")')
        vs = versions(row['id'])
        row = proofs()[0]
        check(vs[1]['response'] == 'ok' and vs[1]['response_name'] == 'Anna Kowalska' and row['status'] == 'approved', 'akceptacja wersji 2 zapisana z podpisem')
        office = [m for m in mails() if m['category'] == 'office_proof']
        check(len(office) == 2 and 'zaakceptowana' in office[1]['subject'], 'biuro dostało mail o akceptacji')
        cp.goto(base + f'/drukulator/wizualka.php?t={token}')
        check(cp.locator('#again').count() == 1 and cp.locator('#choiceWrap[hidden]').count() == 1, 'po odpowiedzi jest tylko „Chcę zmienić odpowiedź”')
        cp.click('#again')
        check(cp.locator('.choice').is_visible(), 'można zmienić odpowiedź')

        # --- staff: akceptacja widoczna, stary obraz wersji dostępny ---
        page.goto(base + '/drukulator/wizualki/?id=' + str(row['id']))
        page.wait_for_selector('.answer:has-text("zaakceptował")')
        check(page.locator('.vers li').count() == 2, 'historia ma 2 wersje')
        r = staff.request.get(base + f"/drukulator/wizualki/image.php?id={row['id']}&v=1")
        check(r.status == 200 and r.headers['content-type'] == 'image/jpeg', 'staff pobiera obraz wersji 1')
        r = staff.request.get(base + f"/drukulator/wizualki/image.php?id={row['id']}&v=2&dl=1")
        check('attachment' in r.headers.get('content-disposition', '') and 'koszulki-kinderland-v2' in r.headers.get('content-disposition', ''), 'pobranie JPG ma sensowną nazwę')

        # --- własny obraz zamiast generatora ---
        page.click('#newImage')
        page.fill('#fTitle', 'Baner Testowy')
        page.fill('#fEmail', 'jan@example.com')
        page.set_input_files('#imgFile', str(tmp / 'gotowa.jpg'))
        page.wait_for_selector('#imgPreview:not([hidden])')
        page.click('[data-act=save]')
        page.wait_for_selector('.dhead h1:has-text("Baner Testowy")')
        second = proofs()[1]
        v = versions(second['id'])[0]
        check(second['kind'] == 'image' and v['spec'] in ('', None) and v['width'] <= 2576, 'własny obraz zapisany bez opisu edytora')
        page.click('[data-act=send]')
        page.wait_for_selector('#sendDlg[open]')
        check(page.input_value('#sendMessage').splitlines()[2] == 'Przesyłam wizualizację do akceptacji, proszę o potwierdzenie.', 'treść dla zwykłej wizualizacji')
        page.click('#sendCancel')

        # --- zmiana adresu przy wysyłce ---
        page.click('[data-act=send]')
        page.wait_for_selector('#sendDlg[open]')
        page.fill('#sendTo', 'inny@example.com')
        page.click('#sendGo')
        page.wait_for_function('!document.querySelector("#sendDlg").open')
        check(mails()[-1]['to'] == 'inny@example.com' and proofs()[1]['customer_email'] == 'inny@example.com', 'zmieniony adres zapisany i użyty')

        # --- błąd poczty: wiadomość nieprzyjęta nie może oznaczać wizualizacji jako wysłanej ---
        left = proofs()[1]
        before = versions(left['id'])[-1]['send_count']
        out = php_cli(f'''[$ok, $msg, $code] = d24_proofs_send({left['id']}, '', 'Treść', array('display_name' => 'X')); echo json_encode(array($ok, $code));''', mail_fail=True)
        check(json.loads(out) == [False, 502], 'nieprzyjęty mail: błąd 502 zamiast „wysłano”: ' + out)
        check(versions(left['id'])[-1]['send_count'] == before, 'liczba wysyłek nie rośnie po nieudanym mailu')
        out = php_cli(f'''[$ok, $msg, $code] = d24_proofs_send({left['id']}, '', '   ', array('display_name' => 'X')); echo json_encode(array($ok, $code));''')
        check(json.loads(out) == [False, 422], 'pusta treść maila jest odrzucona')

        # --- usuwanie ---
        files_before = len(list((stub / 'files/wizualki').glob('*.jpg')))
        page.once('dialog', lambda d: d.accept())
        page.click('[data-act=delete]')
        page.wait_for_selector('.panel.empty')
        check(len(proofs()) == 1, 'wizualizacja usunięta z bazy')
        files_after = len(list((stub / 'files/wizualki').glob('*.jpg')))
        check(files_after == files_before - 1, f'plik usunięty z dysku ({files_before} → {files_after})')
        check(not [e for e in errors if 'ERR_' not in e and 'fonts.g' not in e], 'brak błędów JS w aplikacji: ' + str(errors[:3]))

        # --- sprzątanie: wizualizacje bez zmian od roku znikają razem z plikami ---
        kept = proofs()[0]
        old_files = len(list((stub / 'files/wizualki').glob('*.jpg')))
        php_cli(f'''global $wpdb; $wpdb->query("UPDATE " . d24_proofs_table() . " SET updated_at = '2020-01-01 00:00:00' WHERE id = {kept['id']}"); d24_proofs_cleanup();''')
        check(len(proofs()) == 0 and len(list((stub / 'files/wizualki').glob('*.jpg'))) < old_files, 'stara wizualizacja sprzątnięta razem z plikiem')

        # --- zgodność rysunku z prawdziwą wizualką Druk24 ---
        sample = os.environ.get('D24_SAMPLE_BLUE')
        if sample and Path(sample).is_file():
            compare_with_sample(page, base, sample)
        browser.close()


def compare_with_sample(page, base, sample):
    import numpy as np
    import base64
    import io
    page.goto(base + '/drukulator/wizualki/')
    page.wait_for_selector('#plist')
    b64 = page.evaluate('''async () => {
      const host = document.createElement('div'); document.body.appendChild(host);
      const ed = D24Editor.create({root: host, assetBase: 'assets/', swatches: []});
      await ed.ready;
      ed.load({color: {name: '', hex: '#4979b7'}, front: [], back: []});
      const blob = await ed.exportBlob(20000000);
      const buf = new Uint8Array(await blob.arrayBuffer()); let s = ''; buf.forEach(b => s += String.fromCharCode(b)); return btoa(s); }''')
    mine = np.array(Image.open(io.BytesIO(base64.b64decode(b64))).convert('RGB')).astype(int)
    ref = np.array(Image.open(sample).convert('RGB')).astype(int)
    check(mine.shape == ref.shape, f'wymiary rysunku zgodne z wizualką: {mine.shape} vs {ref.shape}')
    mask = np.ones(ref.shape[:2], bool)
    mask[:150, 1100:1480] = False            # logo (kółko bywa różnie podkolorowane)
    mask[240:480, 680:900] = False           # nadruk na przodzie
    mask[200:660, 1700:2250] = False         # nadruk na plecach
    diff = np.abs(mine - ref).mean(axis=2)
    if os.environ.get('D24_OUT'):
        out = Path(os.environ['D24_OUT'])
        out.mkdir(parents=True, exist_ok=True)
        Image.fromarray(mine.astype('uint8')).save(out / 'moja.png')
        Image.fromarray((np.clip(diff * 4, 0, 255) * mask).astype('uint8')).save(out / 'roznica_x4.png')
    print('średnia różnica od wzorca: %.2f, piksele >40: %.3f%%' % (diff[mask].mean(), (diff[mask] > 40).mean() * 100))
    check(diff[mask].mean() < 2.0, 'rysunek koszulki praktycznie identyczny z oryginalną wizualką')
    check((diff[mask] > 40).mean() < 0.007, 'wyraźne różnice tylko na cienkich krawędziach konturu (zaokrąglenia i artefakty JPG wzorca)')


if __name__ == '__main__':
    main()
