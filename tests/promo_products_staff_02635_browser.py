"""0.26.35: panel pracowniczy — wybór produktów objętych kodem rabatowym: domyślnie „Wszystkie produkty”, lista kategorii (grupy jak w menu
kalkulatora) po wyborze „Tylko wybrane produkty”, zaznacz wszystkie / wyczyść, podgląd, zapis (products_mode + products), błąd serwera przy pustym
wyborze, karta kodu („Dotyczy: …”), edycja kodu z zakresem, powrót do „wszystkie” i reset formularza. Panel działa na atrapie API w przeglądarce
(walidację zakresu po stronie serwera sprawdza promo_0260_harness.php)."""
import json,re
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
# lista kategorii taka jak na serwerze (promo-lib.php → d24_promo_product_groups), czytana z pliku, żeby test nie rozjechał się z kodem
GROUPS=[{"label":g[0],"pages":re.findall(r"'([^']+)'",g[1])} for g in re.findall(r"array\('label' => '([^']+)', 'pages' => array\(([^)]*)\)\)",(root/'promo-lib.php').read_text())]
assert len(GROUPS)==5 and sum(len(g['pages']) for g in GROUPS)==18,GROUPS
def promo(i,code,typ,val,**kw):
    d={"id":i,"code":code,"label":"","discount_type":typ,"discount_value":val,"min_total":0,"valid_from":"","valid_to":"","max_uses":None,"used_count":0,"discount_sum":0,
       "active":True,"status":"active","restricted":False,"products":[],"created_by":"Anna","created_at":"2026-11-01 10:00:00","updated_at":"2026-11-01 10:00:00"}
    d.update(kw); return d
codes=[promo(2,'ULOTKI15','percent',15,restricted=True,products=['Wizytówki 24h','Ulotki 24h']),promo(1,'WSZYSTKO10','percent',10)]
boot={"success":True,"csrf":"tok","user":{"id":1,"is_admin":True,"permissions":[],"display_name":"Test"},"orders":[],"staff":[],"statuses":{"received":"Zapytanie otrzymane"},"production_summary":{},"production_priorities":{},
      "permissions_catalog":{"promo_manage":"Kody rabatowe (tworzenie i edycja)"},"promo_codes":codes,"promo_groups":GROUPS}
