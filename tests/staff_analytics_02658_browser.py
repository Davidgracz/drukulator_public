"""0.26.58: panel pracowniczy — zakładka „Telefon i komputer”: ścieżka klienta wg urządzenia, kontakt (telefon / e-mail), godziny, kategorie, sesje dzień po dniu,
wnioski i eksport CSV. Panel uruchamiany z atrapą API (bez WordPressa); układ sprawdzany na szerokościach 1300 i 390 px."""
import json,re,copy
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
src=(root/'staff-panel.php').read_text()
html=src[src.index('?><!doctype html>')+2:]
def _php(m):
    code=m.group(0)
    if 'wp_json_encode' in code: return '{"display_name":"Test","is_admin":true}'
    if 'esc_html' in code: return 'Test'
    if 'Administrator' in code: return 'Administrator'
    return ''
html=re.sub(r"<\?php.*?\?>",_php,html,flags=re.S)
assert '<?php' not in html
def day(i): return f'2026-11-{i:02d}'
def series(first,vals):
    out=[]
    for k,(s,pr,q,c,ch,o,v) in enumerate(vals):
        out.append({"day":day(first+k),"sessions":s,"prices":pr,"quotes":q,"carts":c,"checkouts":ch,"orders":o,"value_cents":v,"cart_items":c,"cart_value_cents":c*10000,"order_errors":1 if k==1 else 0})
    return out
cur=series(12,[(10,5,3,3,1,1,7500),(32,20,8,8,5,0,0),(1,0,0,0,0,0,0),(8,4,3,2,1,1,30000),(5,3,2,2,1,1,40000),(3,1,1,1,0,0,0),(1,0,0,0,0,2,45950)])
# razem: sesje 60, zapytania 5, wartość 123450 gr
prev=series(5,[(6,3,2,2,1,1,5000),(8,4,3,2,1,1,10000),(5,2,1,1,0,0,0),(7,3,2,2,1,1,20000),(6,3,2,2,1,1,15000),(4,2,1,1,0,0,0),(4,1,1,1,0,0,0)])
hours=[0]*24; hours[9]=4; hours[10]=12; hours[14]=20; hours[20]=14; hours[22]=10          # 60 sesji
wh=[[0]*24 for _ in range(7)]
wh[1][14]=15; wh[1][10]=8; wh[3][20]=14; wh[4][9]=4; wh[5][22]=10; wh[0][10]=4; wh[2][14]=5     # 60
base={"ready":True,"period_days":7,"data_start":day(12),"data_end":day(18),"abandoned":4,"abandoned_definition":"Sesje z koszykiem, bez potwierdzonego zapytania, nieaktywne przez minimum 24 godziny.",
 "generated_at":"2026-11-18T15:02:00+01:00",
 "totals":{"sessions":60,"stage_price":30,"stage_quote":20,"stage_cart":18,"stage_checkout":9,"orders_verified":5,"orders_value_cents":123450,"search":10,"search_miss":4,"cart_items":20,"cart_value_cents":300000,"order_error":3},
 "series":cur,
 "previous":{"start":day(5),"end":day(11),"series":prev,"hours":[0]*24,"totals":{"sessions":40,"stage_price":20,"stage_quote":15,"stage_cart":12,"stage_checkout":6,"orders_verified":4,"orders_value_cents":100000,"search":8,"search_miss":1,"cart_items":12,"cart_value_cents":100000,"order_error":1}},
 "sources":{"direct":35,"search":15,"social":10},"pages":{"Plakaty":30,"Płyty PCV":12,"Strona główna":25,"Wizytówki":9},
 "price_products":{"Plakaty":20,"Płyty PCV":5,"Wizytówki":5},"cart_products":{"Plakaty":9,"Pianki":4,"Wizytówki":7},"ordered_products":{"Plakaty":3,"Wizytówki":2},
 "ordered_value_cents":{"Plakaty":90000,"Wizytówki":33450},
 "order_errors":{"stale_item":2,"network":1},"devices":{"mobile":30,"desktop":20,"tablet":5},"langs":{"pl":50,"en":8},
 "hours":hours,"weekday_hours":wh,"segment_window_days":7,
 "segments":{"source":{"direct":{"sessions":35,"price":15,"quote":10,"cart":9,"checkout":4,"orders":2},"search":{"sessions":15,"price":10,"quote":6,"cart":6,"checkout":3,"orders":3}},
             "device":{"mobile":{"sessions":30,"price":12,"quote":8,"cart":7,"checkout":2,"orders":1},"desktop":{"sessions":20,"price":15,"quote":10,"cart":9,"checkout":6,"orders":4},"unknown":{"sessions":5,"price":3,"quote":2,"cart":2,"checkout":1,"orders":0}},
             "lang":{"pl":{"sessions":50,"price":28,"quote":19,"cart":17,"checkout":9,"orders":5},"en":{"sessions":8,"price":2,"quote":1,"cart":1,"checkout":0,"orders":0}}},
 "search":{"since":"2026-01-02","terms":{"wizytówki":12,"ulotki a5":7},"misses":{"kubki":6,"pocztówki":4}}}
