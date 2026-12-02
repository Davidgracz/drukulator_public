#!/usr/bin/env python3
"""Podpina ceny pod mechanizm data-price na stronach z cenami wpisanymi zwykłym tekstem:
  sluby – /oferta/sluby-wesela-imprezy/
  inne  – /oferta/inne/   (kalendarze, teczki, zaproszenia, koperty, plansze)

Zmienia tylko liczbę przed „zł”: <span data-price="ścieżka">cena z cennika</span>. Reszta kodu (teksty, &nbsp;, układ,
zakończenia linii CRLF) zostaje bez zmian. Ceny, których nie ma w cenniku, zostają wpisane na sztywno i są wypisane
na końcu. Sekcji bez odpowiednika w cenniku nie ruszamy.

Użycie: python3 podmien_ceny_sluby_i_inne.py sluby|inne wejscie.txt wyjscie.txt [prices.json]"""
import json, os, re, sys

mode, src, dst = sys.argv[1], sys.argv[2], sys.argv[3]
prices_path = sys.argv[4] if len(sys.argv) > 4 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'prices.json')
P = json.load(open(prices_path, encoding='utf-8'))
html = open(src, encoding='utf-8', newline='').read()

SP = r'(?:\s|&nbsp;)*'
PRICE = re.compile(r'(\d+(?:,\d+)?)(?=' + SP + r'zł)')
QTY = re.compile(r'(\d+) sztuk')


def fmt(v):
    return str(int(v)) if float(v) == int(v) else str(v).replace('.', ',')


def num(s):
    return float(s.replace(',', '.'))


def get(*keys):
    node = P
    for k in keys:
        if isinstance(node, list) and str(k).isdigit():
            node = node[int(k)] if int(k) < len(node) else None
        elif isinstance(node, dict):
            node = node.get(k)
        else:
            return None
        if node is None:
            return None
    return node


def plain(s):
    return re.sub(r'<[^>]+>|&nbsp;', '', s).strip()


wrapped, changed, skipped, kept = 0, [], [], []


def wrap_line(line, keys, label, which='last'):
    """Podmienia liczbę przed „zł” na <span data-price=…>. which: 'last' (ostatnia liczba w linii) albo 'first'."""
    global wrapped
    val = get(*keys)
    if not isinstance(val, (int, float)):
        skipped.append(label)
        return line
    ms = list(PRICE.finditer(line))
    if not ms:
        skipped.append(label)
        return line
    m = ms[-1] if which == 'last' else ms[0]
    wrapped += 1
    if num(m.group(1)) != float(val):
        changed.append(f'{label}: {m.group(1)} → {fmt(val)} zł')
    span = f'<span data-price="{"|".join(keys)}">{fmt(val)}</span>'
    return line[:m.start()] + span + line[m.end():]


def qty_and_format(line):
    q = QTY.search(line)
    if not q:
        return None, None
    prefix = plain(line[:q.start()]).strip(' –-')
    return prefix.replace('2xDL', '2×DL'), q.group(1)


def dim_key(line, spaced=False):
    m = re.match(r'^(?:plakat |obraz |PCV |X-baner )?(?:(?P<code>[AB]\d) )?\(?(?P<a>\d+)\s*[x×]\s*(?P<b>\d+)\s*cm\)?', line)
    if not m:
        return None
    sep = ' × ' if spaced else '×'
    d = f'{m["a"]}{sep}{m["b"]} cm'
    return f'{m["code"]} ({d})' if m['code'] else d


# --- obsługa sekcji: każda zwraca (klucze w cenniku, etykieta do raportu) albo None -------------------------------

def zaproszenia(group):
    variant_map = {'Papier kreda 300g': 'Papier kreda 300 g', 'Papier kreda 300g + satyna': 'Papier kreda 300 g + satyna'}

    def h(line, strong):
        fmt_, qty = qty_and_format(line)
        v = variant_map.get(strong)
        if not (fmt_ and qty and v):
            return None
        return ['sluby_wesela_imprezy', group, 'warianty', v, fmt_, qty], f'{group} {v} {fmt_} {qty} szt.'
    return h


def sztuka(group, variant_map):
    def h(line, strong):
        v = variant_map.get(strong)
        k = dim_key(line)
        if not (v and k):
            return None
        return ['sluby_wesela_imprezy', group, 'warianty', v, k], f'{group} / {v} / {k}'
    return h


def kalendarz_trojdzielny(line, strong):
    qty = QTY.match(line)
    if not qty:
        return None
    wariant = 'Płaska główka' if 'płaską główką' in strong else 'Główka wypukła — folia soft skin'
    return ['kalendarze', 'Kalendarze trójdzielne', 'warianty', wariant, 'formaty', 'Standard', qty.group(1)], f'kalendarz trójdzielny {wariant} {qty.group(1)} szt.'


def pianka_inne(line, strong):
    k = dim_key(line, spaced=True)
    if not k:
        return None
    return ['pvc', 'Plansza pianka 5 mm', 'formaty', k, 'progi_ilosciowe', '0', 'cena_sztuki'], f'pianka {k} (1 szt.)'


