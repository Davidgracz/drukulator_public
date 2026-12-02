import json, re, html, os
from html.parser import HTMLParser
D = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'prices.json')))
class T(HTMLParser):
    def __init__(s): super().__init__(); s.rows=[]; s.cur=None; s.cell=None; s.tables=[]
    def handle_starttag(s,t,a):
        if t=='table': s.rows=[]
        if t=='tr': s.cur=[]
        if t in('td','th'): s.cell=''
    def handle_endtag(s,t):
        if t in('td','th') and s.cell is not None: s.cur.append(s.cell.replace('\xa0',' ').strip()); s.cell=None
        if t=='tr' and s.cur is not None: s.rows.append(s.cur); s.cur=None
        if t=='table': s.tables.append(s.rows)
    def handle_data(s,d):
        if s.cell is not None: s.cell+=d
def tables(id_):
    p=T(); p.feed(open(os.path.join(os.environ.get('D24_OUT', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out')), f't_{id_}.html'),encoding='utf-8').read()); return p.tables
def num(x): return float(re.sub(r'[^\d,]','',x.replace(' ','')).replace(',','.'))
errs=0
def check(c,msg):
    global errs
    if not c: errs+=1; print('FAIL',msg)
# matrix: ulotki
for id_,(pt,kind) in {'ulotki-cyfrowe':('Cyfrowy','Standard'),'ulotki-offset':('Offsetowy','Standard'),'ulotki-skladane-offset':('Offsetowy','Składane')}.items():
    t=tables(id_)[0]; head=t[0]
    for r in t[1:]:
        fmt=r[0].replace('\xa0',' ')
        src=[k for k in D['ulotki'][pt][kind] if k.lower()==fmt.lower()]
        check(src,f'{id_} format {fmt}')
        for h,c in zip(head[1:],r[1:]):
            q=h.split()[0]; exp=D['ulotki'][pt][kind][src[0]].get(q)
            check((exp is None and c=='—') or (exp is not None and num(c)==exp),f'{id_} {fmt} {q}: {c} vs {exp}')
# plakaty wielkoformat
t=tables('plakaty-wielkoformatowe')[0]; head=t[0]
for r in t[1:]:
    fmt=r[0].split()[0]; tiers={x['min_szt']:x['cena_sztuki'] for x in D['plakaty']['Wielkoformatowy 24h'][fmt]['progi_ilosciowe']}
    for h,c in zip(head[1:],r[1:]):
        m=re.match(r'(?:od )?(\d+)',h); check(num(c)==tiers[int(m.group(1))],f'plak-wf {fmt} {h}')
# rollup
t=tables('rollup')[0]; head=t[0]; prod=None
for r in t[1:]:
    if len(r)==len(head): prod=r[0]; size=r[1]; vals=r[2:]
    else: size=r[0]; vals=r[1:]
    d=D['rollup'][prod][size]; tiers={x['min_szt']:x['cena_sztuki'] for x in d['progi_ilosciowe']}
    for h,c in zip(head[2:],vals):
        m=int(re.match(r'(?:od )?(\d+)',h).group(1)); check(num(c)==tiers[m],f'rollup {prod} {size} {h}')
# plotno
t=tables('plotno')[0]; head=t[0]
for r in t[1:]:
    w=int(r[0].split()[0])
    for h,c in zip(head[1:],r[1:]):
        hh=int(h.split()[0]); key=f'{w}x{hh}'; exp=D['obrazy_na_plotnie']['formaty'].get(key)
        check((exp is None and c in ('—','')) or (exp is not None and num(c)==exp),f'plotno {key}: {c} vs {exp}')
# banery tiers: reconstruct from table rows
t=tables('banery')[0]; labels=None; prod=None; src=list(D['banery'].items())
rows=t[1:]; i=0
for name,d in src:
    tiers=d.get('progi_cenowe') or [{'cena_m2':d['cena_m2']}]
    r=rows[i]; check(num(r[3])==d['minimum_zamowienia'],f'banery min {name}')
    for j,tier in enumerate(tiers):
        rr=rows[i+j]; price=rr[2] if j==0 else rr[1]
        check(num(price)==tier['cena_m2'],f'banery {name} tier {j}: {price}')
    i+=len(tiers)
check(i==len(rows),'banery row count')
# pcv: semantic labels
t=tables('pcv')[0]
for r in t[1:]:
    pass
txt=[ ' '.join(r) for r in t]
print('pcv rows:',txt)
print('placement errors:',errs)