today=copy.deepcopy(base); today.update({"period_days":1,"data_start":day(18),"data_end":day(18),"series":[cur[-1]],"previous":{"start":day(17),"end":day(17),"series":[prev[-1]],"hours":[0,0,0,0,0,0,0,0,0,2,3,0,0,0,5]+[0]*9,"totals":{"sessions":10,"orders_verified":0,"orders_value_cents":0}}})
empty=copy.deepcopy(base); empty.update({"totals":{k:0 for k in base['totals']},"series":[{**x,"sessions":0,"prices":0,"quotes":0,"carts":0,"checkouts":0,"orders":0,"value_cents":0,"cart_items":0,"cart_value_cents":0,"order_errors":0} for x in cur],"abandoned":0,"hours":[0]*24,"weekday_hours":[[0]*24 for _ in range(7)],"price_products":{},"cart_products":{},"ordered_products":{},"ordered_value_cents":{},"pages":{},"sources":{},"devices":{},"langs":{},"order_errors":{},"segments":{"source":{},"device":{},"lang":{}},"previous":{**base["previous"],"totals":{}}})
boot={"success":True,"csrf":"t","user":{"is_admin":True,"permissions":[]},"orders":[],"staff":[],"statuses":{},"production_summary":{},"production_priorities":{}}
def clean(v): return v.replace(' ',' ').replace(' ',' ')
def boot_page(browser,width,datasets=None):
    page=browser.new_page(viewport={'width':width,'height':900},locale='pl-PL')
    errors=[]; page.on('pageerror',lambda e: errors.append(str(e)))
    page.set_content('<!doctype html><html><head></head><body></body></html>')
    init='''([bootPayload,ds])=>{window.__urls=[];if(!window.__ls){const m=new Map();window.__ls=true;const st={getItem:k=>m.has(k)?m.get(k):null,setItem:(k,v)=>m.set(k,String(v)),removeItem:k=>m.delete(k),clear:()=>m.clear()};Object.defineProperty(window,'localStorage',{value:st,configurable:true});Object.defineProperty(window,'sessionStorage',{value:{...st},configurable:true});}window.fetch=async(u)=>{u=String(u);window.__urls.push(u);if(u.includes('action=analytics')){const d=(u.match(/days=(\\d+)/)||[])[1];const key=ds[d]?d:'7';if(ds.fail)return {ok:false,status:500,json:async()=>({success:false,message:'Błąd testowy'})};return {ok:true,status:200,json:async()=>({success:true,analytics_v2:ds[key]})};}return {ok:true,status:200,json:async()=>bootPayload};};
      const orig=URL.createObjectURL;URL.createObjectURL=blob=>{window.__lastBlob=blob;return orig.call(URL,blob);};
      HTMLAnchorElement.prototype.click=function(){window.__lastDownload=this.download;};}'''
    ds=datasets or {'7':base,'1':today,'14':base,'30':base,'90':base}
    page.evaluate(init,[boot,ds])
    page.set_content(html)
    page.evaluate(init,[boot,ds])
    page.wait_for_timeout(500)
    page.locator('button[data-tab="analytics"]').first.click(); page.wait_for_selector('#a28Export:not([disabled])',timeout=8000)
    return page,errors
def view(page,name): page.locator(f'[data-an-view="{name}"]').click(); page.wait_for_timeout(150)
def panel(page): return clean(page.locator('#analyticsPanel').inner_text())
def blob(page): return page.evaluate('async()=>await window.__lastBlob.text()').lstrip('﻿').split('\r\n')
def no_overflow(page,width):
    d=page.evaluate('({scroll:document.documentElement.scrollWidth,inner:innerWidth})'); assert d['scroll']<=d['inner']+1,(width,d)
def hours_of(mapping):
    h=[0]*24
    for k,v in mapping.items(): h[k]=v
    return h
