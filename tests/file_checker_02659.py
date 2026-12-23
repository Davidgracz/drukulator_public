"""0.26.59: silnik „Sprawdź plik” (js/file-checker.js) — analiza PDF / JPG / PNG na plikach testowych budowanych w locie (reportlab, pikepdf, qpdf, PIL, Chromium)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
tmp = Path(tempfile.mkdtemp(prefix='d24-fc-'))
fails = []
checks = 0


def check(cond, label):
    global checks
    checks += 1
    if not cond:
        fails.append(label)
        print('FAIL', label, flush=True)


from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image
import pikepdf

ttf = next(iter(sorted(Path('/usr/share/fonts').rglob('*.ttf'))), None)
EMB = 'Helvetica'
if ttf:
    pdfmetrics.registerFont(TTFont('EmbFont', str(ttf)))
    EMB = 'EmbFont'
fogra = Path('/usr/share/texlive/texmf-dist/tex/generic/colorprofiles/FOGRA39L_coated.icc')

# --- obrazy
Image.new('RGB', (600, 400), (200, 30, 30)).save(tmp / 'photo_600x400.jpg', dpi=(72, 72))
Image.new('RGB', (2480, 3508), (30, 120, 200)).save(tmp / 'big_a4_300.png', dpi=(300, 300))
Image.new('CMYK', (1200, 800), (0, 255, 255, 0)).save(tmp / 'cmyk.jpg', dpi=(300, 300))
Image.new('RGB', (200, 100), (10, 10, 10)).save(tmp / 'small.png')
Image.new('L', (400, 400), 128).save(tmp / 'gray.jpg', dpi=(150, 150))
(tmp / 'fake.pdf').write_bytes(b'to nie jest pdf, tylko tekst')

# --- PDF-y
w, h = (148 + 6) * mm, (210 + 6) * mm
c = canvas.Canvas(str(tmp / 'a5_bleed3_cmyk.pdf'), pagesize=(w, h))
c.setTrimBox((3 * mm, 3 * mm, w - 3 * mm, h - 3 * mm)); c.setBleedBox((0, 0, w, h))
c.setFillColorCMYK(0.8, 0.2, 0, 0); c.rect(0, 0, w, h, fill=1, stroke=0)
c.setFillColorCMYK(0, 0, 0, 1); c.setFont(EMB, 12); c.drawString(20 * mm, 100 * mm, 'Hello Druk24'); c.save()

w, h = (148 + 3) * mm, (210 + 3) * mm   # 1,5 mm spadu
c = canvas.Canvas(str(tmp / 'a5_bleed15.pdf'), pagesize=(w, h))
c.setTrimBox((1.5 * mm, 1.5 * mm, w - 1.5 * mm, h - 1.5 * mm)); c.setBleedBox((0, 0, w, h))
c.setFillColorCMYK(0.8, 0.2, 0, 0); c.rect(0, 0, w, h, fill=1, stroke=0); c.save()

c = canvas.Canvas(str(tmp / 'a4_rgb_img.pdf'), pagesize=(210 * mm, 297 * mm))
c.setFillColorRGB(1, 0, 0); c.rect(10 * mm, 10 * mm, 50 * mm, 50 * mm, fill=1, stroke=0)
c.drawImage(str(tmp / 'photo_600x400.jpg'), 20 * mm, 150 * mm, width=100 * mm, height=66.7 * mm)
c.setFillColorRGB(0, 0, 0); c.setFont('Helvetica', 5); c.drawString(20 * mm, 100 * mm, 'maly napis'); c.save()

c = canvas.Canvas(str(tmp / 'overprint.pdf'), pagesize=(216 * mm, 303 * mm))
c.setFillOverprint(True); c.setFillColorCMYK(0, 0, 0, 0); c.rect(10 * mm, 10 * mm, 30 * mm, 30 * mm, fill=1, stroke=0); c.save()

c = canvas.Canvas(str(tmp / 'richblack.pdf'), pagesize=(216 * mm, 303 * mm))
c.setFillColorCMYK(0.6, 0.5, 0.5, 1); c.setFont(EMB, 9); c.drawString(20 * mm, 100 * mm, 'maly rich black'); c.save()

c = canvas.Canvas(str(tmp / 'a4_plus3_nobox.pdf'), pagesize=(216 * mm, 303 * mm))
c.setFillColorCMYK(0, 0, 0, 1); c.rect(0, 0, 50, 50, fill=1); c.save()

c = canvas.Canvas(str(tmp / 'mixed_sizes.pdf'), pagesize=(210 * mm, 297 * mm))
c.drawString(20 * mm, 100 * mm, 'strona 1'); c.showPage(); c.setPageSize((297 * mm, 420 * mm)); c.drawString(20 * mm, 100 * mm, 'strona 2'); c.save()

c = canvas.Canvas(str(tmp / 'highres.pdf'), pagesize=(210 * mm, 297 * mm))
c.drawImage(str(tmp / 'big_a4_300.png'), 0, 0, width=210 * mm, height=297 * mm); c.save()

c = canvas.Canvas(str(tmp / 'lowres_large.pdf'), pagesize=(1000 * mm, 700 * mm))
c.drawImage(str(tmp / 'photo_600x400.jpg'), 0, 0, width=1000 * mm, height=666 * mm); c.save()   # 600 px / 39,4 in = 15 ppi

# PDF z profilem docelowym FOGRA39 (OutputIntent)
src = tmp / 'a5_bleed3_cmyk.pdf'
with pikepdf.open(src) as pdf:
    if fogra.exists():
        icc = pdf.make_stream(fogra.read_bytes()); icc.N = 4
        pdf.Root.OutputIntents = pikepdf.Array([pikepdf.Dictionary(Type=pikepdf.Name.OutputIntent, S=pikepdf.Name('/GTS_PDFX'), OutputConditionIdentifier=pikepdf.String('FOGRA39'), Info=pikepdf.String('Coated FOGRA39'), DestOutputProfile=icc)])
    pdf.docinfo['/GTS_PDFXVersion'] = pikepdf.String('PDF/X-1a:2001')
    pdf.save(tmp / 'a5_fogra_pdfx.pdf')

subprocess.run(['qpdf', '--object-streams=generate', '--compress-streams=y', str(tmp / 'a5_bleed3_cmyk.pdf'), str(tmp / 'a5_objstm.pdf')], check=True)
subprocess.run(['qpdf', '--encrypt', 'user', 'owner', '256', '--', str(tmp / 'a4_rgb_img.pdf'), str(tmp / 'enc.pdf')], check=True)
data = (tmp / 'a5_bleed3_cmyk.pdf').read_bytes()
(tmp / 'truncated.pdf').write_bytes(data[: len(data) // 2])
(tmp / 'Ulotka Firmy Żółć 100%.pdf').write_bytes(data)
(tmp / 'Ulotka_FirmaXYZ_A5_CMYK.pdf').write_bytes(data)

# PDF z Chromium (RGB, fonty osadzone, tekst, obraz) — rzeczywisty plik „z programu”
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, executable_path='/usr/bin/chromium', args=['--no-sandbox', '--disable-dev-shm-usage'])
    page = browser.new_page()
    page.set_content('<html><body style="margin:0"><h1 style="color:#c00;font-family:sans-serif">Zażółć gęślą jaźń</h1><p style="font-size:7pt;color:#222">Drobny tekst siedem punktów.</p>'
                     '<img src="data:image/png;base64,%s" style="width:60mm"></body></html>' % __import__('base64').b64encode((tmp / 'small.png').read_bytes()).decode())
    page.pdf(path=str(tmp / 'chromium_a4.pdf'), format='A4', print_background=True)
    browser.close()

# --- uruchomienie silnika w Node
runner = tmp / 'run.cjs'
runner.write_text('''
const fs = require('fs'), path = require('path');
const FC = require(%s);
(async () => {
  const dir = %s, out = {};
  for (const f of fs.readdirSync(dir).sort()) {
    if (f.endsWith('.cjs')) continue;
    const bytes = new Uint8Array(fs.readFileSync(path.join(dir, f)));
    const a = await FC.analyzeFile(bytes, f);
    const scenarios = { auto: {}, a5: { format: { w: 148, h: 210 } }, a4: { format: { w: 210, h: 297 } }, a4large: { format: { w: 210, h: 297 }, kind: 'large' }, big: { format: { w: 1000, h: 700 }, kind: 'large' } };
    out[f] = { analysis: JSON.parse(JSON.stringify(a, (k, v) => v instanceof Set ? [...v] : v)), reports: {} };
    if (f === 'a4_rgb_img.pdf' || f === 'a5_objstm.pdf') {           // przeglądarka bez DecompressionStream: treść stron nieczytelna
      const blind = await FC.analyzeFile(bytes, f, { inflate: async () => null });
      out[f].reports.blind = FC.buildReport(blind, { format: { w: 210, h: 297 } });
      out[f].blindAnalysis = JSON.parse(JSON.stringify(blind, (k, v) => v instanceof Set ? [...v] : v));
    }
    for (const [k, o] of Object.entries(scenarios)) out[f].reports[k] = FC.buildReport(a, o);
  }
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
''' % (json.dumps(str(root / 'js/file-checker.js')), json.dumps(str(tmp))))
proc = subprocess.run(['node', str(runner)], capture_output=True, text=True)
if proc.returncode:
    print(proc.stderr[-1500:])
    sys.exit(1)
R = json.loads(proc.stdout)


def rep(name, scenario='auto'):
    return R[name]['reports'][scenario]


def item(name, ident, scenario='auto'):
    return next((i for i in rep(name, scenario)['items'] if i['id'] == ident), None)


def status(name, ident, scenario='auto'):
    it = item(name, ident, scenario)
    return it['status'] if it else None


# format i spady
check(status('a5_bleed3_cmyk.pdf', 'bleed') == 'ok', 'A5 ze spadem 3 mm z ramką TrimBox → spad ok')
check(status('a5_bleed3_cmyk.pdf', 'size', 'a5') == 'ok', 'format netto A5 zgadza się z wybranym A5')
check(status('a5_bleed3_cmyk.pdf', 'size', 'a4') == 'fail', 'format A5 vs wybrany A4 → fail')
check(status('a5_bleed15.pdf', 'bleed') == 'warn', 'spad 1,5 mm → warn')
check(status('a4_rgb_img.pdf', 'bleed') == 'warn', 'A4 bez spadu przy rozpoznanym formacie → warn „brak spadów”')
check(status('a4_rgb_img.pdf', 'size', 'a4') == 'ok', 'A4 bez spadu zgadza się z wybranym A4')
check(status('a4_plus3_nobox.pdf', 'bleed') == 'ok', 'A4 + 3 mm bez ramek → spad oszacowany na 3 mm')
check(status('a4_plus3_nobox.pdf', 'size', 'a4') == 'ok', 'A4 ze spadem bez ramek pasuje do wybranego A4')
check(status('a4_plus3_nobox.pdf', 'size', 'a5') == 'fail', 'A4 ze spadem vs wybrany A5 → fail')
check(status('mixed_sizes.pdf', 'sizes') == 'warn', 'strony o różnych rozmiarach → ostrzeżenie')
check(R['mixed_sizes.pdf']['analysis']['pageCount'] == 2, 'liczba stron 2')
check(R['a5_bleed3_cmyk.pdf']['analysis']['pageCount'] == 1, 'liczba stron 1')

# kolory
check(status('a4_rgb_img.pdf', 'color') == 'warn', 'RGB w PDF → warn')
check(status('a5_bleed3_cmyk.pdf', 'color') == 'ok', 'CMYK w PDF → ok')
check(status('a4_rgb_img.pdf', 'rgb-text') == 'warn', 'czarny tekst w RGB → warn')
check(status('richblack.pdf', 'rich-black-small') == 'warn', 'drobny tekst w czerni złożonej → warn')
check(status('a5_bleed3_cmyk.pdf', 'rich-black-small') is None, 'czysty 100% K nie daje ostrzeżenia o czerni złożonej')
fg = item('a5_fogra_pdfx.pdf', 'icc')
check(fg and fg['status'] == 'ok' and 'FOGRA' in fg['title']['pl'], f'OutputIntent FOGRA39 rozpoznany ({fg and fg["title"]["pl"]})')
check(R['a5_fogra_pdfx.pdf']['analysis'].get('pdfx'), 'PDF/X rozpoznany z informacji dokumentu')
check(status('a5_bleed3_cmyk.pdf', 'icc') == 'info', 'brak profilu → informacja, nie błąd')

# obrazy
check(status('a4_rgb_img.pdf', 'dpi') == 'warn', 'obraz 152 ppi w małym formacie → warn')
check(round(min(i['ppi'] for i in R['a4_rgb_img.pdf']['analysis']['images'])) in range(150, 155), 'ppi obrazu policzone z macierzy ≈152')
check(status('a4_rgb_img.pdf', 'dpi', 'a4large') == 'warn' or status('a4_rgb_img.pdf', 'dpi', 'a4large') == 'ok', 'duży format: 152 ppi akceptowalne')
check(status('a4_rgb_img.pdf', 'dpi', 'a4large') == 'ok', 'duży format: ≥150 ppi → ok')
check(status('highres.pdf', 'dpi') == 'ok', 'obraz 300 ppi → ok')
check(status('lowres_large.pdf', 'dpi', 'big') == 'fail', 'obraz ~15 ppi → fail')
check(status('a5_bleed3_cmyk.pdf', 'dpi') == 'ok', 'brak obrazów → ok')

# fonty i tekst
check(status('a4_rgb_img.pdf', 'fonts') == 'fail', 'Helvetica nieosadzona → fail')
check(status('a5_bleed3_cmyk.pdf', 'fonts') == ('ok' if ttf else 'fail'), 'font TTF osadzony → ok')
check(status('chromium_a4.pdf', 'fonts') == 'ok', 'PDF z Chromium: fonty osadzone')
mn = R['a4_rgb_img.pdf']['analysis']['text']['minSizePt']
check(mn is not None and 4.5 < mn < 5.5, f'najmniejszy tekst ≈5 pt ({mn})')
check(status('a4_rgb_img.pdf', 'min-size') == 'warn', 'tekst 5 pt → warn')
cm = R['chromium_a4.pdf']['analysis']['text']['minSizePt']
check(cm is not None and 6.5 < cm < 7.6, f'PDF z Chromium: tekst 7 pt wykryty ({cm})')
check(R['chromium_a4.pdf']['analysis']['colors']['vector'].get('RGB', 0) > 0, 'PDF z Chromium: elementy RGB wykryte')

# nadruk
check(status('overprint.pdf', 'overprint') == 'fail', 'biały obiekt z nadrukiem → fail')
check(status('a5_bleed3_cmyk.pdf', 'overprint') == 'ok', 'bez nadruku → ok')

# kontenery i pliki trudne
check(status('a5_objstm.pdf', 'bleed') == 'ok' and R['a5_objstm.pdf']['analysis']['pageCount'] == 1, 'PDF 1.5 ze strumieniami obiektów odczytany')
check(status('a5_objstm.pdf', 'color') == 'ok', 'strumienie obiektów: kolory odczytane')
check(item('enc.pdf', 'file') and item('enc.pdf', 'file')['status'] == 'fail', 'PDF zaszyfrowany → fail z komunikatem')
check(R['truncated.pdf']['analysis']['kind'] in ('pdf', 'error'), 'uszkodzony PDF nie wywala silnika')
check(rep('truncated.pdf')['items'], 'uszkodzony PDF daje jakiś raport')
check(R['fake.pdf']['analysis']['kind'] == 'unsupported' and rep('fake.pdf')['verdict'] == 'info', 'plik .pdf bez nagłówka PDF → nieobsługiwany (info)')

# przeglądarka bez dekompresji: nie udajemy, że treść jest w porządku
check(R['a4_rgb_img.pdf']['blindAnalysis']['contentUnreadable'] is True, 'bez dekompresji strumieni: contentUnreadable')
blind = R['a4_rgb_img.pdf']['reports']['blind']
ids = [i['id'] for i in blind['items']]
check('content' in ids and 'color' not in ids and 'fonts' not in ids and 'dpi' not in ids, f'bez dekompresji: raport nie twierdzi nic o kolorach, fontach i obrazach ({ids})')
check(any(i['id'] == 'size' and i['status'] == 'ok' for i in blind['items']), 'bez dekompresji: format nadal sprawdzony')
check('content' not in [i['id'] for i in rep('a4_rgb_img.pdf')['items']], 'z dekompresją: brak ostrzeżenia o nieczytelnej treści')
check(R['a5_objstm.pdf']['blindAnalysis']['pageCount'] in (0, 1), 'PDF ze strumieniami obiektów bez dekompresji nie wywala silnika')

# JPG / PNG
check(R['photo_600x400.jpg']['analysis']['family'] == 'RGB', 'JPG RGB rozpoznany')
check(R['cmyk.jpg']['analysis']['family'] == 'CMYK', 'JPG CMYK rozpoznany')
check(R['gray.jpg']['analysis']['family'] == 'Gray', 'JPG w skali szarości rozpoznany')
check(round(R['photo_600x400.jpg']['analysis']['dpi']['x']) == 72, 'DPI z JFIF')
check(R['big_a4_300.png']['analysis']['w'] == 2480 and round(R['big_a4_300.png']['analysis']['dpi']['x']) == 300, 'PNG: rozmiar i pHYs')
check(status('big_a4_300.png', 'dpi', 'a4') == 'ok', 'PNG 2480×3508 na A4 ze spadem ≈ 290+ ppi → ok')
check(status('photo_600x400.jpg', 'dpi', 'a5') == 'fail', 'JPG 600×400 na A5 → fail')
check(status('photo_600x400.jpg', 'color') == 'warn', 'JPG/PNG w RGB → warn')
check(status('cmyk.jpg', 'color') == 'ok', 'JPG CMYK → ok')
check(item('photo_600x400.jpg', 'bleed')['status'] == 'manual', 'spady w obrazie → ręcznie')

# nazwa pliku
check(status('Ulotka_FirmaXYZ_A5_CMYK.pdf', 'name') == 'ok', 'nazwa wzorcowa → ok')
nm = item('Ulotka Firmy Żółć 100%.pdf', 'name')
check(nm and nm['status'] == 'warn', 'nazwa z polskimi znakami, spacjami i % → warn')
check(nm and 'Ulotka_Firmy_Zolc_100.pdf' in nm['text']['pl'], f'propozycja nazwy bez polskich znaków ({nm and nm["text"]["pl"]})')

# raport: struktura i dwujęzyczność
for name in ('a4_rgb_img.pdf', 'photo_600x400.jpg', 'enc.pdf'):
    items = rep(name)['items']
    check(all(i['title']['pl'] and i['title']['en'] and i['text']['pl'] and i['text']['en'] for i in items), f'{name}: każdy wpis ma PL i EN')
    check(all(1 <= i['group'] <= 6 for i in items), f'{name}: grupy 1–6')
    check([i['group'] for i in items] == sorted(i['group'] for i in items), f'{name}: wpisy posortowane wg grup')
check(rep('a5_bleed3_cmyk.pdf', 'a5')['verdict'] in ('ok', 'warn'), 'dobry plik nie ma statusu fail')
check(rep('a4_rgb_img.pdf')['verdict'] == 'fail', 'zły plik ma status fail')
check(all(i['status'] != 'ok' or i['id'] for i in rep('a5_bleed3_cmyk.pdf')['items']), 'identyfikatory pozycji')
check(any(i['status'] == 'manual' for i in rep('a5_bleed3_cmyk.pdf')['items']), 'pozycje „sprawdź ręcznie” obecne')

shutil.rmtree(tmp, ignore_errors=True)
print(f'{checks} sprawdzeń, {len(fails)} błędów')
sys.exit(1 if fails else 0)
