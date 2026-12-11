#!/usr/bin/env python3
"""Anteprime di fondali disegnati in pixel art (non renderizzati), con i colori del Mega Drive.

Ogni pixel ha una "rampa" (materiale) e un livello di luce; la luce della scena si somma al livello
e il risultato viene arrotondato a fasce, con un retino a scacchiera solo sui bordi delle fasce.
Uso: python3 tools/concept/paint.py OUTDIR
"""
import os, sys, math
import numpy as np
from PIL import Image

W, H = 320, 224
LV = [0, 52, 87, 116, 144, 172, 206, 255]          # livelli DAC del Mega Drive (circa)


def C(r, g, b):
    return (r, g, b)


class Canvas:
    def __init__(self, ramps, w=W, h=H, seed=1):
        self.ramps = ramps
        self.names = {n: i for i, n in enumerate(ramps)}
        self.R = np.zeros((h, w), np.int16)
        self.L = np.zeros((h, w), np.float32)
        self.lit = np.ones((h, w), np.float32)     # 0 = non riceve luce (emissivo)
        self.w, self.h = w, h
        self.rng = np.random.default_rng(seed)

    # --- primitive
    def rect(self, x0, y0, x1, y1, ramp, lv, lit=1.0):
        x0, x1 = max(0, int(x0)), min(self.w, int(x1))
        y0, y1 = max(0, int(y0)), min(self.h, int(y1))
        if x0 >= x1 or y0 >= y1: return
        self.R[y0:y1, x0:x1] = self.names[ramp]
        self.L[y0:y1, x0:x1] = lv
        self.lit[y0:y1, x0:x1] = lit

    def px(self, x, y, ramp, lv, lit=1.0):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.R[y, x] = self.names[ramp]; self.L[y, x] = lv; self.lit[y, x] = lit

    def hline(self, x0, x1, y, ramp, lv, lit=1.0): self.rect(x0, y, x1, y + 1, ramp, lv, lit)
    def vline(self, x, y0, y1, ramp, lv, lit=1.0): self.rect(x, y0, x + 1, y1, ramp, lv, lit)

    def box(self, x0, y0, x1, y1, ramp, lv, lit=1.0, out=0, hl=None, sh=None):
        """rettangolo con contorno scuro, bordo chiaro in alto/sinistra e scuro in basso/destra"""
        self.rect(x0, y0, x1, y1, ramp, lv, lit)
        if hl is not None:
            self.hline(x0, x1, y0 + 1, ramp, hl, lit); self.vline(x0 + 1, y0 + 1, y1, ramp, hl, lit)
        if sh is not None:
            self.hline(x0, x1, y1 - 2, ramp, sh, lit); self.vline(x1 - 2, y0 + 1, y1, ramp, sh, lit)
        if out is not None:
            self.hline(x0, x1, y0, ramp, out, lit); self.hline(x0, x1, y1 - 1, ramp, out, lit)
            self.vline(x0, y0, y1, ramp, out, lit); self.vline(x1 - 1, y0, y1, ramp, out, lit)

    def disc(self, cx, cy, r, ramp, lv, lit=1.0, shade=None):
        yy, xx = np.mgrid[0:self.h, 0:self.w]
        d = (xx - cx) ** 2 + (yy - cy) ** 2
        m = d <= r * r
        self.R[m] = self.names[ramp]; self.L[m] = lv; self.lit[m] = lit
        if shade:
            sh = ((xx - cx) + (yy - cy)) / max(r, 1) * shade
            self.L[m] += sh[m]

    def cyl(self, x0, x1, y0, y1, ramp, base, lit=1.0, span=2.5):
        """cilindro verticale (tubo, palo, barile): rampa orizzontale di luce"""
        for x in range(int(x0), int(x1)):
            t = (x - x0 + 0.5) / (x1 - x0)
            v = base + span * (0.55 - abs(t - 0.3) * 1.6)
            self.rect(x, y0, x + 1, y1, ramp, v, lit)
        self.vline(int(x0), y0, y1, ramp, 0, lit); self.vline(int(x1) - 1, y0, y1, ramp, 0, lit)

    # --- materiali
    def bricks(self, x0, y0, x1, y1, ramp, bw=10, bh=5, base=3.0, var=0.6):
        self.rect(x0, y0, x1, y1, ramp, base - 1.6)          # malta
        row = 0
        for y in range(y0, y1, bh):
            off = (bw // 2) * (row & 1); row += 1
            for x in range(x0 - off, x1, bw):
                v = base + self.rng.choice([-var, 0, 0, var * 0.5])
                bx0, bx1, by1 = max(x, x0), min(x + bw - 1, x1), min(y + bh - 1, y1)
                if bx1 <= bx0: continue
                self.rect(bx0, y, bx1, by1, ramp, v)
                self.hline(bx0, bx1, y, ramp, v + 0.9)              # spigolo illuminato
                self.hline(bx0, bx1, by1 - 1, ramp, v - 0.6)         # base in ombra
                if self.rng.random() < 0.06:                         # mattone scheggiato
                    self.px(bx0 + int(self.rng.integers(1, max(2, bx1 - bx0 - 1))), y + 1, ramp, base - 1.4)

    def planks_v(self, x0, y0, x1, y1, ramp, pw=6, base=3.0):
        for x in range(x0, x1, pw):
            v = base + self.rng.choice([-0.4, 0, 0.3])
            self.rect(x, y0, min(x + pw, x1), y1, ramp, v)
            self.vline(x, y0, y1, ramp, v - 1.8)
            self.vline(x + 1, y0, y1, ramp, v + 0.7)

    def shutter(self, x0, y0, x1, y1, ramp, base=3.0):
        self.rect(x0, y0, x1, y1, ramp, base)
        for y in range(y0, y1, 4):
            self.hline(x0, x1, y, ramp, base + 1.4)
            self.hline(x0, x1, y + 1, ramp, base + 0.6)
            self.hline(x0, x1, y + 3, ramp, base - 1.3)
        self.box(x0 - 2, y0 - 4, x1 + 2, y0, ramp, base - 0.5, out=0, hl=base + 1)
        self.vline(x0 - 2, y0, y1, ramp, 0); self.vline(x1 + 1, y0, y1, ramp, 0)
        self.rect((x0 + x1) // 2 - 3, y1 - 3, (x0 + x1) // 2 + 3, y1 - 1, ramp, base - 2)

    def awning(self, x0, y0, x1, y1, rampA, rampB, sw=8):
        h = y1 - y0
        for x in range(x0, x1):
            ramp = rampA if ((x - x0) // sw) % 2 == 0 else rampB
            for y in range(y0, y1):
                t = (y - y0) / h
                self.px(x, y, ramp, 4.2 - 2.2 * t)                  # luce dall'alto: piu' chiara in cima
        # bordo a festoni
        for x in range(x0, x1):
            ramp = rampA if ((x - x0) // sw) % 2 == 0 else rampB
            k = (x - x0) % sw
            d = 2 - int(round(abs(k - sw / 2 + 0.5) / (sw / 2) * 2))
            for y in range(y1, y1 + 1 + d):
                self.px(x, y, ramp, 1.6)
            self.px(x, y1 + 1 + d, rampA, 0)
        self.hline(x0, x1, y0, rampA, 0)
        self.vline(x0, y0, y1 + 2, rampA, 0); self.vline(x1 - 1, y0, y1 + 2, rampA, 0)

    def window(self, x0, y0, x1, y1, frame, glass, lit_room=True, blinds=False, bars=1):
        self.box(x0 - 2, y0 - 2, x1 + 2, y1 + 3, frame, 3.0, out=0, hl=4.5, sh=1.5)   # cornice
        self.rect(x0 - 3, y1 + 1, x1 + 3, y1 + 4, frame, 3.5)                          # davanzale
        self.hline(x0 - 3, x1 + 3, y1 + 1, frame, 5.0); self.hline(x0 - 3, x1 + 3, y1 + 3, frame, 0.5)
        if lit_room:
            for y in range(y0, y1):
                t = (y - y0) / max(1, y1 - y0)
                self.rect(x0, y, x1, y + 1, glass, 2.6 + 1.6 * t, lit=0)
            if blinds:
                for y in range(y0 + 1, y0 + (y1 - y0) // 2, 2):
                    self.hline(x0, x1, y, glass, 1.5, lit=0)
                self.hline(x0, x1, y0 + (y1 - y0) // 2, glass, 1.0, lit=0)
        else:
            self.rect(x0, y0, x1, y1, glass, 1.0)
            for k in range(0, (x1 - x0) + (y1 - y0), 9):              # riflessi diagonali
                for j in range(3):
                    xx = x0 + k - j
                    for y in range(y0, y1):
                        x = xx - (y - y0)
                        if x0 <= x < x1: self.px(x, y, glass, 2.6 - j * 0.5)
        mx = (x0 + x1) // 2
        if bars: self.vline(mx, y0, y1, frame, 1.0); self.hline(x0, x1, (y0 + y1) // 2 - 2, frame, 1.0)

    def neon(self, x, y, text_pixels, ramp, scale=1):
        """insegna al neon da una bitmap (lista di stringhe); alone attorno"""
        hgt, wid = len(text_pixels), len(text_pixels[0])
        for yy in range(-2, hgt * scale + 2):
            for xx in range(-2, wid * scale + 2):
                near = False
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        sy, sx = (yy + dy) // scale, (xx + dx) // scale
                        if 0 <= sy < hgt and 0 <= sx < wid and text_pixels[sy][sx] == "#":
                            near = True
                if near: self.px(x + xx, y + yy, ramp, 1.0, lit=0)
        for yy in range(hgt * scale):
            for xx in range(wid * scale):
                if text_pixels[yy // scale][xx // scale] == "#":
                    self.px(x + xx, y + yy, ramp, 4.0, lit=0)
                    if (xx + yy) % 3 == 0: self.px(x + xx, y + yy, ramp, 5.0, lit=0)

    # --- uscita
    def render(self, light, ramps_col):
        yy, xx = np.mgrid[0:self.h, 0:self.w]
        bay = BAYER[yy % 4, xx % 4]
        # materiale arrotondato a fasce nette; la luce passa da una fascia all'altra con un retino breve
        lt = light * self.lit
        lv = np.round(self.L) + np.floor(lt + 0.25 + 0.5 * bay)
        out = np.zeros((self.h, self.w, 3), np.uint8)
        for i, n in enumerate(self.ramps):
            ramp = ramps_col[n]
            m = self.R == i
            idx = np.clip(lv[m], 0, len(ramp) - 1).astype(int)
            cols = np.array([[LV[c] for c in ramp[k]] for k in range(len(ramp))], np.uint8)
            out[m] = cols[idx]
        return out


BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0


def lightmap(base=0.0):
    return np.full((H, W), base, np.float32)

def add_pool(L, cx, cy, rx, ry, amt):
    yy, xx = np.mgrid[0:H, 0:W]
    d = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
    L += amt * np.clip(1 - d, 0, 1) ** 0.8

def vgrad(L, y0, y1, a, b):
    for y in range(max(0, y0), min(H, y1)):
        L[y] += a + (b - a) * (y - y0) / max(1, y1 - y0)


# ================================================================== palette (rampe, livelli 0-7 per canale)
RAMPS = {
    "black":  [C(0, 0, 0), C(0, 0, 1), C(1, 1, 1)],
    "brick":  [C(1, 0, 0), C(2, 1, 1), C(3, 1, 1), C(4, 2, 1), C(5, 2, 1), C(6, 3, 2), C(7, 4, 3), C(7, 6, 5)],
    "stone":  [C(0, 0, 1), C(1, 1, 2), C(2, 2, 3), C(3, 3, 4), C(4, 4, 5), C(5, 5, 6), C(6, 6, 7), C(7, 7, 7)],
    "warm":   [C(1, 0, 0), C(3, 1, 0), C(5, 2, 0), C(6, 4, 1), C(7, 5, 2), C(7, 6, 4), C(7, 7, 6)],
    "wood":   [C(1, 0, 0), C(2, 1, 0), C(3, 2, 1), C(4, 2, 1), C(5, 3, 2), C(6, 4, 2), C(7, 6, 4)],
    "teal":   [C(0, 0, 1), C(0, 1, 2), C(1, 2, 3), C(1, 3, 4), C(2, 4, 5), C(3, 5, 6), C(5, 7, 7)],
    "pink":   [C(1, 0, 1), C(3, 0, 2), C(5, 1, 4), C(7, 2, 5), C(7, 5, 7), C(7, 7, 7)],
    "red":    [C(1, 0, 0), C(3, 0, 0), C(5, 1, 0), C(6, 1, 1), C(7, 3, 2), C(7, 5, 4)],
    "cream":  [C(1, 1, 1), C(3, 2, 2), C(5, 4, 3), C(6, 5, 4), C(7, 6, 5), C(7, 7, 6)],
    "green":  [C(0, 1, 0), C(0, 2, 1), C(1, 3, 1), C(2, 4, 2), C(3, 5, 3), C(5, 6, 4)],
    "blue":   [C(0, 0, 1), C(0, 1, 3), C(1, 2, 4), C(1, 3, 5), C(2, 4, 6), C(4, 6, 7)],
    "yellow": [C(2, 1, 0), C(4, 3, 0), C(6, 5, 0), C(7, 6, 1), C(7, 7, 4)],
    "nsky":   [C(0, 0, 0), C(0, 0, 1), C(0, 0, 2), C(1, 1, 3), C(2, 1, 4), C(3, 2, 5), C(5, 3, 5), C(7, 5, 6)],
    "dusk":   [C(1, 0, 2), C(2, 0, 3), C(4, 1, 4), C(6, 2, 4), C(7, 3, 3), C(7, 5, 2), C(7, 6, 3), C(7, 7, 5)],
    "sea":    [C(0, 0, 1), C(0, 1, 2), C(0, 1, 3), C(1, 2, 4), C(2, 3, 5), C(4, 5, 6), C(7, 7, 7)],
    "rust":   [C(1, 0, 0), C(2, 1, 0), C(4, 1, 0), C(5, 2, 0), C(6, 3, 1), C(7, 5, 2)],
}


def floor_tiles(cv, y0, y1, ramp, base, tw=24, vanish=(160, -400), seam=1.6):
    """pavimento a lastre in prospettiva: righe orizzontali che si allargano verso il basso,
    giunti che convergono verso un punto di fuga sopra lo schermo"""
    vx, vy = vanish
    cv.rect(0, y0, W, y1, ramp, base)
    y, hgt = y0, 5
    rows = []
    while y < y1:
        rows.append(y); y += hgt; hgt += 2
    for r in rows:
        cv.hline(0, W, r, ramp, base - seam)
        cv.hline(0, W, r + 1, ramp, base + 0.8)
    for X in range(-200, W + 200, tw):
        for yy in range(y0, y1):
            t = (yy - vy) / (y0 - vy)
            x = int(round(vx + (X - vx) * t))
            cv.px(x, yy, ramp, base - seam)
            cv.px(x + 1, yy, ramp, base + 0.6)
    for _ in range(60):                                       # macchie e crepe
        x, yy = int(cv.rng.integers(0, W)), int(cv.rng.integers(y0 + 2, y1))
        cv.px(x, yy, ramp, base - 0.8)


def asphalt(cv, y0, y1, ramp, base, lines=None):
    cv.rect(0, y0, W, y1, ramp, base)
    for _ in range(900):
        x, y = int(cv.rng.integers(0, W)), int(cv.rng.integers(y0, y1))
        cv.px(x, y, ramp, base + cv.rng.choice([-0.8, 0.8]))
    if lines:
        ly, lr = lines
        for x in range(4, W, 48):
            cv.rect(x, ly, x + 26, ly + 3, lr, 3.6)
            cv.hline(x, x + 26, ly, lr, 4.4)


def curb(cv, y, ramp, h=6):
    cv.rect(0, y, W, y + h, ramp, 2.2)
    cv.hline(0, W, y, ramp, 4.6)
    cv.hline(0, W, y + 1, ramp, 3.6)
    cv.hline(0, W, y + h - 1, ramp, 0.4)
    for x in range(0, W, 32):
        cv.vline(x, y + 1, y + h - 1, ramp, 1.0)


def lamp(cv, x, top, foot, ramp="black", head="warm"):
    cv.cyl(x - 2, x + 2, top, foot, "stone", 1.4)
    cv.rect(x - 4, foot - 5, x + 4, foot, "stone", 1.2)
    cv.hline(x - 4, x + 4, foot - 5, "stone", 3)
    cv.rect(x - 2, top - 2, x + 14, top, "stone", 1.5)
    cv.rect(x + 8, top, x + 18, top + 3, "stone", 1.0)
    cv.rect(x + 9, top + 3, x + 17, top + 5, head, 6.0, lit=0)
    for k, w in ((5, 6), (6, 9), (7, 12)):
        cv.hline(x + 13 - w // 2, x + 13 + w // 2 + 1, top + k, head, 3.0 - k * 0.2, lit=0)


def pipe(cv, x, y0, y1):
    cv.cyl(x, x + 5, y0, y1, "stone", 2.0)
    for y in range(y0 + 10, y1, 28):
        cv.rect(x - 1, y, x + 6, y + 2, "stone", 3.5); cv.hline(x - 1, x + 6, y + 2, "stone", 0.5)


def fire_escape(cv, x0, x1, y):
    for yy in (y, y + 2):
        cv.hline(x0, x1, yy, "black", 2)
    cv.hline(x0, x1, y - 12, "black", 2)
    for x in range(x0, x1, 4):
        cv.vline(x, y - 12, y, "black", 1.5)
    for k in range(14):
        cv.px(x1 - 8 - k, y + 3 + k, "black", 2); cv.px(x1 - 7 - k, y + 3 + k, "black", 2)


def stars(cv, y0, y1, n=40):
    for _ in range(n):
        x, y = int(cv.rng.integers(0, W)), int(cv.rng.integers(y0, y1))
        cv.px(x, y, "nsky", 6 if cv.rng.random() < 0.3 else 5, lit=0)


BAR = ["#### ### ####", "#  # # # #  #", "#### ### ####", "#  # # # # # ", "#### # # #  #"]
BAR = ["###  ###  ### ", "#  # #  # #  #", "###  #### ### ", "#  # #  # # # ", "###  #  # #  #"]
FISH = ["#### # #### #  #", "#    # #    #  #", "###  # #### ####", "#    #    # #  #", "#    # #### #  #"]
HOTEL = ["#  #  ##  ### ### #  ", "#  # #  #  #  #   #  ", "#### #  #  #  ##  #  ", "#  # #  #  #  #   #  ", "#  #  ##   #  ### ###"]


# ================================================================== scena A: porto di notte
def scene_a():
    cv = Canvas(list(RAMPS), seed=3)
    for y in range(0, 124):                                   # cielo notturno a bande
        cv.rect(0, y, W, y + 1, "nsky", 1.2 + 2.6 * (y / 124) ** 1.3, lit=0)
    stars(cv, 26, 60)
    cv.disc(58, 20, 9, "cream", 5.4, lit=0, shade=-0.6)
    # skyline lontano con gru
    for x0, w, h in [(0, 30, 50), (28, 22, 64), (180, 26, 58), (204, 34, 46)]:
        cv.rect(x0, 124 - h, x0 + w, 124, "nsky", 1.3, lit=0)
        for wy in range(124 - h + 4, 120, 6):
            for wx in range(x0 + 3, x0 + w - 3, 5):
                if cv.rng.random() < 0.25: cv.px(wx, wy, "warm", 4.5, lit=0)
    for k in range(40):                                       # gru
        cv.px(240 + k, 40 + k // 6, "nsky", 2.0, lit=0)
    cv.rect(246, 44, 249, 124, "nsky", 2.0, lit=0)
    # edificio 1: bar in mattoni (0-150)
    cv.bricks(0, 34, 150, 124, "brick", base=3.0)
    cv.rect(0, 34, 150, 38, "stone", 2.0); cv.hline(0, 150, 34, "stone", 4.5); cv.hline(0, 150, 37, "stone", 0.5)
    fire_escape(cv, 10, 70, 56)
    for wx in (90, 118):
        cv.window(wx, 38, wx + 18, 58, "stone", "warm", blinds=True)
    cv.rect(0, 74, 150, 79, "stone", 2.4); cv.hline(0, 150, 74, "stone", 4.5); cv.hline(0, 150, 78, "stone", 0.5)
    cv.awning(4, 80, 92, 92, "red", "cream")
    cv.rect(6, 96, 88, 124, "black", 1)
    cv.window(10, 98, 84, 118, "wood", "warm", blinds=False, bars=1)
    for bx in (20, 32, 60):                                   # bottiglie in vetrina
        cv.rect(bx, 110, bx + 3, 118, "green", 3, lit=0); cv.px(bx + 1, 108, "green", 3, lit=0)
    cv.box(100, 88, 126, 124, "wood", 2.4, out=0, hl=3.6, sh=1.2)          # porta
    cv.rect(104, 92, 122, 104, "warm", 3.6, lit=0)
    cv.px(121, 108, "yellow", 4)
    cv.neon(98, 64, BAR, "pink")
    pipe(cv, 140, 30, 124)
    # vicolo
    cv.rect(150, 26, 166, 124, "black", 1.0)
    cv.rect(150, 100, 166, 124, "stone", 0.6)
    # edificio 2: pescheria con saracinesca (166-320)
    cv.rect(166, 14, 320, 124, "teal", 2.3)
    for y in range(14, 124, 6):
        cv.hline(166, 320, y, "teal", 1.4); cv.hline(166, 320, y + 1, "teal", 3.0)
    cv.rect(166, 14, 320, 18, "stone", 2.0); cv.hline(166, 320, 17, "stone", 4.0)
    cv.vline(166, 14, 124, "black", 0)
    for wx in (182, 222, 262, 300):
        cv.window(wx, 28, wx + 14, 50, "stone", "warm" if wx in (222, 300) else "blue",
                  lit_room=wx in (222, 300), blinds=wx == 222)
    cv.rect(170, 68, 316, 80, "stone", 1.0)
    cv.neon(178, 70, FISH, "teal")
    cv.neon(250, 70, BAR[:0] or ["#  #", "####", "#  #"], "yellow") if False else None
    cv.shutter(178, 86, 238, 124, "stone", base=3.2)
    cv.shutter(254, 86, 310, 124, "stone", base=2.6)
    for k in range(6):                                         # graffiti
        cv.rect(260 + k * 7, 104 + (k % 2) * 3, 265 + k * 7, 110 + (k % 2) * 3, "pink", 2.5)
    # marciapiede, cordolo, strada
    floor_tiles(cv, 124, 168, "stone", 3.0)
    curb(cv, 168, "stone")
    asphalt(cv, 174, 224, "stone", 2.0, lines=(200, "yellow"))
    lamp(cv, 160, 62, 160)
    # oggetti
    cv.cyl(52, 66, 140, 162, "teal", 2.0)                     # bidone
    cv.rect(50, 136, 68, 141, "teal", 2.6); cv.hline(50, 68, 136, "teal", 4.2); cv.hline(50, 68, 140, "teal", 0.4)
    for bx, by in ((290, 142), (300, 148)):                   # casse di pesce
        cv.box(bx, by, bx + 18, by + 12, "wood", 3.0, out=0, hl=4.2, sh=1.6)
        cv.hline(bx, bx + 18, by + 5, "wood", 1.4)
    # luce: lampione, vetrine, neon
    L = lightmap(-1.0)
    vgrad(L, 0, 124, 0.0, 0.8)
    G = lightmap(0.0)
    add_pool(G, 172, 150, 80, 26, 2.0)                        # lampione: solo a terra
    add_pool(G, 47, 130, 56, 14, 1.4)                         # vetrina del bar
    G[:124] = 0
    L += G
    add_pool(L, 172, 62, 18, 10, 1.0)                         # testa del lampione
    return cv.render(L, RAMPS)


# ================================================================== scena B: quartiere al tramonto
def scene_b():
    cv = Canvas(list(RAMPS), seed=5)
    for y in range(0, 110):
        cv.rect(0, y, W, y + 1, "dusk", 0.4 + 6.4 * (y / 110) ** 1.4, lit=0)
    # sole basso e nuvole
    cv.disc(250, 100, 22, "yellow", 4.2, lit=0)
    for cx, cy, cw in ((40, 30, 70), (150, 46, 90), (260, 24, 60), (210, 64, 80)):
        for k in range(cw):
            hh = int(3 + 3 * math.sin(k / cw * math.pi))
            cv.rect(cx + k, cy - hh, cx + k + 1, cy + 2, "dusk", 3.6, lit=0)
            cv.px(cx + k, cy - hh, "dusk", 5.6, lit=0)
            cv.px(cx + k, cy + 2, "dusk", 2.2, lit=0)
    # sagome lontane
    for x0, w, h in [(0, 40, 40), (40, 24, 56), (110, 50, 34), (200, 28, 48), (290, 30, 60)]:
        cv.rect(x0, 110 - h, x0 + w, 110, "dusk", 1.2, lit=0)
    cv.rect(0, 108, W, 124, "dusk", 1.0, lit=0)
    # edifici: negozio di dischi in crema, palazzina in mattoni con hotel
    cv.rect(0, 40, 130, 124, "cream", 3.4)
    for y in range(40, 124, 8):
        cv.hline(0, 130, y, "cream", 2.4)
    cv.rect(0, 36, 134, 42, "cream", 2.0); cv.hline(0, 134, 36, "cream", 5.0); cv.hline(0, 134, 41, "cream", 1.0)
    for wx in (12, 52, 92):
        cv.window(wx, 50, wx + 22, 70, "wood", "blue", lit_room=False)
    cv.awning(4, 80, 126, 90, "green", "cream", sw=10)
    cv.rect(8, 94, 122, 124, "wood", 1.4)
    cv.window(14, 96, 66, 118, "wood", "warm", blinds=False)
    for k in range(5):                                         # dischi in vetrina
        cv.disc(22 + k * 10, 110, 4, "black", 1.5, lit=0); cv.px(22 + k * 10, 110, "red", 4, lit=0)
    cv.box(80, 92, 104, 124, "wood", 2.8, out=0, hl=4.4, sh=1.4)
    cv.rect(84, 96, 100, 108, "blue", 2, lit=0)
    pipe(cv, 126, 42, 124)
    cv.bricks(134, 0, 320, 124, "brick", base=3.4)
    for wx in (148, 196, 244, 290):
        for wy in (8, 44):
            cv.window(wx, wy, wx + 18, wy + 22, "stone", "warm" if (wx + wy) % 3 else "blue",
                      lit_room=(wx + wy) % 3 != 0, blinds=True)
    cv.rect(134, 76, 320, 82, "stone", 3); cv.hline(134, 320, 76, "stone", 5); cv.hline(134, 320, 81, "stone", 0.5)
    cv.neon(170, 66, HOTEL, "yellow")
    cv.box(146, 88, 180, 124, "wood", 2.2, out=0, hl=3.6, sh=1.0)
    cv.rect(150, 92, 176, 112, "warm", 3.6, lit=0)
    cv.awning(140, 84, 186, 90, "red", "red", sw=46)
    cv.shutter(200, 92, 300, 124, "teal", base=2.8)
    fire_escape(cv, 240, 316, 40)
    # suolo
    floor_tiles(cv, 124, 170, "cream", 3.2, tw=20)
    curb(cv, 170, "stone")
    asphalt(cv, 176, 224, "stone", 1.6, lines=(202, "cream"))
    lamp(cv, 188, 60, 162)
    # idrante, panchina, cassette
    cv.cyl(40, 50, 146, 162, "red", 2.4); cv.rect(38, 150, 52, 153, "red", 3.0); cv.disc(45, 145, 5, "red", 3, shade=-1)
    cv.rect(236, 148, 282, 152, "wood", 4); cv.hline(236, 282, 148, "wood", 6); cv.hline(236, 282, 151, "wood", 1)
    for lx in (240, 276): cv.rect(lx, 152, lx + 3, 162, "black", 1.5)
    L = lightmap(0.0)
    vgrad(L, 0, 124, 0.6, -0.4)                                # luce calda dall'alto (tramonto)
    for x in range(W):                                         # luce radente da destra
        L[:, x] += 0.5 * (x / W)
    add_pool(L, 200, 150, 60, 22, 1.2)
    return cv.render(L, RAMPS)


# ================================================================== scena C: cantiere navale
def container(cv, x0, y0, x1, y1, ramp, base=3.0):
    cv.rect(x0, y0, x1, y1, ramp, base)
    for x in range(x0 + 2, x1 - 2, 4):
        cv.vline(x, y0 + 3, y1 - 3, ramp, base + 1.2)
        cv.vline(x + 1, y0 + 3, y1 - 3, ramp, base + 0.4)
        cv.vline(x + 3, y0 + 3, y1 - 3, ramp, base - 1.2)
    cv.box(x0, y0, x1, y0 + 4, ramp, base + 0.6, out=0, hl=base + 2)
    cv.box(x0, y1 - 4, x1, y1, ramp, base - 0.4, out=0, hl=base + 1)
    cv.vline(x0, y0, y1, ramp, 0); cv.vline(x1 - 1, y0, y1, ramp, 0)
    for k in range(8):                                         # ruggine
        x, y = int(cv.rng.integers(x0 + 3, x1 - 3)), int(cv.rng.integers(y0 + 5, y1 - 5))
        cv.rect(x, y, x + 2, y + 3, "rust", 2.5)


def scene_c():
    cv = Canvas(list(RAMPS), seed=9)
    for y in range(0, 96):
        cv.rect(0, y, W, y + 1, "dusk", 0.3 + 5.8 * (y / 96) ** 1.6, lit=0)
    stars(cv, 0, 24, 18)
    # mare
    for y in range(96, 112):
        cv.rect(0, y, W, y + 1, "sea", 2.4 + (y - 96) / 16, lit=0)
    for _ in range(70):
        x, y = int(cv.rng.integers(0, W)), int(cv.rng.integers(97, 111))
        cv.hline(x, x + int(cv.rng.integers(3, 9)), y, "sea", 5, lit=0)
    # gru a portale sullo sfondo
    for gx in (30, 210):
        cv.rect(gx, 20, gx + 4, 96, "rust", 1.5, lit=0); cv.rect(gx + 40, 20, gx + 44, 96, "rust", 1.5, lit=0)
        cv.rect(gx - 30, 16, gx + 90, 22, "rust", 1.8, lit=0)
        for k in range(0, 40, 6):
            for j in range(6):
                cv.px(gx + 4 + k + j, 30 + j * 2, "rust", 1.2, lit=0)
        cv.rect(gx + 14, 22, gx + 28, 32, "rust", 2.2, lit=0)
        cv.vline(gx + 21, 32, 60, "black", 1)
    # magazzino in lamiera
    cv.rect(0, 40, 110, 124, "teal", 2.6)
    for x in range(0, 110, 6):
        cv.vline(x, 40, 124, "teal", 3.8); cv.vline(x + 1, 40, 124, "teal", 3.0); cv.vline(x + 4, 40, 124, "teal", 1.6)
    for k in range(110):
        cv.px(k, 40 - (k % 55) // 6, "teal", 4.6)
        for y in range(40 - (k % 55) // 6, 40): cv.px(k, y, "teal", 3.2)
    cv.shutter(16, 74, 74, 124, "stone", base=2.6)
    cv.rect(82, 56, 104, 64, "yellow", 4.2, lit=0); cv.hline(82, 104, 56, "black", 0); cv.hline(82, 104, 63, "black", 0)
    for k in range(0, 22, 4):
        cv.rect(82 + k, 57, 84 + k, 63, "black", 0.5)
    # pila di container
    container(cv, 110, 52, 210, 88, "red")
    container(cv, 110, 88, 210, 124, "blue")
    container(cv, 150, 16, 250, 52, "green")
    container(cv, 210, 70, 312, 124, "red", base=2.4)
    cv.rect(230, 84, 292, 96, "cream", 4.2); cv.hline(230, 292, 84, "cream", 5.4); cv.hline(230, 292, 95, "cream", 1.5)
    for k, ch in enumerate([2, 5, 3, 4, 6, 1, 3]):
        cv.rect(236 + k * 8, 87, 241 + k * 8, 93, "red", 1.5)
    # pavimento in cemento con strisce gialle
    floor_tiles(cv, 124, 224, "stone", 2.6, tw=40, seam=1.0)
    for y in range(126, 224):
        t = (y + 400) / (124 + 400)
        x = int(160 + (60 - 160) * t)
        cv.rect(x - 2, y, x + 3, y + 1, "yellow", 3.6)
    cv.rect(0, 186, W, 190, "yellow", 3.4); cv.hline(0, W, 186, "yellow", 4.4)
    for x in range(0, W, 16):
        cv.rect(x, 186, x + 8, 190, "black", 1.0)
    for cx, cy in ((80, 160), (250, 205), (200, 150)):         # macchie d'olio
        for yy in range(-4, 5):
            hw = int(14 * math.sqrt(max(0, 1 - (yy / 4.5) ** 2)))
            cv.hline(cx - hw, cx + hw, cy + yy, "stone", 1.6)
        cv.hline(cx - 6, cx + 2, cy - 2, "stone", 3.0)
    # bitta, fusti
    for bx in (20, 296):
        cv.cyl(bx, bx + 10, 136, 150, "stone", 1.6); cv.rect(bx - 2, 134, bx + 12, 138, "stone", 2.8)
    for bx in (122, 136):
        cv.cyl(bx, bx + 13, 130, 150, "blue" if bx == 122 else "rust", 2.4)
        cv.hline(bx, bx + 13, 136, "black", 1); cv.hline(bx, bx + 13, 144, "black", 1)
        cv.rect(bx, 128, bx + 13, 131, "stone", 3.5)
    L = lightmap(-0.2)
    vgrad(L, 0, 124, 0.4, -0.3)
    for x in range(W): L[:, x] += 0.6 * (1 - x / W)            # luce del tramonto da sinistra
    add_pool(L, 92, 60, 40, 30, 0.8)
    return cv.render(L, RAMPS)


def with_sprites(img):
    """aggiunge eroe e nemico per la scala"""
    base = Image.fromarray(img).convert("RGBA")
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "res", "gfx")
    for name, fx, x, feet in (("hero", 0, 96, 190), ("thug", 0, 214, 176)):
        sp = Image.open(os.path.join(root, name + ".png"))
        fw, fh = 80, 96
        fr = sp.crop((fx * fw, 0, fx * fw + fw, fh))
        a = np.array(fr)
        rgb = np.array(fr.convert("RGB"))
        rgba = np.dstack([rgb, (a != 0).astype(np.uint8) * 255])
        im = Image.fromarray(rgba, "RGBA")
        if name == "thug": im = im.transpose(Image.FLIP_LEFT_RIGHT)
        sh = Image.new("RGBA", (30, 6), (0, 0, 0, 0))
        sa = np.zeros((6, 30, 4), np.uint8)
        yy, xx = np.mgrid[0:6, 0:30]
        sa[((xx - 14.5) / 15) ** 2 + ((yy - 2.5) / 3) ** 2 <= 1] = (20, 20, 40, 150)
        base.alpha_composite(Image.fromarray(sa, "RGBA"), (x - 15, feet - 4))
        base.alpha_composite(im, (x - fw // 2, feet - fh + 2))
    return np.array(base.convert("RGB"))


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    for name, fn in (("A_porto_notte", scene_a), ("B_quartiere_tramonto", scene_b), ("C_cantiere_navale", scene_c)):
        img = fn()
        ncol = len(np.unique(img.reshape(-1, 3), axis=0))
        Image.fromarray(img).save(os.path.join(out, name + "_raw.png"))
        big = Image.fromarray(with_sprites(img)).resize((W * 3, H * 3), Image.NEAREST)
        big.save(os.path.join(out, name + ".png"))
        print(name, "colori:", ncol)