DV={"devices":["mobile","tablet","desktop"],
 "series":[{"day":day(12+k),"mobile":m,"tablet":t,"desktop":d} for k,(m,t,d) in enumerate([(5,1,4),(14,1,8),(0,0,1),(4,1,3),(3,1,2),(2,1,1),(2,0,1)])],
 "previous_sessions":{"mobile":12,"tablet":2,"desktop":14},
 "hours":{"mobile":hours_of({9:2,10:6,14:6,20:9,22:7}),"tablet":hours_of({14:3,20:2}),"desktop":hours_of({9:2,10:6,14:14,20:5,22:3})},
 "pages":{"mobile":{"Strona główna":18,"Wizytówki":6,"Plakaty":5},"tablet":{"Plakaty":2},"desktop":{"Plakaty":25,"Płyty PCV":12,"Wizytówki":3}},
 "price_products":{"mobile":{"Wizytówki":4},"tablet":{},"desktop":{"Plakaty":16}},
 "cart_products":{"mobile":{"Wizytówki":4,"Pianki":1},"tablet":{},"desktop":{"Plakaty":9,"Pianki":3}},
 "search":{"mobile":{"total":3,"miss":2},"tablet":{"total":0,"miss":0},"desktop":{"total":7,"miss":2}},
 "contact_clicks":{"phone":{"mobile":9,"tablet":0,"desktop":1,"unknown":0},"email":{"mobile":3,"tablet":0,"desktop":4,"unknown":1}},
 "since":day(16)}
contact={"mobile":6,"desktop":2,"tablet":0,"unknown":1}
for ds in (base,today):
    ds['device_view']=copy.deepcopy(DV)
    ds['segments']['device']['tablet']={"sessions":5,"price":2,"quote":1,"cart":1,"checkout":0,"orders":0}
    for k,sg in ds['segments']['device'].items(): sg['contact']=contact.get(k,0)
EMPTY_DV={"devices":["mobile","tablet","desktop"],"series":[],"previous_sessions":{"mobile":0,"tablet":0,"desktop":0},
 "hours":{k:[0]*24 for k in ("mobile","tablet","desktop")},"pages":{k:{} for k in ("mobile","tablet","desktop")},"price_products":{k:{} for k in ("mobile","tablet","desktop")},
 "cart_products":{k:{} for k in ("mobile","tablet","desktop")},"search":{k:{"total":0,"miss":0} for k in ("mobile","tablet","desktop")},
 "contact_clicks":{"phone":{"mobile":0,"tablet":0,"desktop":0,"unknown":0},"email":{"mobile":0,"tablet":0,"desktop":0,"unknown":0}},"since":""}
