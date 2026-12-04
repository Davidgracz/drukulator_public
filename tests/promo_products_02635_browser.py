"""0.26.35: kody rabatowe na wybrane produkty w koszyku — zniżka tylko od pozycji z objętych kategorii (meta.page), minimum liczone od tych
pozycji, komunikaty (kod nie pasuje do koszyka, poniżej minimum, zakres kodu), brak usuwania zapamiętanego kodu, gdy koszyk chwilowo nie pasuje,
kod bez ograniczenia działa jak dotąd, pozycja dodana do koszyka dostaje meta.page, payload zamówienia, tłumaczenie EN. Serwer jest atrapą
w przeglądarce (te same reguły sprawdza po stronie serwera promo_0260_harness.php)."""
import json,re
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
html=(root/'index.html').read_text()
html=re.sub(r'<script[^>]*\bsrc=[^>]*>\s*</script>','',html,flags=re.I)
html=re.sub(r'<link[^>]*\brel="stylesheet"[^>]*>','',html,flags=re.I)
html=re.sub(r'<img[^>]*>','',html,flags=re.I)
styles=['assets/styles.css','assets/frontend-refresh.css','assets/druk24-brand-forms.css','assets/product-preview.css','assets/checkout-experience.css','assets/intelligent-search.css','assets/quote-assistant-235.css','assets/intelligent-configurator.css','assets/variant-comparison.css','assets/changes-02313.css','assets/malfini-preview.css','assets/compact-choices.css','assets/order-experience-239.css','assets/ux-clarity.css']
scripts=['js/i18n.js','js/calculators.js','js/checkout-experience.js','js/intelligent-search.js','js/quote-interpreter.js','js/malfini-preview.js','js/app.js','js/frontend-refresh.js','js/smart-forms.js','js/product-preview.js','js/intelligent-configurator.js','js/variant-comparison.js']
prices,terms,cases=[json.loads((root/f).read_text()) for f in ['data/prices.json','data/search-terms.json','data/case-items.json']]
GENERIC='Kod rabatowy jest nieprawidłowy lub nieaktualny.'
FLY,BC,BAN,POS='Ulotki 24h','Wizytówki 24h','Folie i banery 24h','Plakaty 24h'
DB={
  'ULOTKI15':{'code':'ULOTKI15','label':'','type':'percent','value':15,'minTotal':0,'validTo':'','products':[BC,FLY]},
  'BANER200':{'code':'BANER200','label':'','type':'amount','value':200,'minTotal':100,'validTo':'','products':[BAN]},
  'WSZYSTKO10':{'code':'WSZYSTKO10','label':'','type':'percent','value':10,'minTotal':0,'validTo':'','products':[]},
}
def item(price,page,title=None,i=1):
    meta={"productType":"other"}
    if page is not None: meta["page"]=page
    return {"id":i,"title":title or (page or 'Stara pozycja'),"description":"opis","price":price,"details":[],"meta":meta}
