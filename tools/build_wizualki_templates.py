#!/usr/bin/env python3
"""Jednorazowo: z przykładowej wizualki Druk24 (jasna koszulka, przód i tył 2576×1449) robi warstwy szablonu:
   front/back: *_fill.png (sylwetka – tu wchodzi kolor koszulki) i *_line.png (kontur – czarny z alfą), logo.png.
Użycie: python3 build_templates.py przyklad.jpg katalog_wyjsciowy"""
import sys, numpy as np, cv2
from PIL import Image

src, out = sys.argv[1], sys.argv[2]
a = np.array(Image.open(src).convert('RGB')).astype(np.float32)
L = a.mean(axis=2)
H, W = L.shape
FRONT = (22, 101, 1203, 1212)   # x, y, w, h na obrazku 2576×1449
BACK = (1357, 108, 1203, 1212)
LOGO = (1128, 26, 322, 104)
FILL = np.median(L[900:1000, 400:500])
# tło = biały obszar połączony z rogiem
bgmask = (L >= 247).astype(np.uint8)
ff = bgmask.copy(); m = np.zeros((H + 2, W + 2), np.uint8)
cv2.floodFill(ff, m, (3, 3), 2)
background = (ff == 2)
sil = (~background).astype(np.uint8)
sil[:100, :] = 0; sil[1325:, :] = 0                           # logo i podpisy poza sylwetką
sil[:135, 1120:1460] = 0
sil[:, 1226:1350] = 0                                          # przerwa między koszulkami
silf = cv2.GaussianBlur(sil.astype(np.float32), (0, 0), 0.8)
line = np.clip((FILL - L - 4) / (FILL - 4), 0, 1)
line[line < 0.03] = 0
line[:100, :] = 0; line[1325:, :] = 0
line[:135, 1120:1460] = 0

def crop(arr, box):
    x, y, w, h = box
    return arr[y:y + h, x:x + w]

# usuń nadruk z przodu (krawat) – w tym prostokącie nie ma konturów koszulki
fl = line.copy(); fl[255:790, 540:725] = 0
for name, box, ln in (('front', FRONT, fl), ('back', BACK, line)):
    fill = np.zeros(crop(silf, box).shape + (4,), np.uint8)
    fill[..., :3] = 255; fill[..., 3] = (np.clip(crop(silf, box), 0, 1) * 255).astype(np.uint8)
    Image.fromarray(fill, 'RGBA').save(f'{out}/{name}_fill.png', optimize=True)
    lin = np.zeros(crop(ln, box).shape + (4,), np.uint8)
    lin[..., 3] = (crop(ln, box) * 255).astype(np.uint8)
    Image.fromarray(lin, 'RGBA').save(f'{out}/{name}_line.png', optimize=True)
# logo: odzyskaj kolor i przezroczystość z białego tła
x, y, w, h = LOGO
p = a[y:y + h, x:x + w]
alpha = 1 - p.min(axis=2) / 255.0
alpha = np.clip(alpha * 1.04, 0, 1)
rgb = np.where(alpha[..., None] > 0.02, (p - 255 * (1 - alpha[..., None])) / np.maximum(alpha[..., None], 1e-3), 0)
lg = np.zeros((h, w, 4), np.uint8); lg[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8); lg[..., 3] = (alpha * 255).astype(np.uint8)
Image.fromarray(lg, 'RGBA').save(f'{out}/logo.png', optimize=True)
print('fill', FILL, 'ok')
