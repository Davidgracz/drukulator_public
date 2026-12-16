"""Produkcja 0.26.53: znacznik „Czeka na plik” przy zleceniach, w których klient wybrał „plik doślę później”
(send-order.php dopisuje do uwag linię „Plik: klient dośle plik później …”). Znacznik znika, gdy zlecenie ma ścieżkę do pliku;
zlecenia z dołączonym plikiem go nie mają. Prawdziwy PHP z atrapą WordPressa. Użycie: python3 tests/produkcja_plik_pozniej_e2e.py"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wizualki_e2e as w  # noqa: E402

check = w.check
FULL = "array('id'=>7,'username'=>'dawid','display_name'=>'Dawid Gracz','permissions'=>array('proofs_manage','orders_view','orders_production'),'is_admin'=>false)"
LATER = 'Plik: klient dośle plik później — bezpłatna weryfikacja przed drukiem po otrzymaniu pliku.'
ATTACHED = 'Plik: dołączono 1 — do bezpłatnej weryfikacji przed drukiem.'


def make(rows):
    code = ("d24_jobs_install(); $u = " + FULL + "; $out = array();"
            "foreach (json_decode(" + json.dumps(json.dumps(rows, ensure_ascii=False)) + ", true) as $row) {"
            " $r = d24_jobs_create($row + array('items' => array(array('title' => 'Zlecenie', 'price' => '50', 'qty' => 1)), 'total' => '50'), $u); $out[] = $r[3]['order_id']; }"
            "echo json_encode($out);")
    return json.loads(w.php_cli(code))


def run(base):
    x, y, z, v = make([
        {'customer_name': 'Bez pliku', 'customer_notes': 'Termin, pakowanie\n' + LATER},
        {'customer_name': 'Plik dosłany', 'customer_notes': LATER, 'file_path': '\\\\serwer\\pliki\\y.pdf'},
        {'customer_name': 'Plik w zamówieniu', 'customer_notes': ATTACHED},
        {'customer_name': 'Zwykłe zlecenie', 'customer_notes': ''},
    ])
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        errors = []
        ctx = browser.new_context(extra_http_headers={'Cookie': 'staff=full'}, viewport={'width': 1400, 'height': 900})
        page = ctx.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + '/drukulator/produkcja/')
        page.wait_for_selector(f'.ticket[data-id="{x}"]')
        tag = lambda oid: page.locator(f'.ticket[data-id="{oid}"] .tag.file-wait')
        check(tag(x).count() == 1 and tag(x).inner_text() == 'Czeka na plik', 'zlecenie „plik doślę później” ma znacznik „Czeka na plik”')
        check(tag(y).count() == 0, 'zlecenie ze ścieżką do pliku nie ma znacznika')
        check(tag(z).count() == 0, 'zlecenie z dołączonym plikiem nie ma znacznika')
        check(tag(v).count() == 0, 'zwykłe zlecenie nie ma znacznika')
        page.click(f'.ticket[data-id="{x}"] .name')
        page.wait_for_selector('#drawer:not([hidden])')
        check('klient dośle plik później' in page.locator('#drawer').inner_text(), 'w karcie zlecenia, w uwagach z zamówienia, widać informację o pliku „później”')
        page.screenshot(path=str(Path(__import__('os').environ.get('PLIK_SHOTS') or w.tmp) / 'produkcja-czeka-na-plik.png'))
        check(not errors, 'błędy JS: ' + '; '.join(errors))
        browser.close()


if __name__ == '__main__':
    w.main(run)
