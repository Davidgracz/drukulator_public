#!/usr/bin/env python3
"""Sprawdza kod strony po podpięciu cen (data-price): ścieżki istnieją w prices.json, liczba zapasowa = cena z cennika,
a poza cenami nic się nie zmieniło względem oryginału.
Użycie: python3 page_check_spans.py oryginal.txt nowy.txt [prices.json]"""
import json, os, re, sys
orig, new = sys.argv[1], sys.argv[2]
prices_path = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'prices.json')
P = json.load(open(prices_path, encoding='utf-8'))
a = open(orig, encoding='utf-8').read()
b = open(new, encoding='utf-8').read()

def get(path):  # tak samo jak getValueByPath na stronie: klucze po „|”, tablice po indeksie
    node = P
    for k in path.split('|'):
        if node is None: return None
        node = node[int(k)] if isinstance(node, list) and k.isdigit() else (node.get(k) if isinstance(node, dict) else None)
    return node

spans = re.findall(r'<span data-price="([^"]+)">([^<]*)</span>', b)
bad = [(p, t) for p, t in spans if get(p) is None]
stale = [(p, t, get(p)) for p, t in spans if get(p) is not None and float(str(t).replace(',', '.')) != float(get(p))]
# reszta strony: zamaskuj każdy span z ceną i każdą liczbę przed „zł” – cała reszta kodu musi być identyczna
norm = lambda s: re.sub(r'\d+(?:,\d+)?(?=(?:\s|&nbsp;)*zł)', '#', re.sub(r'<span data-price="[^"]+">[^<]*</span>', '#', s))
same = norm(a) == norm(b)
print('spanów:', len(spans), '| ścieżek nie ma w cenniku:', len(bad), '| liczba zapasowa ≠ cennik:', len(stale))
print('reszta strony identyczna (poza cenami):', same)
price_re = re.compile(r'(\d+(?:,\d+)?)(?:</span>)?(?:\s|&nbsp;)*zł')
old_vals, new_vals = price_re.findall(a), price_re.findall(b)
print('liczba cen „… zł”: przed', len(old_vals), '| po', len(new_vals), '| zmienione względem oryginału:', sum(1 for x, y in zip(old_vals, new_vals) if x != y))
sys.exit(0 if not bad and not stale and same else 1)
