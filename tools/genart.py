#!/usr/bin/env python3
"""Genera tutta la grafica (originale) del gioco come PNG indicizzati a 16 colori per rescomp.

Personaggi: disegnati da pose (scheletro) con ombreggiatura e contorno.
Livello: costruito a tile 8x8 ripetuti, per stare nei limiti di VRAM del Mega Drive.
Uso: python3 tools/genart.py  (scrive in res/gfx/)
"""
import os, random
from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(__file__), "..", "res", "gfx")
os.makedirs(OUT, exist_ok=True)

def C(r, g, b):  # colore Mega Drive (3 bit per canale)
    return (r * 36, g * 36, b * 36)

def save(img, pal, name):
    flat = []
    for c in pal: flat += list(c)
    flat += [0] * (768 - len(flat))
    img.putpalette(flat)
    img.save(os.path.join(OUT, name), transparency=0)

# --------------------------------------------------------------------------- palette
PAL_PLAYER = [C(7,0,7), C(1,0,1), C(4,2,1), C(6,4,2), C(7,5,4), C(1,1,2), C(2,2,3),
              C(3,0,0), C(5,1,0), C(7,2,1), C(1,1,3), C(2,2,5), C(3,4,6), C(7,7,7), C(2,1,1), C(7,6,1)]
# deve coincidere con PAL_ENEMY di blender_chars.py
PAL_ENEMY = [C(7,0,7), C(1,0,1), C(3,2,1), C(5,3,2), C(6,5,3), C(0,2,1), C(1,4,2), C(3,6,3),
             C(2,0,3), C(4,1,4), C(6,3,6), C(1,1,2), C(3,3,4), C(7,3,0), C(3,1,0), C(7,7,6)]
PAL_LEVEL = [C(7,0,7), C(0,0,1), C(1,1,2), C(2,2,3), C(3,3,4), C(5,5,5), C(2,0,0), C(4,1,1),
             C(0,1,3), C(1,2,5), C(7,5,0), C(3,1,0), C(5,3,1), C(0,3,2), C(7,7,4), C(7,7,7)]
PAL_SKY = [C(7,0,7), C(0,0,1), C(0,0,2), C(1,0,2), C(2,1,3), C(4,1,3), C(1,1,3), C(0,1,2),
           C(7,6,2), C(7,7,6), C(0,1,3), C(1,2,4), C(3,4,6), C(5,3,5), C(6,5,6), C(1,0,1)]

# --------------------------------------------------------------------------- personaggi
SKIN_P, HAIR_P, RED, JEANS, WHITE_P, SHOE_P, GOLD = (2,3,4), (5,5,6), (7,8,9), (10,11,12), 13, 14, 15
SKIN_E, GREEN, PURPLE, GREY, ORANGE, BROWN, WHITE_E, RED_E = (2,3,4), (5,6,6), (7,8,8), (9,10,10), 11, (12,13,13), 14, 15

HERO = dict(skin=SKIN_P, top=RED, sleeves="long", pants=JEANS, shoes=SHOE_P, hair=HAIR_P,
            hairstyle="short", band=GOLD, inner=WHITE_P, out=1)
THUG = dict(skin=SKIN_E, top=GREEN, sleeves="none", pants=GREY, shoes=1, hair=(11, 11, 11),
            hairstyle="mohawk", band=None, inner=None, out=1)
BRUTE = dict(skin=SKIN_E, top=PURPLE, sleeves="short", pants=(1, 9, 9), shoes=12, hair=(1, 1, 9),
             hairstyle="short", band=None, inner=None, out=1)
BOSS = dict(skin=SKIN_E, top=BROWN, sleeves="none", pants=(1, 9, 10), shoes=1, hair=None,
            hairstyle="bald", band=RED_E, inner=None, out=1, beard=(12, 12, 12), vest=True)

# Pose: x in avanti (verso destra), y verso l'alto negativo, origine = piedi.
BASE = dict(head=(1, -50), neck=(0, -43), hip=(0, -26),
            sb=(-3, -41), eb=(-5, -33), hb=(3, -40),
            sf=(3, -41), ef=(6, -33), hf=(10, -40),
            kb=(-3, -14), fb=(-5, 0), kf=(4, -14), ff=(6, 0))

def P(**kw):
    p = dict(BASE); p.update(kw); return p

