#!/usr/bin/env python3
"""Podmienia ceny w kodzie strony /oferta/ulotki-i-plakaty/ na skróty [d24_cena k="…"].

Reszta strony (teksty, nagłówki, układ) zostaje bez zmian — tylko każda liczba przed „zł” w sekcji
„Cennik wydruków” staje się skrótem, który w chwili wyświetlenia strony czyta cenę z data/prices.json.

Użycie: python3 podmien_ceny_ulotki_i_plakaty.py kod_strony.txt wynik.txt
"""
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


def shortcode(key):
    return '[d24_cena k="%s"]' % '|'.join(key)


def convert(text):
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
                    key = [root, sub, lm.group('fmt'), 'progi_ilosciowe', 'min_szt=1', 'cena_sztuki']
                else:
                    key = [root, sub, lm.group('fmt'), lm.group('qty')]
                new_lines.append(lm.group('pre') + shortcode(key))
                n_done += 1
            return '<p>' + '<br>'.join(new_lines) + '</p>'

        out.append(re.sub(r'<p>(.*?)</p>', fix_paragraph, part, flags=re.S))
    return ''.join(out), n_total, n_done, skipped


if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    result, total, done, skipped = convert(open(src, encoding='utf-8').read())
    open(dst, 'w', encoding='utf-8').write(result)
    print('cen w sekcji:', total, '| podmienionych na skróty:', done)
    for line in skipped:
        print('POMINIĘTO:', line)