def teczki(line, strong):
    qty = QTY.match(line)
    v = {'Standardowe (4/0):': 'Standardowe 4/0', 'Standardowe foliowane (4/0):': 'Standardowe foliowane 4/0'}.get(strong)
    if not (qty and v):
        return None
    return ['materialy_firmowe', 'Teczki ofertowe', 'warianty', v, 'formaty', 'Jednobigowe', qty.group(1)], f'teczki {v} {qty.group(1)} szt.'


def koperty(line, strong):
    qty = QTY.match(line)
    if not qty:
        return None
    return ['materialy_firmowe', 'Koperty z nadrukiem', 'warianty', 'Offset 80 g, druk jednostronny', 'formaty', 'DL', qty.group(1)], f'koperty {qty.group(1)} szt.'


if mode == 'sluby':
    SECTIONS = {
        'ZAPROSZENIA': (zaproszenia('Zaproszenia'), 'last'),
        'ZAPROSZENIA SKŁADANE': (zaproszenia('Zaproszenia składane'), 'last'),
        'ZAPROSZENIA Z FOLIĄ SATYNOWĄ': (zaproszenia('Zaproszenia z folią satynową'), 'last'),
        'PLAN STOŁÓW': (None, 'last'),
        'DEKORACJA SALI': (None, 'last'),
    }
    PLAN = {'Plakat papier satynowy 135 gram': 'Plakat papier satynowy 135 g', 'Folia + PCV 4 mm': 'Folia + PCV 4 mm', 'Plansze Pianka 5 mm': 'Plansza Pianka 5 mm'}
    DEKO = {'Zdjęcia na PCV 4 mm': 'Zdjęcie na PCV 4 mm', 'Obrazy na płótnie': 'Obraz na płótnie', 'Plansze Pianka 5 mm': 'Plansza Pianka 5 mm', 'X-banery': 'X-baner'}
    SECTIONS['PLAN STOŁÓW'] = (sztuka('Plan stołów', PLAN), 'last')
    SECTIONS['DEKORACJA SALI'] = (sztuka('Dekoracja sali', DEKO), 'last')
elif mode == 'inne':
    SECTIONS = {
        'KALENDARZE TRÓJDZIELNE': (kalendarz_trojdzielny, 'first'),   # druga cena w linii („z białymi kopertami”) – nie ma jej w cenniku
        'PLANSZE PIANKA 5mm': (pianka_inne, 'last'),
        'TECZKI OFERTOWE JEDNO LUB DWUBIGOWE': (teczki, 'last'),
        'ZAPROSZENIA SKŁADANE': (zaproszenia('Zaproszenia składane'), 'last'),
        'ZAPROSZENIA Z FOLIĄ SATYNOWĄ': (zaproszenia('Zaproszenia z folią satynową'), 'last'),
        'KOPERTY DL, C5, C6': (koperty, 'last'),
    }
else:
    sys.exit('tryb: sluby albo inne')

parts = re.split(r'(<h3 class="wp-block-heading">[^<]*</h3>)', html)
out, section, strong = [], None, ''


def paragraph(pm):
    global strong
    inner = pm.group(1)
    if section is None:
        return pm.group(0)
    handler, which = section
    if re.fullmatch(r'<strong>.*?</strong>', inner, re.S) or ('zł' not in inner and '<strong>' in inner):
        strong = plain(inner)
        return pm.group(0)
    if 'zł' not in inner:
        return pm.group(0)
    new = []
    for ln in inner.split('<br>'):
        r = handler(ln, strong) if handler else None
        if r is None or not PRICE.search(ln):
            if PRICE.search(ln):
                kept.append(plain(ln))
            new.append(ln)
            continue
        keys, label = r
        new.append(wrap_line(ln, keys, label, which))
        # reszta linii (np. cena „z białymi kopertami”) zostaje na sztywno
        if which == 'first' and len(list(PRICE.finditer(ln))) > 1:
            kept.append(plain(ln) + '  ← druga cena w linii')
    return '<p>' + '<br>'.join(new) + '</p>'


for part in parts:
    h = re.match(r'<h3 class="wp-block-heading">([^<]*)</h3>', part)
    if h:
        section = SECTIONS.get(h.group(1))
        strong = ''
        if section is None:
            kept.append(f'[sekcja bez zmian: {h.group(1)}]')
        out.append(part)
        continue
    out.append(re.sub(r'<p>(.*?)</p>', paragraph, part, flags=re.S) if section else part)
html = ''.join(out)

open(dst, 'w', encoding='utf-8', newline='').write(html)
print(f'cen podpiętych pod cennik: {wrapped} | zmienionych względem strony: {len(changed)} | błędów mapowania: {len(skipped)}')
for c in changed:
    print('  zmiana:', c)
for s in skipped:
    print('  NIE ZNALEZIONO W CENNIKU:', s)
for k in kept:
    print('  zostaje na sztywno:', k[:110])