def boot(browser,width,cart,promo=None,lang=None):
    page=browser.new_page(viewport={'width':width,'height':900},locale='pl-PL')
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.set_content(html,wait_until='domcontentloaded',timeout=20000)
    page.evaluate('''([cart,promo,db])=>{const m=new Map();const st={getItem:k=>m.get(k)??null,setItem:(k,v)=>m.set(k,String(v)),removeItem:k=>m.delete(k),clear:()=>m.clear()};Object.defineProperty(window,'localStorage',{value:st,configurable:true});Object.defineProperty(window,'sessionStorage',{value:st,configurable:true});
      st.setItem('drukulator_cart',JSON.stringify(cart)); if(promo) st.setItem('drukulator_promo',JSON.stringify(promo));
      window.__beacons=[];window.__promoCalls=[];window.__orders=[];window.__promoDb=db;
      navigator.sendBeacon=(url,blob)=>{window.__beacons.push({url,blob});return true;};
      HTMLAnchorElement.prototype.click=function(){window.__download=this.download;};}''',[cart,promo,DB])
    page.evaluate('''([pr,tr,ci,generic])=>{
      const json=(status,obj)=>({ok:status>=200&&status<300,status,text:async()=>JSON.stringify(obj)});
      const eligible=(row,items,total)=>row.products.length?items.filter(i=>row.products.includes(i.page)).reduce((s,i)=>s+i.price,0):total;
      window.fetch=async (u,opt)=>{u=String(u);
      if(u.includes("promo-validate.php")){
        const body=JSON.parse(opt.body); window.__promoCalls.push(body);
        const code=String(body.code||'').replace(/\\s+/g,'').toUpperCase();
        const row=window.__promoDb[code];
        if(!row) return json(200,{success:true,valid:false,reason:'invalid',message:generic});
        const base=eligible(row,body.items||[],body.productsTotal);
        if(row.products.length && base<=0) return json(200,{success:true,valid:false,reason:'products',message:'Ten kod obowiązuje tylko na: '+row.products.join(', ')+'. W koszyku nie ma takich produktów.'});
        if(row.minTotal>0 && base<row.minTotal) return json(200,{success:true,valid:false,reason:'min_total',message:'Ten kod obowiązuje przy wartości produktów objętych kodem od '+row.minTotal.toFixed(2).replace('.',',')+' zł. Dotyczy: '+row.products.join(', ')+'.'});
        return json(200,{success:true,valid:true,message:'Kod rabatowy został zastosowany.',...row});}
      if(u.includes("send-order.php")){
        const payload=JSON.parse(opt.body); window.__orders.push(payload);
        const row=payload.promoCode?window.__promoDb[String(payload.promoCode).toUpperCase()]:null;
        const products=payload.cart.reduce((s,i)=>s+i.price,0);
        const base=row?eligible(row,payload.cart.map(i=>({page:i.meta&&i.meta.page||'',price:i.price})),products):0;
        const discount=row?(row.type==='percent'?Math.round(base*100*row.value/100)/100:Math.min(base,row.value)):0;
        return json(200,{success:true,orderId:'T-1',confirmationSent:true,promoCode:row?row.code:'',promoDiscount:discount,total:products-discount});}
      return {ok:true,status:200,json:async()=>u.includes("prices.json")?pr:u.includes("search-terms.json")?tr:u.includes("case-items.json")?ci:{success:true}};}}''',[prices,terms,cases,GENERIC])
    for style in styles: page.evaluate('css=>{const node=document.createElement("style");node.textContent=css;document.head.append(node);}',(root/style).read_text())
    for script in scripts: page.add_script_tag(content=(root/script).read_text())
    page.wait_for_selector('#homeProductSearch',state='attached',timeout=15000)
    page.wait_for_selector('#cartFinalTotal',timeout=8000)
    page.wait_for_timeout(250)
    if lang: page.evaluate('l=>window.DrukulatorI18n.setLanguage(l)',lang); page.wait_for_timeout(400)
    return page,errors
def t(page,sel): return re.sub(r'\s+',' ',page.locator(sel).first.inner_text().replace(' ',' ')).strip()
def stored(page,key): return page.evaluate('k=>localStorage.getItem(k)',key)
def apply(page,code):
    page.locator('summary:has-text("Masz kod rabatowy?")').click() if not page.locator('#promoInput').is_visible() else None
    page.locator('#promoInput').fill(code); page.locator('#promoApply').click(); page.wait_for_timeout(350)