def shift(p, dx=0, dy=0, keys=("head", "neck", "sb", "eb", "hb", "sf", "ef", "hf")):
    q = dict(p)
    for k in keys:
        q[k] = (q[k][0] + dx, q[k][1] + dy)
    return q

def walk(i):
    legs = [dict(kf=(6, -13), ff=(10, 0), kb=(-4, -13), fb=(-8, 0)),
            dict(kf=(2, -15), ff=(1, -1), kb=(-1, -14), fb=(-3, -4)),
            dict(kf=(-3, -13), ff=(-7, 0), kb=(4, -13), fb=(8, 0)),
            dict(kf=(1, -14), ff=(-2, -4), kb=(0, -15), fb=(1, -1))][i]
    p = P(**legs)
    if i in (1, 3):
        p = shift(p, 0, -1, keys=("head", "neck", "sb", "eb", "hb", "sf", "ef", "hf", "hip"))
    sw = [-1, 0, 1, 0][i]
    p["hf"] = (p["hf"][0] + sw, p["hf"][1]); p["hb"] = (p["hb"][0] - sw, p["hb"][1])
    return p

ANIMS = [
    # 0 IDLE
    [P(), shift(P(), 0, 1)],
    # 1 WALK
    [walk(i) for i in range(4)],
    # 2 JAB
    [P(ef=(3, -32), hf=(6, -38)),
     P(head=(3, -50), neck=(2, -43), sf=(5, -41), ef=(13, -41), hf=(21, -41))],
    # 3 CROSS
    [P(head=(0, -50), hb=(-2, -38), eb=(-6, -32)),
     P(head=(4, -49), neck=(2, -42), hip=(1, -26), sb=(1, -41), eb=(11, -41), hb=(20, -42),
       sf=(4, -41), ef=(6, -34), hf=(8, -41), kf=(6, -14), ff=(9, 0))],
    # 4 KICK
    [P(head=(-1, -50), neck=(-1, -43), kf=(9, -22), ff=(8, -10), kb=(-2, -13), fb=(-3, 0)),
     P(head=(-4, -49), neck=(-3, -42), hip=(-1, -26), kf=(10, -25), ff=(22, -26), kb=(-2, -13), fb=(-3, 0),
       sb=(-6, -40), eb=(-11, -36), hb=(-15, -40), sf=(0, -41), ef=(4, -34), hf=(8, -38))],
    # 5 HURT
    [P(head=(-5, -48), neck=(-3, -42), hip=(-1, -26), sb=(-6, -40), eb=(-11, -35), hb=(-14, -40),
       sf=(0, -40), ef=(5, -32), hf=(9, -28), kf=(4, -14), ff=(7, 0), kb=(-4, -13), fb=(-6, 0))],
    # 6 FALL: in volo, a terra, rialzata
    [P(head=(-14, -36), neck=(-10, -33), hip=(2, -24), sb=(-11, -33), eb=(-16, -40), hb=(-20, -44),
       sf=(-9, -33), ef=(-6, -42), hf=(-2, -46), kf=(10, -28), ff=(17, -22), kb=(8, -20), fb=(15, -12)),
     P(head=(-15, -6), neck=(-10, -5), hip=(4, -4), sb=(-8, -5), eb=(-3, -3), hb=(2, -2),
       sf=(-8, -5), ef=(-4, -6), hf=(1, -6), kf=(12, -10), ff=(19, -2), kb=(12, -7), fb=(20, -1)),
     P(head=(3, -33), neck=(2, -27), hip=(-2, -14), sb=(0, -26), eb=(2, -19), hb=(6, -15),
       sf=(3, -26), ef=(6, -19), hf=(9, -16), kf=(7, -14), ff=(8, 0), kb=(-7, -5), fb=(-13, 0))],
    # 7 JUMP
    [P(hip=(0, -28), kf=(7, -22), ff=(3, -13), kb=(1, -20), fb=(-4, -12), hf=(9, -42), hb=(2, -43))],
    # 8 JUMPKICK
    [P(head=(-3, -50), neck=(-2, -43), hip=(0, -28), kf=(9, -24), ff=(21, -16), kb=(1, -21), fb=(-5, -15),
       sb=(-5, -41), eb=(-10, -37), hb=(-14, -41), hf=(8, -38))],
    # 9 SPECIAL (pugno rotante)
    [P(head=(0, -50), sf=(4, -41), ef=(12, -42), hf=(20, -42), sb=(-4, -41), eb=(-12, -42), hb=(-20, -42)),
     P(head=(-1, -50), sf=(4, -41), ef=(11, -38), hf=(18, -35), sb=(-4, -41), eb=(-11, -46), hb=(-18, -48))],
]

