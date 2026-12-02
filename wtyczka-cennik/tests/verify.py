import json, re, html, sys, collections, glob, os
OUT = os.environ.get('D24_OUT', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out'))
D = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'prices.json')))

def leaves(o, skip=()):
    out = []
    if isinstance(o, dict):
        for k, v in o.items():
            if k in skip: continue
            out += leaves(v, skip)
    elif isinstance(o, list):
        for v in o: out += leaves(v, skip)
    elif isinstance(o, (int, float)) and not isinstance(o, bool):
        out.append(float(o))
    return out

def dedupe_variants(root, names=None, skip_types=()):
    out = []
    for t, prod in root.items():
        if names is not None and t not in names: continue
        if t in skip_types: continue
        seen = set()
        for v, data in prod['warianty'].items():
            key = json.dumps(data['formaty'], sort_keys=True)
            if key in seen: continue
            seen.add(key)
            out += leaves(data['formaty'])
    return out

def merged_rows(root, names):
    # identical rows inside one matrix are merged (teczki / koperty)
    out = []
    for t, prod in root.items():
        if t not in names: continue
        seen = set()
        for v, data in prod['warianty'].items():
            key = json.dumps(data['formaty'], sort_keys=True)
            if key in seen: continue
            seen.add(key)
            rows = set()
            for fmt, q in data['formaty'].items():
                rk = json.dumps(q, sort_keys=True)
                if rk in rows: continue
                rows.add(rk); out += leaves(q)
    return out

def tiers(items, tk):
    out = []
    for x in items: out.append(float(x[tk]))
    return out

def apparel():
    o = D['odziez_z_nadrukiem']; P = o['produkty']; out = []
    prints = P['Sam nadruk']['Nadruk na odzieży klienta']['ceny']
    for cat in ['Koszulki bawełniane', 'Koszulki poliestrowe', 'Koszulki polo', 'Bluzy']:
        for n, d in P[cat].items():
            for sz, pr in prints.items(): out.append(float(d['cena_odziezy']) + pr)
    for n, d in P['Kamizelki odblaskowe'].items():
        allowed = set(d['dostepne_nadruki']['przod']) | set(d['dostepne_nadruki']['tyl'])
        for sz in allowed: out.append(float(d['cena_odziezy']) + prints[sz])
    for cat in ['Czapki', 'Torby bawełniane', 'Worki bawełniane']:
        for n, d in P[cat].items():
            if d.get('nadruk_w_cenie'): out += leaves(d['ceny'])
    out += [float(v) for v in prints.values()]
    return out

def banners():
    out = []
    for n, d in D['banery'].items():
        if d.get('progi_cenowe'): out += tiers(d['progi_cenowe'], 'cena_m2')
        else: out.append(float(d['cena_m2']))
        out.append(float(d['minimum_zamowienia']))
    return out

def pvc():
    d = D['pvc']['Folia z nadrukiem + PCV']; out = []
    for t, i in d['grubosci'].items(): out += tiers(i['progi_cenowe_m2'], 'cena_m2')
    out.append(float(d['minimum_zamowienia'])); return out

def digital():
    d = D['druk_cyfrowy_i_ksero']; out = []
    out += leaves(d['druk_cyfrowy']) + leaves(d['ksero_i_druk']) + leaves(d['ksero_ksiazki'])
    out += [float(v) for v in d['doplaty_do_papieru'].values() if v > 0]
    out += leaves(d['dla_studentow']) + leaves(d['skanowanie'])
    return out

def rollup():
    out = []
    for p, sizes in D['rollup'].items():
        for s, d in sizes.items(): out += tiers(d['progi_ilosciowe'], 'cena_sztuki')
    return out

def wedding(types):
    out = []
    for t in types:
        prod = D['sluby_wesela_imprezy'][t]
        for v, f in prod['warianty'].items(): out += leaves(f)
    return out

def stickers():
    out = []
    for n, d in D['naklejki']['powierzchniowe'].items():
        if d.get('progi_cenowe_mb'): out += tiers(d['progi_cenowe_mb'], 'cena_mb')
        else: out.append(float(d['cena_m2']))
    return out