def fill_order(page):
    page.locator('#orderName').fill('Jan Test'); page.locator('#orderEmail').fill('jan@example.com')
    if not page.locator('#orderPrivacy').is_checked(): page.locator('#orderPrivacy').check()

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
    for width in (1300,390):
        # --- 1) kod na ulotki i wizytówki: zniżka tylko od ulotek (200 zł z 300 zł)
        page,errors=boot(browser,width,[item(200,FLY,i=1),item(100,BAN,i=2)])
        assert t(page,'#cartFinalTotal')=='300,00 zł'
        apply(page,'ulotki15')
        call=page.evaluate('window.__promoCalls.at(-1)')
        assert call['items']==[{'page':FLY,'price':200},{'page':BAN,'price':100}] and call['productsTotal']==300,call       # serwer dostaje kategorię i cenę każdej pozycji
        promo=json.loads(stored(page,'drukulator_promo')); assert promo['code']=='ULOTKI15' and promo['products']==[BC,FLY],promo
        assert t(page,'#cartFinalTotal')=='270,00 zł',t(page,'#cartFinalTotal')             # 15% z 200 zł, banery bez zniżki
        box=t(page,'#cartPromoBox'); assert '−15% na wybrane produkty' in box and f'Kod dotyczy: {BC}, {FLY}' in box and 'Zniżka liczy się od 200,00 zł (koszyk: 300,00 zł)' in box,box
        assert '−30,00 zł' in box and 'Produkty po zniżce' in box and '270,00 zł' in box,box
        assert page.locator('#cartPromoBox .is-warning').count()==0
        # --- 2) kod bez ograniczenia (stary zapis bez pola products w pamięci przeglądarki) działa na cały koszyk
        page.close()
        page,errors=boot(browser,width,[item(200,FLY,i=1),item(100,BAN,i=2),item(50,None,i=3)],promo={'code':'WSZYSTKO10','label':'','type':'percent','value':10,'minTotal':0,'validTo':''})
        assert t(page,'#cartFinalTotal')=='315,00 zł',t(page,'#cartFinalTotal')            # 10% z 350 zł, także dla pozycji bez kategorii
        box=t(page,'#cartPromoBox'); assert '−10% na produkty' in box and 'na wybrane produkty' not in box and 'Kod dotyczy' not in box,box
        page.close()
        # --- 3) zapamiętany kod na wybrane produkty, a w koszyku tylko banery: kod zostaje, zniżka 0, ostrzeżenie; serwer nie usuwa kodu
        saved={'code':'ULOTKI15','label':'','type':'percent','value':15,'minTotal':0,'validTo':'','products':[BC,FLY]}
        page,errors=boot(browser,width,[item(100,BAN,i=1)],promo=saved)
        page.wait_for_timeout(500)
        assert t(page,'#cartFinalTotal')=='100,00 zł'
        box=t(page,'#cartPromoBox'); assert f'Ten kod obowiązuje tylko na: {BC}, {FLY}.' in box and 'Dodaj taki produkt' in box,box
        assert page.locator('#cartPromoBox .is-warning').count()==1 and page.locator('#cartPromoBox .d24-promo__lines').count()==0
        assert stored(page,'drukulator_promo') is not None and page.evaluate('window.__promoCalls.length')==1,'kod nie został usunięty po ponownym sprawdzeniu'
        # --- 4) wysyłka zamówienia bez pasujących pozycji: promoCode nie jest dołączany (zniżka 0)
        page.locator('#orderName').wait_for(timeout=8000); fill_order(page); page.locator('#sendOrder').click(); page.wait_for_timeout(600)
        order=page.evaluate('window.__orders.at(-1)'); assert order and 'promoCode' not in order and order['cart'][0]['meta']['page']==BAN,order
        page.close()
        # --- 5) wpisanie kodu, gdy w koszyku nie ma pasującej pozycji: ostrzeżenie z serwera, kod nie jest zapisany
        page,errors=boot(browser,width,[item(100,BAN,i=1)])
        apply(page,'ULOTKI15')
        status=t(page,'#promoStatus'); assert 'Ten kod obowiązuje tylko na: Wizytówki 24h, Ulotki 24h' in status and 'W koszyku nie ma takich produktów.' in status,status
        assert page.locator('#promoStatus .is-warning').count()==1 and stored(page,'drukulator_promo') is None
        page.close()
        # --- 6) minimum liczone od produktów objętych kodem: banery 90 zł < 100 zł, choć koszyk ma 490 zł
        page,errors=boot(browser,width,[item(90,BAN,i=1),item(400,FLY,i=2)])
        apply(page,'BANER200')
        status=t(page,'#promoStatus'); assert 'objętych kodem od 100,00 zł' in status and f'Dotyczy: {BAN}.' in status and stored(page,'drukulator_promo') is None,status
        assert page.locator('#promoStatus .is-warning').count()==1
        page.close()
        # kod zapamiętany, koszyk pod minimum: ostrzeżenie o minimum dla objętych produktów, zniżka 0
        saved2={'code':'BANER200','label':'','type':'amount','value':200,'minTotal':100,'validTo':'','products':[BAN]}
        page,errors=boot(browser,width,[item(90,BAN,i=1),item(400,FLY,i=2)],promo=saved2); page.wait_for_timeout(400)
        assert t(page,'#cartFinalTotal')=='490,00 zł'
        box=t(page,'#cartPromoBox'); assert 'Ten kod obowiązuje przy wartości produktów objętych kodem od 100,00 zł' in box and f'Dotyczy: {BAN}' in box and stored(page,'drukulator_promo') is not None,box
        page.close()
        # minimum spełnione: kwota 200 zł ograniczona do wartości banerów (150 zł), ulotki bez zniżki
        page,errors=boot(browser,width,[item(150,BAN,i=1),item(400,FLY,i=2)],promo=saved2); page.wait_for_timeout(400)
        assert t(page,'#cartFinalTotal')=='400,00 zł',t(page,'#cartFinalTotal')             # 550 − 150
        assert 'Zniżka liczy się od 150,00 zł (koszyk: 550,00 zł)' in t(page,'#cartPromoBox')
        # --- 7) wysyłka: pozycje niosą meta.page, kod trafia do payloadu, serwer (atrapa) liczy od objętych pozycji
        page.locator('#orderName').wait_for(timeout=8000); fill_order(page); page.locator('#sendOrder').click(); page.wait_for_timeout(700)
        order=page.evaluate('window.__orders.at(-1)')
        assert order['promoCode']=='BANER200' and [c['meta']['page'] for c in order['cart']]==[BAN,FLY],order
        done=t(page,'#orderSendStatus'); assert 'BANER200' in done and '−150,00 zł' in done,done                  # odpowiedź serwera: zniżka tylko od banerów
        page.close()
        # --- 8) tłumaczenie EN komunikatów o zakresie kodu
        page,errors=boot(browser,width,[item(100,BAN,i=1)],promo=saved,lang='en'); page.wait_for_timeout(500)
        box=t(page,'#cartPromoBox'); assert 'This code applies only to:' in box and 'Add such a product and the discount will be applied automatically.' in box and 'Ten kod' not in box and 'Dodaj taki' not in box,box
        page.close()
        page,errors=boot(browser,width,[item(200,FLY,i=1),item(100,BAN,i=2)],promo=saved,lang='en'); page.wait_for_timeout(500)
        box=t(page,'#cartPromoBox'); assert 'on selected products' in box and 'The code applies to:' in box and 'The discount is based on' in box and '(cart:' in box and 'Kod dotyczy' not in box and 'Zniżka liczy' not in box,box
        dims=page.evaluate('({scroll:document.documentElement.scrollWidth,inner:innerWidth})'); assert dims['scroll']<=dims['inner']+1,(width,dims)
        assert not errors,errors
        page.close()
        print('PASS promo products cart width',width,flush=True)
    # --- 9) prawdziwy kalkulator: pozycja dodana do koszyka dostaje meta.page = kategoria z menu (po niej kod wybiera produkty)
    page,errors=boot(browser,1300,[item(10,BAN,i=1)])
    for name in (BC,POS):
        page.locator(f'nav#navigation a[data-page="{name}"]').evaluate('b=>b.dispatchEvent(new MouseEvent("click",{bubbles:true,cancelable:true}))'); page.wait_for_timeout(500)
        page.locator('#calculate').evaluate('b=>b.click()'); page.wait_for_timeout(500)
        page.locator('#addToCart').first.evaluate('b=>b.click()'); page.wait_for_timeout(300)
    cart=json.loads(stored(page,'drukulator_cart')); pages_in_cart=[c['meta'].get('page') for c in cart]
    assert pages_in_cart==[BAN,BC,POS],pages_in_cart
    assert cart[2]['meta']['productType']=='poster','dotychczasowe pola meta zostają'
    assert not errors,errors
    page.close()
    print('PASS promo products add-to-cart meta.page',flush=True)
    browser.close()
print('PASS promo_products_02635_browser')
