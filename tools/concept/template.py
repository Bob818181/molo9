#!/usr/bin/env python3
"""Genera le guide per disegnare il fondale: modello a dimensione reale, guida annotata e tabella dei colori."""
import os
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
OUT = os.path.join(ROOT, "docs")
W, H = 2560, 224
HUD, WALL, YMIN, YMAX = 24, 128, 132, 216

def guides(w):
    im = Image.new("RGBA", (w, H), (40, 44, 60, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, WALL - 1], fill=(70, 60, 80, 255))                 # facciate
    d.rectangle([0, WALL, w, H], fill=(60, 70, 70, 255))                     # pavimento
    d.rectangle([0, YMIN, w, YMAX], fill=(60, 95, 70, 255))                  # dove stanno i piedi
    d.rectangle([0, 0, w, HUD - 1], fill=(120, 40, 40, 255))                 # coperto dall'HUD
    ov = Image.new("RGBA", (w, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for x in range(0, w, 8): d.line([x, 0, x, H], fill=(255, 255, 255, 28))
    for y in range(0, H, 8): d.line([0, y, w, y], fill=(255, 255, 255, 28))
    for x in range(0, w, 64): d.line([x, 0, x, H], fill=(255, 255, 255, 70))
    for x in range(0, w, 320): d.line([x, 0, x, H], fill=(255, 220, 0, 160))
    for x in (1024, 1792): d.line([x, 0, x, H], fill=(255, 80, 200, 255), width=2)
    d.line([0, WALL, w, WALL], fill=(255, 255, 255, 160))
    im.alpha_composite(ov)
    return im

def hero_frame():
    sp = Image.open(os.path.join(ROOT, "res", "gfx", "hero.png"))
    fr = sp.crop((0, 0, 80, 96)); a = np.array(fr)
    rgba = np.dstack([np.array(fr.convert("RGB")), (a != 0).astype(np.uint8) * 255])
    return Image.fromarray(rgba, "RGBA")

# 1) modello a dimensione reale (da usare come livello sotto il disegno)
t = guides(W)
d = ImageDraw.Draw(t)
for x, name in ((8, "ZONA 1: STRADA 0-1023"), (1032, "ZONA 2: DEPOSITO 1024-1791"), (1800, "ZONA 3: MOLO 1792-2559")):
    d.text((x, 4), name, fill=(255, 255, 255, 255))
for k, cx in enumerate((0, 480, 960, 1480, 2240)):
    d.text((cx + 8, 14), "ondata %d" % (k + 1), fill=(255, 220, 0, 255))
t.save(os.path.join(OUT, "modello_livello_2560x224.png"))

# 2) guida annotata: una schermata con l'eroe in scala, ingrandita 3x
g = guides(320)
hero = hero_frame()
g.alpha_composite(hero, (40, YMIN - 94))      # eroe con i piedi sul bordo alto della zona camminabile
g.alpha_composite(hero, (200, YMAX - 94))     # eroe con i piedi sul bordo basso
g = g.resize((960, 672), Image.NEAREST)
d = ImageDraw.Draw(g)
lab = [(HUD * 3 - 20, "0-23: COPERTO DALL'HUD (qui solo cielo/tetti)"),
       (60 * 3, "24-127: FACCIATE (porte ~100 px, finestre, insegne)"),
       (WALL * 3 + 2, "128: BASE DEI MURI"),
       ((YMIN + YMAX) // 2 * 3, "132-216: ZONA DEI PIEDI (marciapiede/strada)")]
for y, s in lab:
    d.rectangle([520, y - 2, 520 + 7 * len(s), y + 12], fill=(0, 0, 0, 200))
    d.text((524, y), s, fill=(255, 255, 255, 255))
g.convert("RGB").save(os.path.join(OUT, "guida_schermata.png"))

# 3) i 512 colori del Mega Drive (canali 0,36,72,...,252)
cell = 14
pal = Image.new("RGB", (64 * cell, 8 * cell + 20), (0, 0, 0))
d = ImageDraw.Draw(pal)
for r in range(8):
    for g_ in range(8):
        for b in range(8):
            x = (b * 8 + g_) * cell; y = r * cell
            d.rectangle([x, y, x + cell - 1, y + cell - 1], fill=(r * 36, g_ * 36, b * 36))
d.text((4, 8 * cell + 4), "righe: rosso 0-7   colonne: blu 0-7 x verde 0-7   valore = livello x 36", fill=(255, 255, 255))
pal.save(os.path.join(OUT, "colori_megadrive.png"))
print("ok")
