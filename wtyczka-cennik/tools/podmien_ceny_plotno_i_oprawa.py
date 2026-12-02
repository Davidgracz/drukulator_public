#!/usr/bin/env python3
"""Podpina ceny pod mechanizm data-price na stronach, które mają zwykły tekst z cenami:
  plotno  – /oferta/obrazy-na-plotnie/        („30 x 40 cm 75 zł”)
  oprawa  – /oferta/oprawa-prac-i-laminowanie/ („oprawa miękka 5mm – 9,90 zł”, „12,5mm - 6,5 zł”, „format A4 - 4 zł”)

Zmienia tylko liczbę przed „zł”: <span data-price="ścieżka">cena z cennika</span>. Reszta kodu zostaje bez zmian
(także zakończenia linii CRLF). Ceny, których nie da się dopasować do cennika, zostają wpisane na sztywno
i są wypisane na końcu.

Użycie: python3 podmien_ceny_plotno_i_oprawa.py plotno|oprawa wejscie.txt wyjscie.txt [prices.json]"""
import json, os, re, sys

mode, src, dst = sys.argv[1], sys.argv[2], sys.argv[3]
prices_path = sys.argv[4] if len(sys.argv) > 4 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'prices.json')
P = json.load(open(prices_path, encoding='utf-8'))
html = open(src, encoding='utf-8', newline='').read()


def fmt(v):
    return str(int(v)) if float(v) == int(v) else str(v).replace('.', ',')


def num(s):
    return float(s.replace(',', '.'))


def get(node, *keys):
    for k in keys:
        if not isinstance(node, dict) or k not in node:
            return None
        node = node[k]
    return node


skipped, changed, wrapped = [], [], 0


def wrap(prefix, price, keys, label):
    """Zwraca „prefix<span …>cena z cennika</span>” albo None, gdy cennik nie ma takiej pozycji."""
    global wrapped
    val = get(P, *keys)
    if not isinstance(val, (int, float)):
        skipped.append(label)
        return None
    wrapped += 1
    if num(price) != float(val):
        changed.append(f'{label}: {price} → {fmt(val)} zł')
    return f'{prefix}<span data-price="{"|".join(keys)}">{fmt(val)}</span>'


if mode == 'plotno':
    pat = re.compile(r'<p>(?P<a>\d+) x (?P<b>\d+) cm(?P<sep>(?:&nbsp;)? )(?P<price>\d+(?:,\d+)?) zł</p>')

    def rep(m):
        a, b = m['a'], m['b']
        label = f'{a} x {b} cm'
        out = wrap(f'<p>{a} x {b} cm{m["sep"]}', m['price'], ['obrazy_na_plotnie', 'formaty', f'{a}x{b}'], label)
        return out + ' zł</p>' if out else m.group(0)

    html = pat.sub(rep, html)

elif mode == 'oprawa':
    SECTIONS = {  # nagłówek h3 → (ścieżka w cenniku, rodzaj)
        'INTROLIGATORNIA': ('oprawa_prac|rodzaje_opraw', 'Oprawa kanałowa twarda A4'),
        'OPRAWA MIĘKKA ZACISKOWA': ('oprawa_prac|rodzaje_opraw', 'Oprawa miękka zaciskowa'),
        'BINDOWANIE - SPIRALA PLASTIKOWA': ('oprawa_prac|rodzaje_opraw', 'Bindowanie – spirala plastikowa'),
        'BINDOWANIE - SPIRALA METALOWA': ('oprawa_prac|rodzaje_opraw', 'Bindowanie – spirala metalowa'),
        'LAMINOWANIE': ('laminowanie|formaty', None),
    }
    line = re.compile(r'^(?P<pre>(?:oprawa [^<]*? )?(?:(?P<mm>\d+(?:,\d+)?)mm|format (?P<fmt>[^<]*?)) ?[-–] )(?P<price>\d+(?:,\d+)?) zł$')
    parts = re.split(r'(<h3 class="wp-block-heading">[^<]*</h3>)', html)
    out, section = [], None
    for part in parts:
        h = re.match(r'<h3 class="wp-block-heading">([^<]*)</h3>', part)
        if h:
            section = SECTIONS.get(h.group(1))
            out.append(part)
            continue
        if section is None:
            out.append(part)
            continue
        base, kind = section

        def para(pm):
            lines = pm.group(2).split('<br>')
            new = []
            for ln in lines:
                m = line.match(ln)
                if not m:
                    new.append(ln)
                    continue
                if m['mm']:
                    keys = base.split('|') + [kind, f'{m["mm"]} mm']
                    label = f'{kind} {m["mm"]} mm'
                else:
                    keys = base.split('|') + [m['fmt']]
                    label = f'laminowanie {m["fmt"]}'
                w = wrap(m['pre'], m['price'], keys, label)
                new.append(w + ' zł' if w else ln)
            return pm.group(1) + '<br>'.join(new) + pm.group(3)

        # tylko akapity z cenami (bez <strong> w treści)
        out.append(re.sub(r'(<p>)((?:(?!<strong>)[^<]|<br>)+)(</p>)', para, part))
    html = ''.join(out)
else:
    sys.exit('tryb: plotno albo oprawa')

open(dst, 'w', encoding='utf-8', newline='').write(html)
print(f'cen podpiętych pod cennik: {wrapped} | zmienionych względem strony: {len(changed)} | zostało na sztywno: {len(skipped)}')
for c in changed:
    print('  zmiana:', c)
for s in skipped:
    print('  NA SZTYWNO (brak w cenniku):', s)