def render(pose, cos, fw, fh, scale=1.0, bulk=1.0):
    ax, ay = fw // 2, fh - 2
    def pt(k):
        x, y = pose[k]
        return (ax + x * scale, ay + y * scale)
    W = lambda w: max(2, w * scale * bulk)
    canvas = Image.new("P", (fw, fh), 0)
    cpx = canvas.load()

    def mask():
        return Image.new("L", (fw, fh), 0)

    def limb(m, a, b, w):
        d = ImageDraw.Draw(m)
        d.line([a, b], fill=255, width=int(round(w)))
        for (x, y) in (a, b):
            r = w / 2 - 0.5
            d.ellipse([x - r, y - r, x + r, y + r], fill=255)

    def blit(m, shades, inner_line=False):
        mp = m.load()
        dk, md, lt = shades
        inside = lambda x, y: 0 <= x < fw and 0 <= y < fh and mp[x, y] > 127
        for y in range(fh):
            for x in range(fw):
                if not inside(x, y): continue
                if inner_line and any(not inside(x + dx, y + dy) and 0 <= x + dx < fw and 0 <= y + dy < fh
                                      and cpx[x + dx, y + dy] not in (0, cos["out"])
                                      for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    cpx[x, y] = cos["out"]; continue
                if not inside(x, y - 1) or not inside(x - 1, y - 1):
                    cpx[x, y] = lt
                elif not inside(x, y + 1) or not inside(x + 1, y):
                    cpx[x, y] = dk
                else:
                    cpx[x, y] = md

    def darker(sh):
        return (sh[0], sh[0], sh[1])

    skin, top, pants = cos["skin"], cos["top"], cos["pants"]
    shoe = (cos["shoes"],) * 3
    arm_w, fore_w, thigh_w, shin_w = 5, 4, 6, 5

    def arm(side, back):
        s, e, h = pt("s" + side), pt("e" + side), pt("h" + side)
        up = top if cos["sleeves"] in ("long", "short") else skin
        lo = top if cos["sleeves"] == "long" else skin
        if back: up, lo = darker(up), darker(lo)
        m = mask(); limb(m, s, e, W(arm_w)); blit(m, up, inner_line=not back)
        m = mask(); limb(m, e, h, W(fore_w)); blit(m, lo, inner_line=not back)
        m = mask(); r = W(3.4) / 2
        ImageDraw.Draw(m).ellipse([h[0] - r, h[1] - r, h[0] + r, h[1] + r], fill=255)
        blit(m, darker(skin) if back else skin, inner_line=not back)

    def leg(side, back):
        hp = pt("hip"); hp = (hp[0] + (2 if side == "f" else -2) * scale, hp[1])
        k, f = pt("k" + side), pt("f" + side)
        pc = darker(pants) if back else pants
        m = mask(); limb(m, hp, k, W(thigh_w)); limb(m, k, f, W(shin_w)); blit(m, pc, inner_line=not back)
        m = mask(); d = ImageDraw.Draw(m)
        fx, fy = f
        d.rectangle([fx - 2 * scale, fy - 2 * scale, fx + 4 * scale, fy + 1 * scale], fill=255)
        blit(m, shoe, inner_line=not back)

    def torso():
        n, h = pt("neck"), pt("hip")
        m = mask(); d = ImageDraw.Draw(m)
        sw, hw = 6.5 * scale * bulk, 5 * scale * bulk
        d.polygon([(n[0] - sw, n[1] + 2), (n[0] + sw, n[1] + 2), (h[0] + hw, h[1] + 2), (h[0] - hw, h[1] + 2)], fill=255)
        limb(m, (n[0], n[1] + 3), (h[0], h[1]), W(10))
        blit(m, top)
        if cos.get("inner") is not None:  # maglietta sotto la giacca
            m2 = mask(); d2 = ImageDraw.Draw(m2)
            d2.line([(n[0] + 2 * scale, n[1] + 3), (h[0] + 2 * scale, h[1] - 2)], fill=255, width=int(max(2, 3 * scale)))
            m2p = m2.load(); mp = m.load()
            for y in range(fh):
                for x in range(fw):
                    if m2p[x, y] > 127 and mp[x, y] > 127: cpx[x, y] = cos["inner"]
        if cos.get("vest"):  # petto nudo sotto il gilet
            mp = m.load()
            for y in range(fh):
                for x in range(fw):
                    if mp[x, y] > 127 and abs(x - (n[0] + (h[0] - n[0]) * ((y - n[1]) / max(1, h[1] - n[1])) + 2 * scale)) < 2.2 * scale \
                            and n[1] + 4 < y < h[1] - 2:
                        cpx[x, y] = skin[1]
        # cintura
        m3 = mask(); ImageDraw.Draw(m3).rectangle([h[0] - hw, h[1] - 1, h[0] + hw, h[1] + 1], fill=255)
        blit(m3, (1, 1, 1) if cos.get("band") is None else (1, cos["band"] if isinstance(cos["band"], int) else 1, 1))

    def head():
        c = pt("head"); r = 6 * scale
        m = mask(); d = ImageDraw.Draw(m)
        d.ellipse([c[0] - r + 0.5, c[1] - r, c[0] + r - 0.5, c[1] + r], fill=255)
        n = pt("neck"); limb(m, (c[0] - 1, c[1] + 3), n, W(4))
        blit(m, skin, inner_line=True)
        hair = cos.get("hair")
        if cos["hairstyle"] == "short":
            m = mask(); d = ImageDraw.Draw(m)
            d.chord([c[0] - r - 0.5, c[1] - r - 1.5, c[0] + r + 0.5, c[1] + r * 0.2], 180, 360, fill=255)
            d.rectangle([c[0] - r - 0.5, c[1] - 2 * scale, c[0] - 1 * scale, c[1] + 2 * scale], fill=255)
            blit(m, hair)
        elif cos["hairstyle"] == "mohawk":
            m = mask(); d = ImageDraw.Draw(m)
            d.polygon([(c[0] - 4 * scale, c[1] - r + 1), (c[0] - 3 * scale, c[1] - r - 5 * scale),
                       (c[0] + 3 * scale, c[1] - r - 4 * scale), (c[0] + 2 * scale, c[1] - r + 1)], fill=255)
            blit(m, hair)
        if cos.get("band") is not None and cos["hairstyle"] != "mohawk":
            b = cos["band"] if isinstance(cos["band"], int) else cos["band"]
            for x in range(int(c[0] - r), int(c[0] + r) + 1):
                y = int(c[1] - 2 * scale)
                if 0 <= x < fw and cpx[x, y] not in (0,): cpx[x, y] = b
            for k in range(3):  # nastro che svolazza
                x, y = int(c[0] - r - 1 - k), int(c[1] - 2 * scale + k // 2)
                if 0 <= x < fw: cpx[x, y] = b
        if cos.get("beard"):
            m = mask(); d = ImageDraw.Draw(m)
            d.chord([c[0] - r + 1, c[1] - 1, c[0] + r, c[1] + r + 1.5], 0, 180, fill=255)
            blit(m, cos["beard"])
        # occhio e bocca
        ex, ey = int(c[0] + 3 * scale), int(c[1] - 1)
        if 0 <= ex < fw: cpx[ex, ey] = 1
        if scale > 1.1 and 0 <= ex + 1 < fw: cpx[ex - 1, ey] = 1

    arm("b", True); leg("b", True); torso(); leg("f", False); head(); arm("f", False)
    # contorno esterno
    src = canvas.copy().load()
    for y in range(fh):
        for x in range(fw):
            if src[x, y] == 0 and any(0 <= x + dx < fw and 0 <= y + dy < fh and src[x + dx, y + dy] != 0
                                       for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                cpx[x, y] = cos["out"]
    return canvas

def sheet(cos, fw, fh, name, pal, scale=1.0, bulk=1.0):
    cols = max(len(a) for a in ANIMS)
    img = Image.new("P", (fw * cols, fh * len(ANIMS)), 0)
    for r, anim in enumerate(ANIMS):
        for c, pose in enumerate(anim):
            img.paste(render(pose, cos, fw, fh, scale, bulk), (c * fw, r * fh))
    save(img, pal, name)
    return img

# --------------------------------------------------------------------------- oggetti
def items():
    """Ombra (frame 0), cassa (1), cassa rotta (2), pollo arrosto (3): frame 32x32, palette nemici."""
    OUTL, WD, WL, HI, GR = 1, 14, 13, 15, 12
    img = Image.new("P", (32 * 4, 32), 0); d = ImageDraw.Draw(img)
    for y in range(24, 32):  # ombra a scacchiera (semitrasparente a vista)
        for x in range(2, 30):
            if ((x - 16) / 14.0) ** 2 + ((y - 28) / 3.6) ** 2 <= 1 and (x + y) % 2 == 0: img.putpixel((x, y), OUTL)
    o = 32  # cassa con assi, ombreggiata
    d.rectangle([o + 2, 6, o + 29, 31], fill=OUTL)
    d.rectangle([o + 3, 7, o + 28, 30], fill=WL)
    for y in (13, 19, 25): d.line([o + 3, y, o + 28, y], fill=WD)
    d.rectangle([o + 3, 7, o + 6, 30], fill=WD); d.rectangle([o + 25, 7, o + 28, 30], fill=WD)
    d.line([o + 7, 8, o + 24, 29], fill=WD, width=2)
    d.line([o + 3, 7, o + 28, 7], fill=HI)
    for (x, y) in ((5, 9), (26, 9), (5, 28), (26, 28)): img.putpixel((o + x, y), GR)
    o = 64  # rottami
    for (x0, y0, x1, y1) in ((2, 25, 13, 31), (15, 27, 29, 31), (7, 20, 19, 25), (20, 22, 27, 26)):
        d.rectangle([o + x0, y0, o + x1, y1], fill=OUTL); d.rectangle([o + x0 + 1, y0 + 1, o + x1 - 1, y1 - 1], fill=WL)
        d.line([o + x0 + 1, y1 - 1, o + x1 - 1, y1 - 1], fill=WD)
    o = 96  # pollo arrosto su piatto
    d.ellipse([o + 2, 23, o + 29, 31], fill=OUTL); d.ellipse([o + 3, 24, o + 28, 30], fill=HI)
    d.ellipse([o + 6, 12, o + 25, 28], fill=OUTL); d.ellipse([o + 7, 13, o + 24, 27], fill=WD)
    d.ellipse([o + 8, 14, o + 21, 24], fill=WL); d.ellipse([o + 10, 15, o + 15, 19], fill=HI)
    d.line([o + 22, 15, o + 27, 9], fill=OUTL, width=4); d.line([o + 22, 15, o + 27, 9], fill=HI, width=2)
    save(img, PAL_ENEMY, "items.png")

# --------------------------------------------------------------------------- livello
LW, LH = 2560, 224

def level():
    img = Image.new("P", (LW, LH), 0); px = img.load(); d = ImageDraw.Draw(img)

    def fill(x0, y0, x1, y1, f):  # f(x,y) -> indice, coordinate assolute
        for y in range(max(0, y0), min(LH, y1)):
            for x in range(max(0, x0), min(LW, x1)):
                v = f(x, y)
                if v is not None: px[x, y] = v

    # --- pavimenti
    def sidewalk(x, y):
        if y in (112, 113): return 1  # ombra del muro
        if y % 16 == 0 or x % 32 == 0: return 4
        return 5 if (x // 32 + y // 16) % 2 == 0 or (x + y) % 2 else 5
    def curb(x, y):
        return 15 if y == 152 else (5 if y < 155 else (3 if y < 159 else 1))
    def asphalt(x, y):
        if 190 <= y < 193 and (x % 64) < 32: return 10
        return 2 if (x * 7 + y * 3) % 5 == 0 or ((x // 2 + y // 2) % 2 == 0 and (x + y) % 4 == 0) else 3
    def concrete(x, y):
        if 134 <= y < 137: return 10
        if y % 32 == 16 and x % 4 < 3: return 3
        if x % 64 == 0: return 3
        return 4 if (x + y * 3) % 7 else 3
    def planks(x, y):
        yy = y - 120
        if yy % 8 == 7: return 1
        seam = (x + (yy // 8) * 40) % 96
        if seam == 0: return 1
        if seam in (4, 5) and yy % 8 in (3, 4): return 1  # chiodi
        return 12 if yy % 8 in (0, 1) else 11

    fill(0, 112, 1056, 152, sidewalk)
    fill(0, 152, 1056, 160, curb)
    fill(0, 160, 1056, 224, asphalt)
    fill(1056, 112, 1824, 224, concrete)
    fill(1824, 120, LW, 224, planks)

    # --- zona 1: magazzini di mattoni (x 0..1056)
    def brick(x, y):
        row = (y // 4)
        off = 4 if row % 2 else 0
        if y % 4 == 3 or (x + off) % 8 == 7: return 6
        return 7
    fill(0, 32, 1056, 112, brick)
    for x0 in range(0, 1056, 8):  # cornicione
        fill(x0, 28, x0 + 8, 32, lambda x, y: 3 if y < 30 else 2)
    fill(0, 26, 1056, 28, lambda x, y: 4)
    for bx in range(32, 1056, 256):  # serrande
        for bx2 in (bx, bx + 120):
            fill(bx2, 56, bx2 + 64, 112, lambda x, y: 1 if (x - bx2) in (0, 63) else (2 if y % 4 == 0 else (4 if y % 4 == 1 else 3)))
            fill(bx2 - 4, 48, bx2 + 68, 56, lambda x, y: 2 if y in (48, 55) else 3)
            fill(bx2 + 24, 104, bx2 + 40, 106, lambda x, y: 10)  # maniglia gialla
    for wx in range(8, 1056, 64):  # finestre illuminate in alto
        if (wx // 64) % 4 == 3: continue
        lit = (wx // 64) % 3 != 1
        def win(x, y, wx=wx, lit=lit):
            lx, ly = x - wx, y - 34
            if lx in (0, 15) or ly in (0, 11): return 1
            if lx == 8 or ly == 6: return 2
            return (10 if (lx + ly) % 5 else 14) if lit else 8
        fill(wx, 34, wx + 16, 46, win)
    for lx in range(208, 1056, 256):  # lampioni
        fill(lx, 50, lx + 4, 120, lambda x, y: 1 if x in (lx, lx + 3) else 3)
        fill(lx - 6, 44, lx + 10, 50, lambda x, y: 1 if y == 44 else (14 if y >= 48 else 2))
        fill(lx - 3, 116, lx + 7, 122, lambda x, y: 1 if y == 121 else 2)
    for gx in range(120, 1056, 256):  # tubo di scarico
        fill(gx, 28, gx + 4, 112, lambda x, y: 1 if x in (gx, gx + 3) else (4 if x == gx + 1 else 3))

    # --- cancello tra le zone
    def pillar(x0):
        fill(x0, 24, x0 + 32, 112, lambda x, y: 1 if (x - x0) in (0, 31) or y == 24 else
             (10 if (y // 8) % 2 == 0 and (x - x0) // 8 % 2 == 0 and y < 40 else (4 if (x - x0) < 8 else 3)))
    pillar(1024)

    # --- zona 2: container (x 1056..1824)
    fill(1056, 104, 1824, 112, lambda x, y: 2 if y < 108 else 1)  # base ombra
    colors = [(7, 6), (9, 8), (13, 2), (7, 6), (9, 8), (13, 2)]
    for i, cx in enumerate(range(1056, 1824, 96)):
        for j, cy in enumerate((64, 24)):
            if j == 1 and i % 3 == 1: continue
            lt, dk = colors[(i + j * 2) % len(colors)]
            def cont(x, y, cx=cx, cy=cy, lt=lt, dk=dk):
                lx, ly = x - cx, y - cy
                if lx in (0, 95) or ly in (0, 39): return 1
                if ly in (1, 2): return 5 if ly == 1 else lt
                if lx % 8 == 0: return dk
                if lx in (44, 52) and 6 < ly < 34: return 1  # porte
                if lx in (45, 51) and ly in (12, 26): return 4  # leve
                return lt
            fill(cx, cy, cx + 96, cy + 40, cont)
    # recinzione bassa davanti ai container
    fill(1056, 96, 1824, 104, lambda x, y: 4 if y == 96 else (4 if (x + y) % 8 == 0 or (x - y) % 8 == 0 else None))
    pillar(1792)

    # --- zona 3: molo (x 1824..2560) parapetto, bitte
    fill(1824, 104, LW, 108, lambda x, y: 1 if y in (104, 107) else 12)
    fill(1824, 112, LW, 115, lambda x, y: 1 if y in (112, 114) else 11)
    for px0 in range(1824, LW, 32):
        fill(px0, 100, px0 + 6, 120, lambda x, y, p=px0: 1 if x in (p, p + 5) or y == 100 else (12 if x == p + 1 else 11))
    for bx in range(1888, LW, 192):  # bitte
        fill(bx, 126, bx + 16, 140, lambda x, y, b=bx: 1 if x in (b, b + 15) or y == 139 else (4 if x < b + 5 else 3))
        fill(bx - 2, 122, bx + 18, 127, lambda x, y, b=bx: 1 if y in (122, 126) or x in (b - 2, b + 17) else 4)
    fill(1824, 120, LW, 122, lambda x, y: 1)

    save(img, PAL_LEVEL, "level.png")
    return img

def sky():
    W, H = 512, 224
    img = Image.new("P", (W, H), 1); px = img.load()
    bands = [(0, 1), (24, 2), (44, 3), (64, 4), (84, 5)]
    for y in range(0, 100):
        cur = max(i for i, (yy, c) in enumerate(bands) if y >= yy)
        c = bands[cur][1]
        nxt = bands[cur + 1] if cur + 1 < len(bands) else None
        for x in range(W):
            v = c
            if nxt and nxt[0] - y <= 4 and (x + y) % 2 == 0: v = nxt[1]
            px[x, y] = v
    rnd = random.Random(7)
    for _ in range(30):  # stelle (si ripetono ogni 256 px)
        x, y = rnd.randrange(256), rnd.randrange(4, 56)
        for k in (0, 256): px[x + k, y] = 9 if rnd.random() < 0.4 else 14
    # profilo citta lontana (ripetuto ogni 256 px)
    rnd = random.Random(3)
    x = 0
    while x < 256:
        w = rnd.randrange(12, 34); h = rnd.randrange(14, 44)
        for k in (0, 256):
            for xx in range(x, min(256, x + w)):
                for yy in range(100 - h, 100):
                    v = 6
                    if (xx - x) % 4 == 2 and (yy - (100 - h)) % 5 == 2 and rnd.random() < 0.35: v = 8
                    px[xx + k, yy] = v
        if rnd.random() < 0.3:
            ax = x + w // 2
            for yy in range(100 - h - 8, 100 - h):
                for k in (0, 256): px[ax + k, yy] = 6
            for k in (0, 256): px[ax + k, 100 - h - 9] = 15 if False else 8
        x += w + rnd.randrange(0, 6)
    # luna
    mx, my = 392, 34
    for y in range(my - 11, my + 12):
        for x in range(mx - 11, mx + 12):
            dd = (x - mx) ** 2 + (y - my) ** 2
            if dd <= 110: px[x, y] = 9 if (x - mx + 3) ** 2 + (y - my + 3) ** 2 > 30 or dd < 40 else 14
    # mare
    for y in range(100, H):
        for x in range(W):
            v = 10 if y < 140 else 2
            if y >= 140 and y < 150 and (x + y) % 2 == 0: v = 10
            if (y - 100) % 6 == 0 and ((x * 3 + y * 5) % 32) < 10: v = 11
            if (y - 103) % 12 == 0 and ((x * 5 + y) % 64) < 6: v = 12
            if y < 116 and (x % 256) in range(130, 140) and (y % 3 == 0): v = 13  # riflesso luci
            if y < 128 and abs((x % 256) - 136) < 3 and y % 2 == 0: v = 8
            px[x, y] = v
    for y in range(100, 128):  # riflesso luna
        for x in range(mx - 6, mx + 7):
            if (y % 3 == 0) and abs(x - mx) < 6 - (y - 100) // 6: px[x, y] = 9
    save(img, PAL_SKY, "sky.png")
    return img

def count_tiles(img, name):
    tiles = set(); w, h = img.size
    data = img.load()
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            t = tuple(data[tx + x, ty + y] for y in range(8) for x in range(8))
            tf = tuple(data[tx + 7 - x, ty + y] for y in range(8) for x in range(8))
            tiles.add(min(t, tf))
    print(f"{name}: {len(tiles)} tile unici")

if __name__ == "__main__":
    # i personaggi ora li genera tools/blender_chars.py
    items()
    count_tiles(level(), "livello")
    count_tiles(sky(), "cielo")