empty['device_view']=EMPTY_DV
for sg in empty['segments']['device'].values(): sg['sessions']=0
old_server=copy.deepcopy(base); del old_server['device_view']      # starszy serwer bez device_view: zakładka nie może się wysypać

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
    for width in (1300,390):
        page,errors=boot_page(browser,width)
        tabs=page.locator('[data-an-view]').all_inner_texts()
        assert tabs==['Przegląd','Lejek','Produkty','Ruch','Telefon i komputer','Dni'],tabs
        view(page,'devices')
        assert page.locator('[data-an-view][aria-selected="true"]').inner_text()=='Telefon i komputer'
        txt=panel(page)
        assert 'Telefon, komputer i tablet: ścieżka klienta' in txt,txt[:300]
        # --- tabela ścieżki: kolumny i liczby
        t=page.locator('.an9-card:has(h3:has-text("ścieżka klienta")) table')
        assert t.locator('thead th').all_inner_texts()==['Etap','Telefon','Komputer','Tablet'],t.locator('thead th').all_inner_texts()
        rows={clean(r.locator('th').inner_text()).strip():[clean(c.inner_text()).strip() for c in r.locator('td').all()] for r in t.locator('tbody tr').all()}
        assert rows['Sesje']==['30','20','5'],rows['Sesje']
        assert rows['Kliknięcie w telefon lub e-mail'][0].startswith('6') and '20%' in rows['Kliknięcie w telefon lub e-mail'][0],rows['Kliknięcie w telefon lub e-mail']
        assert rows['Kliknięcie w telefon lub e-mail'][1].startswith('2') and '10%' in rows['Kliknięcie w telefon lub e-mail'][1]
        assert rows['Przyjęte zapytania'][0].startswith('1') and rows['Przyjęte zapytania'][1].startswith('4') and '20%' in rows['Przyjęte zapytania'][1],rows['Przyjęte zapytania']
        assert rows['Zapytania na 100 sesji'][:2]==['3,3','20'],rows['Zapytania na 100 sesji']
        assert rows['Kontakt na 100 sesji'][:2]==['20','10'],rows['Kontakt na 100 sesji']
        delta=[k for k in rows if k.startswith('Zmiana sesji')]; assert len(delta)==1 and '▲ 150%' in rows[delta[0]][0],rows.get(delta[0] if delta else '')
        # --- wnioski
        ins=clean(page.locator('.an9-card:has(h3:has-text("Najważniejsze różnice"))').inner_text())
        assert 'Telefony to 55% sesji' in ins and 'komputery 36%' in ins and 'tablety 9%' in ins,ins
        assert 'Kontakt (telefon lub e-mail) klika 20% sesji z telefonów i 10% z komputerów' in ins,ins
        assert 'Zapytanie z formularza wysyła 3,3% sesji z telefonów i 20% z komputerów' in ins,ins
        assert 'mało sesji' not in ins          # 55 sesji ≥ 50
        # --- kontakt
        ct=page.locator('.an9-card:has(h3:has-text("Kontakt: telefon i e-mail"))')
        crow={clean(r.locator('th').inner_text()).strip():[clean(c.inner_text()).strip() for c in r.locator('td').all()] for r in ct.locator('tbody tr').all()}
        assert crow['Kliknięcia w numer telefonu']==['9','1','0'] and crow['Kliknięcia w adres e-mail']==['3','4','0'],crow
        assert 'Dodatkowo kliknięcia z nieznanego urządzenia: 1' in clean(ct.inner_text())
        # --- godziny: dwa wykresy
        assert page.locator('#an9HourMobile svg').count()==1 and page.locator('#an9HourDesktop svg').count()==1
        assert page.locator('#an9HourMobile svg .an9-bar').count()==24
        # --- kategorie
        cm=clean(page.locator('.an9-card:has(h3:has-text("Kategorie: telefon"))').inner_text()); cd=clean(page.locator('.an9-card:has(h3:has-text("Kategorie: komputer"))').inner_text())
        assert 'Strona główna' in cm and 'Wizytówki' in cm and 'Pianki' in cm and 'Płyty PCV' not in cm,cm
        assert 'Płyty PCV' in cd and 'Plakaty' in cd,cd
        sc=clean(page.locator('.an9-card:has(h3:has-text("Wyszukiwanie w sklepie"))').inner_text())
        assert 'Telefon: 3 (bez wyników 2, 67%)' in sc and 'Komputer: 7 (bez wyników 2, 29%)' in sc,sc
        # --- dzień po dniu
        dd=page.locator('.an9-card:has(h3:has-text("Sesje dzień po dniu"))')
        assert dd.locator('tbody tr').count()==7 and dd.locator('thead th').all_inner_texts()[:5]==['Dzień','Telefon','Komputer','Tablet','Udział telefonów'],dd.locator('thead th').all_inner_texts()
        first=[clean(c.inner_text()).strip() for c in dd.locator('tbody tr').first.locator('th,td').all()]
        assert first[0].endswith('18.11') and first[1:4]==['2','1','0'] or first[1]=='2',first      # najnowszy dzień na górze
        assert dd.locator('.an9-split__bar').count()==7
        # --- wersja zbierania danych
        assert 'od wersji 0.26.58v (pierwsze dane: 16.11.2026)' in txt,txt[:600]
        # --- eksport CSV (szczegóły) zawiera urządzenia
        page.locator('#a28ExportDetails').click(); page.wait_for_timeout(200)
        csv=blob(page)
        assert any(l.startswith('"Kliknięcia — telefon";"Telefon";"9"') for l in csv),[l for l in csv if 'Kliknięcia' in l]
        assert any(l.startswith('"Urządzenie — sesje z kontaktem (telefon lub e-mail)";"Telefon";"6"') for l in csv)
        assert any(l.startswith('"Godzina wejścia — Komputer";"14:00";"14"') for l in csv)
        assert any(l.startswith('"Kategoria oglądana — Telefon";"Wizytówki";"6"') for l in csv)
        no_overflow(page,width)
        assert not errors,errors
        # --- lejek główny zostaje jak był: ta sama tabelka „Lejek wg urządzenia” w zakładce Lejek
        view(page,'funnel'); assert 'Lejek wg urządzenia' in panel(page)
        # --- strzałka w prawo po zakładce Ruch trafia na „Telefon i komputer”
        view(page,'traffic'); page.locator('[data-an-view="traffic"]').focus(); page.keyboard.press('ArrowRight'); page.wait_for_timeout(150)
        assert page.locator('[data-an-view][aria-selected="true"]').inner_text()=='Telefon i komputer'
        page.close()
    # --- pusty okres i starszy serwer (bez device_view)
    for name,ds,needle in (('pusty',empty,'Brak sesji ze znanym urządzeniem'),('starszy serwer',old_server,'Telefon, komputer i tablet')):
        page,errors=boot_page(browser,1300,{'7':ds,'1':ds,'14':ds,'30':ds,'90':ds})
        view(page,'devices'); txt=panel(page)
        assert needle in txt,(name,txt[:300]); assert not errors,(name,errors)
        page.close()
    # --- krótki zrzut do podglądu
    page,errors=boot_page(browser,1300); view(page,'devices'); page.wait_for_timeout(300)
    import os; shots=os.environ.get('AN_SHOTS')
    if shots: page.screenshot(path=shots+'/panel-telefon-komputer.png',full_page=True)
    page.close(); browser.close()
print('PASS staff_analytics_02658_browser')
