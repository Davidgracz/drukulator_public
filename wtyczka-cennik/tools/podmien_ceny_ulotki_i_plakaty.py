#!/usr/bin/env python3
"""Podpina ceny na stronie /oferta/ulotki-i-plakaty/ pod cennik Drukulatora (mechanizm data-price).

Reszta strony (teksty, nagłówki, układ) zostaje bez zmian — każda liczba przed „zł” w sekcji „Cennik wydruków”
trafia do <span data-price="ścieżka|w|prices.json">liczba</span>. Skrypt strony (ten sam, co na pozostałych
stronach oferty) podmienia liczbę w przeglądarce na aktualną z /drukulator/data/prices.json; liczba w kodzie jest
wartością zapasową (widzą ją wyszukiwarki i przeglądarki bez JavaScriptu), dlatego wpisujemy w nią bieżącą cenę.

Użycie: python3 podmien_ceny_ulotki_i_plakaty.py kod_strony.txt wynik.txt [prices.json]
"""
import json
import os
import re
import sys

# nagłówek sekcji (h3) -> (pierwszy klucz w prices.json, podklucz rodzaju druku)
SECTIONS = {
    'ULOTKI - DRUK CYFROWY': ('ulotki', 'Cyfrowy'),
    'ULOTKI - DRUK OFFSETOWY': ('ulotki', 'Offsetowy'),
    'PLAKATY - DRUK CYFROWY': ('plakaty', 'Cyfrowy 24h'),
    'PLAKATY - DRUK OFFSETOWY': ('plakaty', 'Offsetowy'),
    'DRUK WIELKOFORMATOWY': ('plakaty', 'Wielkoformatowy 24h'),
}
LINE = re.compile(r'^(?P<pre>(?:plakat )?(?P<fmt>(?:[A-Z]\d|DL)(?: do (?:[A-Z]\d|DL))?)(?: \([^)]*\))?(?: –)? ?(?:(?P<qty>\d+) sztuk)? ?[-–] )(?P<price>\d+(?:,\d+)?) zł$')


def fmt(value):
    """Tak samo jak toLocaleString("pl-PL", maxFractionDigits 2) na stronie: 7,5 / 90 (bez separatora tysięcy w zapasie)."""
    value = float(value)
    return str(int(value)) if value == int(value) else ('%.2f' % value).rstrip('0').replace('.', ',')


def lookup(prices, key):
    node = prices
    for seg in key:
        node = node[int(seg)] if isinstance(node, list) else node[seg]
    return node


def span(prices, key):
    return '<span data-price="%s">%s</span>' % ('|'.join(key), fmt(lookup(prices, key)))


def convert(text, prices):
    out, n_total, n_done, skipped = [], 0, 0, []
    # dzielimy po nagłówkach h3, żeby wiedzieć, w której sekcji jesteśmy
    parts = re.split(r'(<h3 class="wp-block-heading">[^<]*</h3>)', text)
    section = None
    kind = 'Standard'
    for part in parts:
        m = re.match(r'<h3 class="wp-block-heading">([^<]*)</h3>', part)
        if m:
            section = SECTIONS.get(m.group(1).strip())
            kind = 'Standard'
            out.append(part)
            continue
        if section is None:
            out.append(part)
            continue

        def fix_paragraph(pm):
            nonlocal kind, n_total, n_done
            inner = pm.group(1)
            if '<strong>' in inner:
                kind = 'Składane' if 'SKŁADANE' in inner else 'Standard'
                return pm.group(0)
            lines = inner.split('<br>')
            new_lines = []
            for line in lines:
                n_zl = len(re.findall(r'\bzł\b', line))
                n_total += n_zl
                lm = LINE.match(line.strip())
                if not lm:
                    if n_zl:
                        skipped.append(line)
                    new_lines.append(line)
                    continue
                root, sub = section
                if root == 'ulotki':
                    key = [root, sub, kind, lm.group('fmt'), lm.group('qty')]
                elif sub == 'Wielkoformatowy 24h':
                    key = [root, sub, lm.group('fmt'), 'progi_ilosciowe', '0', 'cena_sztuki']
                    tiers = lookup(prices, key[:-1])
                    assert tiers['min_szt'] == 1, key
                else:
                    key = [root, sub, lm.group('fmt'), lm.group('qty')]
                new_lines.append(lm.group('pre') + span(prices, key) + ' zł')
                n_done += 1
            return '<p>' + '<br>'.join(new_lines) + '</p>'

        out.append(re.sub(r'<p>(.*?)</p>', fix_paragraph, part, flags=re.S))
    return ''.join(out), n_total, n_done, skipped


if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    prices_path = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'prices.json')
    prices = json.load(open(prices_path, encoding='utf-8'))
    result, total, done, skipped = convert(open(src, encoding='utf-8', newline='').read(), prices)
    open(dst, 'w', encoding='utf-8', newline='').write(result)
    print('cen w sekcji:', total, '| podpiętych pod cennik:', done)
    for line in skipped:
        print('POMINIĘTO:', line)
