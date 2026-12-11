#!/usr/bin/env python3
"""Adatta un'immagine ai limiti del Mega Drive per il fondale: 2 palette da 15 colori + trasparente,
una palette per ogni tile 8x8. Uso: mdfit.py IN.png OUT.png"""
import sys
import numpy as np
from PIL import Image

def fit(img, npal=2, ncol=15, iters=12, seed=0):
    a = img.astype(float); H, W, _ = a.shape
    tiles = a.reshape(H // 8, 8, W // 8, 8, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 64, 3)
    rng = np.random.default_rng(seed)
    # palette iniziali: tile divisi per tinta media
    mean = tiles.mean(1)
    lab = (mean[:, 2] - mean[:, 0] > np.median(mean[:, 2] - mean[:, 0])).astype(int)
    pals = []
    for p in range(npal):
        px = tiles[lab == p].reshape(-1, 3)
        u, c = np.unique(px, axis=0, return_counts=True)
        pals.append(u[np.argsort(-c)][:ncol].astype(float))
        while len(pals[-1]) < ncol: pals[-1] = np.vstack([pals[-1], pals[-1][:1]])
    for _ in range(iters):
        # assegna ogni tile alla palette con errore minore
        errs = []
        for P in pals:
            d = ((tiles[:, :, None, :] - P[None, None]) ** 2).sum(-1).min(-1).sum(-1)
            errs.append(d)
        lab = np.argmin(errs, 0)
        # k-means pesato dentro ciascun gruppo
        for p in range(npal):
            px = tiles[lab == p].reshape(-1, 3)
            if not len(px): continue
            u, cnt = np.unique(px, axis=0, return_counts=True)
            P = pals[p]
            for _ in range(6):
                k = ((u[:, None] - P[None]) ** 2).sum(-1).argmin(1)
                for j in range(ncol):
                    m = k == j
                    if m.any(): P[j] = (u[m] * cnt[m, None]).sum(0) / cnt[m].sum()
                    else: P[j] = u[rng.integers(len(u))]
            pals[p] = np.round(P / 36.43) * 36.43
    out = np.zeros_like(tiles)
    for i, t in enumerate(tiles):
        P = pals[lab[i]]
        out[i] = P[((t[:, None] - P[None]) ** 2).sum(-1).argmin(1)]
    out = out.reshape(H // 8, W // 8, 8, 8, 3).transpose(0, 2, 1, 3, 4).reshape(H, W, 3)
    return np.clip(out, 0, 255).astype(np.uint8), pals

if __name__ == "__main__":
    img = np.array(Image.open(sys.argv[1]).convert("RGB"))
    out, pals = fit(img)
    Image.fromarray(out).save(sys.argv[2])
    err = np.abs(out.astype(int) - img).mean()
    print(sys.argv[2], "errore medio:", round(err, 2))