EXPECT = {
 'ulotki-cyfrowe': lambda: leaves(D['ulotki']['Cyfrowy']['Standard']),
 'ulotki-skladane-cyfrowe': lambda: leaves(D['ulotki']['Cyfrowy']['Składane']),
 'ulotki-offset': lambda: leaves(D['ulotki']['Offsetowy']['Standard']),
 'ulotki-skladane-offset': lambda: leaves(D['ulotki']['Offsetowy']['Składane']),
 'plakaty-cyfrowe': lambda: leaves(D['plakaty']['Cyfrowy 24h']),
 'plakaty-offset': lambda: leaves(D['plakaty']['Offsetowy']),
 'plakaty-wielkoformatowe': lambda: [float(t['cena_sztuki']) for f in D['plakaty']['Wielkoformatowy 24h'].values() for t in f['progi_ilosciowe']],
 'wizytowki-cyfrowe': lambda: leaves(D['wizytowki']['cyfrowe']['standard']),
 'wizytowki-cyfrowe-folia': lambda: leaves(D['wizytowki']['cyfrowe']['folia_soft_touch_lub_blysk']),
 'wizytowki-offset': lambda: leaves(D['wizytowki']['offsetowe']),
 'papier-firmowy': lambda: leaves(D['papier_firmowy']['preprint_90g_kolor_jednostronny']),
 'notesy': lambda: dedupe_variants(D['notesy_i_bloczki'], ['Notesy klejone', 'Notesy spiralowane']),
 'bloczki': lambda: dedupe_variants(D['notesy_i_bloczki'], ['Bloczki samokopiujące']),
 'biuwary': lambda: dedupe_variants(D['kalendarze'], ['Biuwary']),
 'kalendarze': lambda: dedupe_variants(D['kalendarze'], skip_types=('Biuwary',)),
 'teczki': lambda: merged_rows(D['materialy_firmowe'], ['Teczki ofertowe']),
 'koperty': lambda: merged_rows(D['materialy_firmowe'], ['Koperty z nadrukiem']),
 'naklejki': stickers,
 'taxi': lambda: [float(d['cena_sztuki']) for d in D['naklejki']['taxi'].values()],
 'odziez': apparel,
 'banery': banners,
 'pcv': pvc,
 'pianka': lambda: [float(t['cena_sztuki']) for f in D['pvc']['Plansza pianka 5 mm']['formaty'].values() for t in f['progi_ilosciowe']],
 'plotno': lambda: leaves(D['obrazy_na_plotnie']['formaty']),
 'rollup': rollup,
 'druk-cyfrowy': digital,
 'oprawa': lambda: leaves(D['oprawa_prac']['rodzaje_opraw']),
 'laminowanie': lambda: leaves(D['laminowanie']['formaty']),
 'zaproszenia': lambda: wedding(['Zaproszenia', 'Zaproszenia składane', 'Zaproszenia z folią satynową']),
 'zaproszenia-skladane': lambda: wedding(['Zaproszenia składane', 'Zaproszenia z folią satynową']),
 'plan-stolow': lambda: wedding(['Plan stołów']),
 'dekoracja-sali': lambda: wedding(['Dekoracja sali']),
 'restauracje': lambda: dedupe_variants(D['restauracje_hotele']),
}

def rendered(path):
    s = open(path, encoding='utf-8').read()
    s = re.sub(r'<style.*?</style>', '', s, flags=re.S)
    t = html.unescape(re.sub(r'<[^>]+>', ' ', s))
    vals = []
    for m in re.finditer(r'(?<![\d,])(\d[\d\u00a0]*(?:,\d+)?)\u00a0zł', t):
        vals.append(float(m.group(1).replace(' ', '').replace(' ', '').replace(',', '.')))
    return vals

bad = 0
for id_, fn in EXPECT.items():
    exp = sorted(fn()); got = sorted(rendered(os.path.join(OUT, f't_{id_}.html')))
    ok = exp == got
    if not ok:
        bad += 1
        ce, cg = collections.Counter(exp), collections.Counter(got)
        print('MISMATCH', id_, 'expected', len(exp), 'rendered', len(got))
        print('  missing in output:', dict(ce - cg)); print('  extra in output:', dict(cg - ce))
    else:
        print('ok  ', id_, len(exp))
print('MISMATCHES:', bad)
