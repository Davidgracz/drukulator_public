#!/usr/bin/env python3
"""Porównuje oryginalny kod strony z kodem po podmianie cen: poza cenami nic nie może się zmienić.
Użycie: python3 page_check.py oryginal.txt nowy.txt  (ABSPATH wskazuje katalog z drukulator/data/prices.json)"""
import re, subprocess, sys, os
orig, new = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))
rendered = subprocess.run(['php', os.path.join(here, 'render_page.php'), new], capture_output=True, text=True, check=True).stdout
a = open(orig, encoding='utf-8').read()
tok = re.compile(r'(\d+(?:,\d+)?) zł|—')
# usuń ceny z obu wersji i porównaj resztę znak po znaku
strip = lambda s: re.sub(r'\d+(?:,\d+)? zł|—', '§', s)
same_structure = strip(a) == strip(rendered)
print('reszta strony identyczna (poza cenami):', same_structure)
pa, pr = re.findall(r'(\d+(?:,\d+)?) zł|(—)', a), re.findall(r'(\d+(?:,\d+)?) zł|(—)', rendered)
la = [x or y for x, y in pa]; lr = [x or y for x, y in pr]
print('liczba cen: oryginał', len(la), '| po podmianie', len(lr), '| braków (—):', lr.count('—'))
changes = [(i, x, y) for i, (x, y) in enumerate(zip(la, lr)) if x != y]
print('zmienione ceny:', len(changes))
for i, x, y in changes:
    ctx = re.findall(r'[^<>]*?\d+ zł|—', a)
    print('  było', x, '→ jest', y)
sys.exit(0 if same_structure and lr.count('—') == 0 else 1)
