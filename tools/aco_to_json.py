#!/usr/bin/env python3
"""Zamienia paletę z Photoshopa (.aco, wersja 2) na wizualki/swatches.json.
Użycie: python3 tools/aco_to_json.py paleta.aco wizualki/swatches.json
Zapisuje listę {"name": "...", "hex": "#rrggbb"} w kolejności z pliku (tylko kolory RGB)."""
import json
import struct
import sys


def read_aco(data: bytes):
    pos = 0
    version, count = struct.unpack_from('>HH', data, pos)
    pos += 4
    if version == 1:  # wersja 1 nie ma nazw; plik zwykle ma dalej blok wersji 2
        pos += count * 10
        version, count = struct.unpack_from('>HH', data, pos)
        pos += 4
    if version != 2:
        raise SystemExit('Nieobsługiwana wersja .aco: %d' % version)
    colors = []
    for _ in range(count):
        space, a, b, c, d, _pad, length = struct.unpack_from('>HHHHHHH', data, pos)
        pos += 14
        raw = data[pos:pos + length * 2]
        pos += length * 2
        name = raw.decode('utf-16-be').rstrip('\x00')
        if space == 0:  # RGB, składowe 0–65535
            rgb = [round(v / 257) for v in (a, b, c)]
            colors.append({'name': name, 'hex': '#%02x%02x%02x' % tuple(rgb)})
    return colors


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    colors = read_aco(open(sys.argv[1], 'rb').read())
    with open(sys.argv[2], 'w', encoding='utf-8') as out:
        json.dump(colors, out, ensure_ascii=False, indent=1)
        out.write('\n')
    print('Zapisano %d kolorów' % len(colors))
