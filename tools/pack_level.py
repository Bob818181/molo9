#!/usr/bin/env python3
"""Impacchetta res/gfx/level.png (8 bpp, indici 0-31) per lo streaming dei tile.

Produce:
  res/gfx/level_tiles.bin  tile unici 4 bpp (32 byte l'uno)
  res/gfx/level_map.bin    mappa LV_W x LV_H di u16 big-endian: bit 0-11 tile, bit 12 PAL1, bit 13 specchiato
  inc/level_data.h         dimensioni
Verifica che in ogni finestra di WINDOW colonne non servano piu' di POOL tile; se necessario
fonde i tile piu' rari con i piu' simili finche' il vincolo e' rispettato.
Uso: python3 tools/pack_level.py [POOL]
"""
import os, sys
import numpy as np
from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
POOL = int(sys.argv[1]) if len(sys.argv) > 1 else 620
WINDOW = 42

im = Image.open(os.path.join(ROOT, "res", "gfx", "level.png"))
a = np.array(im)
H, W = a.shape
R, Cn = H // 8, W // 8
pal = np.array(im.getpalette()[:96], dtype=float).reshape(32, 3)

tiles = a.reshape(R, 8, Cn, 8).transpose(0, 2, 1, 3)  # R, C, 8, 8

def key(t):
    f = t[:, ::-1]
    k1, k2 = t.tobytes(), f.tobytes()
    return (k1, False) if k1 <= k2 else (k2, True)

ids = {}
uniq = []
mp = np.zeros((R, Cn), dtype=np.int32)
flip = np.zeros((R, Cn), dtype=bool)
for r in range(R):
    for c in range(Cn):
        t = tiles[r, c]
        if t.max() >= 16 and t[t > 0].min() < 16:
            raise SystemExit(f"tile {r},{c} usa due palette")
        k, fl = key(t)
        if k not in ids:
            ids[k] = len(uniq)
            uniq.append(np.frombuffer(k, dtype=np.uint8).reshape(8, 8))
        mp[r, c] = ids[k]; flip[r, c] = fl

def window_max(mp):
    best = 0
    for c0 in range(0, Cn - WINDOW + 1):
        best = max(best, len(np.unique(mp[:, c0:c0 + WINDOW])))
    return best

print("tile unici:", len(uniq), " max per finestra:", window_max(mp), " pool:", POOL)

# fusione dei tile rari finche' ogni finestra sta nel pool
merged = 0
while window_max(mp) > POOL:
    cnt = np.bincount(mp.ravel(), minlength=len(uniq))
    alive = np.nonzero(cnt)[0]
    cols = np.array([pal[uniq[i]].ravel() for i in alive])
    order = alive[np.argsort(cnt[alive])]
    for i in order[:40]:
        ii = np.nonzero(alive == i)[0][0]
        d = ((cols - cols[ii]) ** 2).sum(1); d[ii] = 1e18
        j = alive[d.argmin()]
        mp[mp == i] = j
        merged += 1
    print("  fusi", merged, "-> max per finestra", window_max(mp))

# rinumerazione compatta
used = np.unique(mp)
remap = {int(o): n for n, o in enumerate(used)}
tiles_out = bytearray()
for o in used:
    t = uniq[o]
    p = 1 if t.max() >= 16 else 0
    t = np.where(t > 0, t - 16 * p, 0).astype(np.uint8)
    for row in t:
        for x in range(0, 8, 2):
            tiles_out.append((int(row[x]) << 4) | int(row[x + 1]))
map_out = bytearray()
for r in range(R):
    for c in range(Cn):
        o = int(mp[r, c]); t = uniq[o]
        p = 1 if t.max() >= 16 else 0
        e = remap[o] | (p << 12) | (int(flip[r, c]) << 13)
        map_out += e.to_bytes(2, "big")
open(os.path.join(ROOT, "res", "gfx", "level_tiles.bin"), "wb").write(tiles_out)
open(os.path.join(ROOT, "res", "gfx", "level_map.bin"), "wb").write(map_out)
with open(os.path.join(ROOT, "inc", "level_data.h"), "w") as f:
    f.write("/* generato da tools/pack_level.py */\n")
    f.write(f"#define LV_W {Cn}\n#define LV_H {R}\n#define LV_NUM_TILES {len(used)}\n#define LV_POOL {window_max(mp)}\n")
    cols = []
    for r_, g_, b_ in pal[:16]:
        k = [int(round(v / 36)) for v in (r_, g_, b_)]
        cols.append("0x%03X" % ((k[2] << 9) | (k[1] << 5) | (k[0] << 1)))
    f.write("static const u16 levelPal[16] = { " + ", ".join(cols) + " };\n")
print("scritti", len(used), "tile,", len(map_out) // 2, "celle; max per finestra", window_max(mp))
