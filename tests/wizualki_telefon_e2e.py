"""Wizualki na telefonie (390 px, dotyk): czytelność i obsługa edytora.

Sprawdza: brak przewijania w bok, pola 16 px (iPhone nie przybliża strony), zakładki i przyciski stron w jednym rzędzie, powiększony
podgląd jednej strony koszulki z przełącznikiem Przód/Tył, podgląd i zakładki przyklejone u góry podczas przewijania ustawień,
zmniejszanie podglądu przy pisaniu, uchwyty warstwy łapane palcem (zmiana rozmiaru i obrotu dotykiem), przewijanie zakładek
przy wielu stronach, komunikat o limicie oraz układ listy obrazów zestawu w szczegółach.
Użycie: python3 tests/wizualki_telefon_e2e.py (D24_OUT=/katalog zapisuje zrzuty ekranu)"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wizualki_e2e as w  # noqa: E402
from wizualki_zestaw_e2e import jpeg, part  # noqa: E402

check = w.check
BOX_FRONT = (22, 101, 1203, 1212)
BOX_BACK = (1357, 108, 1203, 1212)


def run(base):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.set_default_timeout(25000)
        page.on('dialog', lambda d: d.accept())
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        cdp = ctx.new_cdp_session(page)

        def touch(kind, x=0, y=0):
            cdp.send('Input.dispatchTouchEvent', {'type': kind, 'touchPoints': [{'x': x, 'y': y}] if kind != 'touchEnd' else []})

        def drag(x0, y0, x1, y1, steps=10):
            touch('touchStart', x0, y0)
            for i in range(1, steps + 1):
                touch('touchMove', x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps)
            touch('touchEnd')
            page.wait_for_timeout(150)

        def rect(sel):
            return page.eval_on_selector(sel, 'e => { const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height, r: r.right, b: r.bottom}; }')

        page.goto(base + '/drukulator/wizualki/')
        page.wait_for_selector('#newTshirt')
        page.tap('#newTshirt')
        page.wait_for_selector('.ed-canvas')
        page.wait_for_function('document.querySelectorAll(".ed-swatch").length === 46')

        check(page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'brak przewijania w poziomie w edytorze')
        small = page.evaluate('''() => [...document.querySelectorAll('.viewcol input:not([type=range]):not([type=checkbox]):not([type=color]):not([type=file]), .viewcol select, .viewcol textarea')]
          .filter(e => e.getBoundingClientRect().width).map(e => [e.id || e.className, parseFloat(getComputedStyle(e).fontSize)]).filter(x => x[1] < 16)''')
        check(not small, 'wszystkie pola formularza mają 16 px: ' + json.dumps(small))

        # --- pasek stron: jeden rząd zakładek i jeden rząd przycisków ---
        for _ in range(2):
            page.tap('[data-pact=add]')
        tops = page.eval_on_selector_all('.ed-ptab', 'els => els.map(e => Math.round(e.getBoundingClientRect().top))')
        check(len(tops) == 3 and max(tops) - min(tops) <= 2, 'zakładki stron w jednym rzędzie: ' + str(tops))
        btn = page.eval_on_selector_all('[data-pact]', 'els => els.map(e => [Math.round(e.getBoundingClientRect().top), Math.round(e.getBoundingClientRect().height), Math.round(e.getBoundingClientRect().right)])')
        check(len(btn) == 5 and max(b[0] for b in btn) - min(b[0] for b in btn) <= 2 and min(b[1] for b in btn) >= 40 and max(b[2] for b in btn) <= 390, 'przyciski stron w jednym rzędzie, min. 40 px wysokości: ' + str(btn))
        check(page.is_visible('[data-pact=add] .sm') and not page.is_visible('[data-pact=add] .lg'), 'na telefonie krótkie nazwy przycisków')
        check(not page.is_visible('.ed-pinfo'), 'długa podpowiedź o stronach ukryta na telefonie')

        # --- powiększony podgląd jednej strony ---
        page.tap('.ed-ptab[data-page="0"]')
        page.tap('[data-add=txt]')
        page.fill('.ed-props textarea[data-prop=text]', 'TATA')
        page.evaluate('document.activeElement.blur()')
        page.wait_for_timeout(150)
        view = rect('.ed-view')
        canvas = rect('.ed-canvas')

        def centers():
            c = rect('.ed-canvas')
            fx = c['x'] + (BOX_FRONT[0] + BOX_FRONT[2] / 2) * c['w'] / 2576
            bx = c['x'] + (BOX_BACK[0] + BOX_BACK[2] / 2) * c['w'] / 2576
            return fx, bx

        fx, bx = centers()
        check(view['h'] >= 150 and canvas['w'] > view['w'] * 1.2, f"podgląd powiększony: okno {view['w']:.0f}×{view['h']:.0f}, rysunek {canvas['w']:.0f} px szerokości")
        check(view['x'] < fx < view['r'] and not (view['x'] < bx < view['r']), 'widać tylko przód koszulki, tył poza oknem')
        shirt_w = BOX_FRONT[2] * canvas['w'] / 2576
        check(shirt_w >= 190, f'koszulka ma {shirt_w:.0f} px szerokości (wcześniej ok. 150)')
        page.tap('.ed-vseg [data-side=back]')
        fx, bx = centers()
        check(view['x'] < bx < view['r'] and not (view['x'] < fx < view['r']), 'po „Tył” widać tył koszulki')
        check(page.get_attribute('.ed-seg [data-side=back]', 'aria-pressed') == 'true', 'przełącznik w panelu też pokazuje tył')
        page.tap('.ed-vseg [data-side=front]')
        page.screenshot(path=str(w.tmp / 'telefon-podglad.png'))

        # --- przyklejony podgląd i zakładki ---
        page.evaluate("document.querySelector('.ed-props').scrollIntoView({block: 'center'})")
        page.wait_for_timeout(200)
        tab = rect('.ed-ptabbar')
        view = rect('.ed-view')
        props = rect('.ed-props')
        check(abs(tab['y']) <= 1.5 and 50 <= view['y'] <= 62, f"zakładki i podgląd przyklejone u góry (zakładki y={tab['y']:.0f}, podgląd y={view['y']:.0f})")
        check(props['y'] > view['b'] and props['y'] < 844, 'ustawienia nadruku widać pod podglądem')
        page.screenshot(path=str(w.tmp / 'telefon-przyklejony.png'))

        # --- pisanie: podgląd się zmniejsza ---
        before = rect('.ed-view')['h']
        page.tap('.ed-layers li:first-child .ed-pick')
        page.tap('.ed-props textarea[data-prop=text]')
        page.wait_for_timeout(150)
        typing = rect('.ed-view')['h']
        check(page.evaluate('document.querySelector(".ed").classList.contains("ed-typing")') and typing < before * 0.6, f'przy pisaniu podgląd mniejszy ({before:.0f} → {typing:.0f} px)')
        page.evaluate('document.activeElement.blur()')
        page.wait_for_timeout(150)
        check(abs(rect('.ed-view')['h'] - before) < 1, 'po zakończeniu pisania podgląd wraca do pełnej wysokości')

        # --- zakładki przewijają się w bok, wybrana jest widoczna; limit stron ---
        for _ in range(5):
            page.tap('[data-pact=add]')
        check(page.locator('.ed-ptab').count() == 8 and page.is_disabled('[data-pact=add]'), 'osiem stron, limit osiągnięty')
        bar = rect('.ed-ptabs')
        sel = rect('.ed-ptab[aria-selected=true]')
        scrolls = page.evaluate('(() => { const t = document.querySelector(".ed-ptabs"); return t.scrollWidth > t.clientWidth; })()')
        check(scrolls and sel['x'] >= bar['x'] - 1 and sel['r'] <= bar['r'] + 1, 'zakładki przewijane w bok, wybrana (ostatnia) widoczna')
        page.tap('.ed-ptab[data-page="0"]')
        sel = rect('.ed-ptab[aria-selected=true]')
        check(sel['x'] >= bar['x'] - 1 and sel['r'] <= bar['r'] + 1, 'po wyborze pierwszej strony zakładka też widoczna')
        check(page.is_visible('.ed-pinfo.warn') and 'limit 8 stron' in page.inner_text('.ed-pinfo'), 'komunikat o limicie widoczny na telefonie')
        for _ in range(7):
            page.evaluate("[...document.querySelectorAll('.ed-ptab')].pop().click()")
            page.tap('[data-pact=del]')
        check(page.locator('.ed-ptab').count() == 1, 'puste strony usunięte')
        page.screenshot(path=str(w.tmp / 'telefon-zakladki.png'))

        # --- uchwyty łapane palcem (osobny edytor w oknie telefonu) ---
        page.evaluate('''async () => {
          const host = document.createElement('div');
          host.id = 'touchHost'; host.style.cssText = 'width:354px;margin:0 auto;padding:12px 0';
          document.body.appendChild(host);
          const ed = D24Editor.create({root: host, assetBase: 'assets/', swatches: []});
          await ed.ready;
          ed.load({v: 1, kind: 'tshirt', color: {name: '', hex: '#4979b7'}, front: [{t: 'txt', text: 'TATA', font: 'Arial', bold: true, color: '#ffffff', cx: 0.5, cy: 0.4, size: 0.07, rot: 0}], back: []});
          window.__ed = ed;
        }''')
        page.evaluate("document.querySelector('#touchHost').scrollIntoView()")
        page.wait_for_timeout(300)
        c = rect('#touchHost .ed-canvas')
        cx = c['x'] + (BOX_FRONT[0] + 0.5 * BOX_FRONT[2]) * c['w'] / 2576
        cy = c['y'] + (BOX_FRONT[1] + 0.4 * BOX_FRONT[3]) * c['h'] / 1449
        touch('touchStart', cx, cy)
        touch('touchEnd')
        page.wait_for_timeout(200)
        hp = page.evaluate('window.__ed.handlePoints()')
        check(hp is not None, 'dotknięcie napisu zaznacza warstwę')
        out_size = lambda: page.inner_text('#touchHost .ed-row:has([data-prop=size]) output')
        out_rot = lambda: page.inner_text('#touchHost .ed-row:has([data-prop=rot]) output')
        s0, r0 = out_size(), out_rot()
        # palec trafia obok środka uchwytu (do 18 px od niego): wcześniej obszar miał ok. 6 px
        drag(hp['scale']['x'] + 12, hp['scale']['y'] + 10, hp['scale']['x'] + 70, hp['scale']['y'] + 50)
        s1 = out_size()
        check(int(s1.rstrip('%')) > int(s0.rstrip('%')), f'uchwyt rozmiaru złapany palcem 16 px od środka: {s0} → {s1}')
        hp = page.evaluate('window.__ed.handlePoints()')
        drag(hp['rotate']['x'] - 12, hp['rotate']['y'] - 10, hp['rotate']['x'] + 60, hp['rotate']['y'] + 10)
        r1 = out_rot()
        check(r1 != r0 and r0 == '0°', f'uchwyt obrotu złapany palcem: {r0} → {r1}')
        page.screenshot(path=str(w.tmp / 'telefon-uchwyty.png'))
        page.evaluate("window.__ed.destroy(); document.querySelector('#touchHost').remove()")

        # --- szczegóły: lista obrazów zestawu bez nakładania miniatur na podpisy ---
        st = ctx.request
        r = st.post(base + '/drukulator/wizualki/api.php', multipart={'action': 'save', 'csrf': 'tok-test', 'id': '0', 'title': 'Zestaw telefon', 'customer_name': 'Anna', 'customer_email': 'a@example.com', 'kind': 'image', 'image': part(jpeg((90, 90, 90)))})
        pid = r.json()['id']
        for page_no, label in ((2, 'Granatowe dla dzieci i dorosłych'), (3, 'Strona 3')):
            st.post(base + '/drukulator/wizualki/api.php', multipart={'action': 'extra_add', 'csrf': 'tok-test', 'id': str(pid), 'label': label, 'page': str(page_no), 'image': part(jpeg((20 * page_no, 60, 120)))})
        page.goto(base + f'/drukulator/wizualki/?id={pid}')
        page.wait_for_selector('#setBox .setlist li')
        overlap = page.evaluate('''() => [...document.querySelectorAll('#setBox .setlist li')].map(li => {
          const img = li.querySelector('img').getBoundingClientRect(), text = li.children[1].getBoundingClientRect();
          return Math.round(img.right - text.left);
        })''')
        check(all(o <= 0 for o in overlap), 'miniatury nie zachodzą na podpisy w zestawie (zakładka nakładania ≤ 0): ' + str(overlap))
        check(page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'brak przewijania w poziomie w szczegółach')
        page.screenshot(path=str(w.tmp / 'telefon-zestaw.png'), full_page=True)
        check(not errors, 'bez błędów JS: ' + '; '.join(errors[:3]))
        browser.close()


if __name__ == '__main__':
    w.main(run)
