"""Pose dei personaggi (condivise da genart.py e blender_chars.py).

Unita: pixel del vecchio sprite alto 56 px; x in avanti, y verso l'alto negativo, origine = piedi.
"""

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

