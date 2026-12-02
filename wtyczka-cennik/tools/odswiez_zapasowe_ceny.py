#!/usr/bin/env python3
"""Odświeża liczby wpisane w znacznikach <span data-price="…">liczba</span> w kodzie strony oferty.

Na żywej stronie cenę i tak podmienia skrypt z prices.json; liczba w kodzie to wartość zapasowa (widzą ją wyszukiwarki
i przeglądarki bez JavaScriptu), więc warto, żeby była aktualna. Skrypt nie zmienia nic poza tymi liczbami.
Ścieżki, których nie ma w cenniku, zostają bez zmian i są wypisane (na stronie zostanie wtedy stara liczba).

Użycie: python3 odswiez_zapasowe_ceny.py kod_strony.txt wynik.txt [prices.json]
"""
import json, os, re, sys

def fmt(value):
    value = float(value)
    return str(int(value)) if value == int(value) else ('%.2f' % value).rstrip('0').replace('.', ',')

def get(prices, path):
    node = prices
    for k in path.split('|'):
        if node is None: return None
        node = node[int(k)] if isinstance(node, list) and k.isdigit() else (node.get(k) if isinstance(node, dict) else None)
    return node if isinstance(node, (int, float)) and not isinstance(node, bool) else None

if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    pp = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'prices.json')
    prices = json.load(open(pp, encoding='utf-8'))
    text = open(src, encoding='utf-8', newline='').read()
    changed, missing, total = [], [], 0
    def fix(m):
        global total
        total += 1
        value = get(prices, m.group(1))
        if value is None:
            missing.append(m.group(1)); return m.group(0)
        new = fmt(value)
        if new != m.group(2): changed.append((m.group(1), m.group(2), new))
        return '<span data-price="%s">%s</span>' % (m.group(1), new)
    out = re.sub(r'<span data-price="([^"]+)">([^<]*)</span>', fix, text)
    open(dst, 'w', encoding='utf-8', newline='').write(out)
    print('znaczników:', total, '| zmienionych liczb:', len(changed), '| ścieżek bez ceny w cenniku:', len(missing))
    for p, o, n in changed: print('  ', p, o, '→', n)
    for p in missing: print('  BRAK W CENNIKU:', p)