SERVER='''([bootPayload])=>{
  window.__calls=[]; let list=JSON.parse(JSON.stringify(bootPayload.promo_codes)); let nextId=10;
  const reply=(status,obj)=>({ok:status<400,status,json:async()=>obj});
  window.fetch=async (u,opt)=>{
    u=String(u);
    if(opt&&opt.method==='POST'){
      const d=JSON.parse(opt.body); window.__calls.push(d);
      if(d.action==='promo_save'){
        if(d.products_mode==='selected'&&!(d.products||[]).length) return reply(400,{success:false,message:'Zaznacz co najmniej jedną kategorię produktów albo wybierz „Wszystkie produkty”.',promo_codes:list});
        const restricted=d.products_mode==='selected'; const products=restricted?d.products:[];
        const base={label:d.label,discount_type:d.discount_type,discount_value:Number(String(d.discount_value).replace(',','.')),min_total:0,valid_from:d.valid_from,valid_to:d.valid_to,max_uses:null,active:!!d.active,status:'active',restricted,products};
        if(!d.id){ list=[{id:nextId++,code:String(d.code).toUpperCase(),used_count:0,discount_sum:0,...base},...list]; return reply(200,{success:true,message:'Kod został utworzony.',promo_codes:list}); }
        list=list.map(x=>x.id===d.id?{...x,...base}:x); return reply(200,{success:true,message:'Zapisano zmiany kodu.',promo_codes:list});
      }
      return reply(400,{success:false,message:'Nieobsługiwana operacja.'});
    }
    return reply(200,{...bootPayload,promo_codes:list});
  };
}'''
def card(page,code): return page.locator('.pr-card',has=page.locator('.pr-code',has_text=code))
def norm(s): return re.sub(r'\s+',' ',s.replace(' ',' ')).strip()
def checked(page): return page.evaluate("()=>[...document.querySelectorAll('#promoProducts input[data-promo-page]:checked')].map(i=>i.dataset.promoPage)")
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
    for width in (1300,390):
        page=browser.new_page(viewport={'width':width,'height':900},locale='pl-PL')
        errors=[]; page.on('pageerror',lambda e: errors.append(str(e)))
        page.set_content('<!doctype html><html><head></head><body></body></html>')
        page.evaluate(SERVER,[boot]); page.set_content(html); page.evaluate(SERVER,[boot]); page.wait_for_timeout(500)
        page.locator('button[data-tab="promo"]').first.click(); page.wait_for_selector('#promoList .pr-card',timeout=8000)
        # --- domyślnie: wszystkie produkty, lista ukryta
        assert page.locator('#promoScopeField label').first.inner_text()=='Produkty objęte kodem'
        assert page.locator('input[name=promoScope][value=all]').is_checked() and not page.locator('input[name=promoScope][value=selected]').is_checked()
        assert page.locator('#promoProducts').is_hidden()
        assert 'wszystkich produktów' in norm(page.locator('#promoPreview').inner_text()),norm(page.locator('#promoPreview').inner_text())
        # --- karty: zakres każdego kodu
        assert 'Dotyczy: Wizytówki 24h, Ulotki 24h' in norm(card(page,'ULOTKI15').inner_text()),norm(card(page,'ULOTKI15').inner_text())
        assert 'Dotyczy: wszystkie produkty' in norm(card(page,'WSZYSTKO10').inner_text())
        # --- wybór „Tylko wybrane produkty”: lista z 18 kategoriami w 5 grupach
        page.locator('input[name=promoScope][value=selected]').check(); page.wait_for_timeout(100)
        assert page.locator('#promoProducts').is_visible()
        assert page.locator('#promoProducts input[data-promo-page]').count()==18 and page.locator('#promoProducts .pr-group').count()==5
        heads=[norm(h) for h in page.locator('#promoProducts .pr-group h4').all_inner_texts()]; assert heads==['Szybki dostęp','Reklama i wielki format','Dla firm','Branżowe i wydarzenia','Odzież'],heads
        assert checked(page)==[] and 'zaznacz kategorie' in norm(page.locator('#promoPreview').inner_text())
        page.locator('[data-promo-prod-all]').click(); assert len(checked(page))==18
        page.locator('[data-promo-prod-none]').click(); assert checked(page)==[]
        page.locator('#promoProducts label',has_text='Ulotki 24h').first.click(); page.locator('#promoProducts label',has_text='Plakaty 24h').first.click()
        assert checked(page)==['Ulotki 24h','Plakaty 24h'],checked(page)
        pv=norm(page.locator('#promoPreview').inner_text()); assert 'z 2 kategorii (Ulotki 24h, Plakaty 24h)' in pv,pv
        # --- pusty wybór: serwer odrzuca, formularz zostaje
        page.locator('#promoCode').fill('PLAK20'); page.locator('#promoValue').fill('20')
        page.locator('[data-promo-prod-none]').click(); page.locator('#promoSave').click(); page.wait_for_timeout(300)
        assert 'Zaznacz co najmniej jedną kategorię' in page.locator('#promoMsg').inner_text() and page.locator('#promoCode').input_value()=='PLAK20'
        # --- zapis z dwiema kategoriami
        page.locator('#promoProducts label',has_text='Ulotki 24h').first.click(); page.locator('#promoProducts label',has_text='Plakaty 24h').first.click(); page.locator('#promoSave').click(); page.wait_for_timeout(400)
        call=page.evaluate('window.__calls.at(-1)'); assert call['action']=='promo_save' and call['products_mode']=='selected' and call['products']==['Ulotki 24h','Plakaty 24h'] and call['code']=='PLAK20',call
        assert 'Dotyczy: Ulotki 24h, Plakaty 24h' in norm(card(page,'PLAK20').inner_text())
        # formularz po zapisie wraca do „wszystkie”, lista pusta i ukryta
        assert page.locator('input[name=promoScope][value=all]').is_checked() and page.locator('#promoProducts').is_hidden() and checked(page)==[]
        # --- zapis kodu na wszystko niesie products_mode=all
        page.locator('#promoCode').fill('WSZ5'); page.locator('#promoValue').fill('5'); page.locator('#promoSave').click(); page.wait_for_timeout(400)
        call=page.evaluate('window.__calls.at(-1)'); assert call['products_mode']=='all' and call['products']==[],call
        assert 'Dotyczy: wszystkie produkty' in norm(card(page,'WSZ5').inner_text())
        # --- edycja kodu z zakresem: radio, zaznaczone kategorie, widoczna lista
        card(page,'ULOTKI15').locator('[data-promo-edit]').click(); page.wait_for_timeout(200)
        assert page.locator('input[name=promoScope][value=selected]').is_checked() and page.locator('#promoProducts').is_visible()
        assert checked(page)==['Wizytówki 24h','Ulotki 24h'],checked(page)
        assert 'z 2 kategorii' in norm(page.locator('#promoPreview').inner_text())
        # zmiana listy i zapis
        page.locator('#promoProducts label',has_text='Kalendarze').first.click(); page.locator('#promoSave').click(); page.wait_for_timeout(400)
        call=page.evaluate('window.__calls.at(-1)'); assert call['id']==2 and call['products']==['Wizytówki 24h','Ulotki 24h','Kalendarze'],call
        assert 'Dotyczy: Wizytówki 24h, Ulotki 24h, Kalendarze' in norm(card(page,'ULOTKI15').inner_text())
        # --- edycja i przejście na „wszystkie”
        card(page,'ULOTKI15').locator('[data-promo-edit]').click(); page.locator('input[name=promoScope][value=all]').check(); page.wait_for_timeout(100)
        assert page.locator('#promoProducts').is_hidden() and 'wszystkich produktów' in norm(page.locator('#promoPreview').inner_text())
        page.locator('#promoSave').click(); page.wait_for_timeout(400)
        call=page.evaluate('window.__calls.at(-1)'); assert call['id']==2 and call['products_mode']=='all',call
        assert 'Dotyczy: wszystkie produkty' in norm(card(page,'ULOTKI15').inner_text())
        # --- edycja kodu na wszystko: lista ukryta; anulowanie edycji resetuje zakres
        card(page,'PLAK20').locator('[data-promo-edit]').click(); assert checked(page)==['Ulotki 24h','Plakaty 24h']
        page.locator('#promoCancel').click(); assert page.locator('input[name=promoScope][value=all]').is_checked() and checked(page)==[] and page.locator('#promoProducts').is_hidden()
        card(page,'WSZ5').locator('[data-promo-edit]').click(); assert page.locator('input[name=promoScope][value=all]').is_checked() and page.locator('#promoProducts').is_hidden()
        page.locator('#promoCancel').click()
        dims=page.evaluate('({scroll:document.documentElement.scrollWidth,inner:innerWidth})'); assert dims['scroll']<=dims['inner']+1,(width,dims)
        page.locator('input[name=promoScope][value=selected]').check(); page.wait_for_timeout(100)
        dims=page.evaluate('({scroll:document.documentElement.scrollWidth,inner:innerWidth})'); assert dims['scroll']<=dims['inner']+1,('lista otwarta',width,dims)
        out=Path(__import__('os').environ.get('D24_OUT','/tmp')); out.mkdir(parents=True,exist_ok=True)
        page.locator('#promoFormCard').screenshot(path=str(out/f'promo-products-staff-{width}.png'))
        assert not errors,errors
        print('PASS promo products staff panel width',width,flush=True)
        page.close()
    browser.close()
print('PASS promo_products_staff_02635_browser')
