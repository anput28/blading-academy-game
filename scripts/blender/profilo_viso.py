"""Linea del profilo del viso da una foto di lato (ADR 0013): fronte, naso, labbra, mento.

Il viso guarda a destra davanti a un muro chiaro: per ogni riga si scorre da destra verso
sinistra e il bordo è il primo tratto (almeno 8 pixel) diverso dal colore del muro in quella riga.
Dove dietro il profilo c'è un oggetto scuro (l'interruttore dietro il naso nella foto di Angelo)
il bordo si sostituisce con una curva passante per punti segnati a mano (CORREZIONI).

Python normale con Pillow e numpy:
    python scripts/blender/profilo_viso.py <foto-lato> <uscita.json> [controllo.jpg]
"""

import json
import sys

import numpy as np
from PIL import Image, ImageDraw

RIGHE = (2000, 3400)  # dalla fronte sotto il casco al mento
MURO_X = (2800, 2830)  # colonne di muro libero a destra del viso
CERCA_DA = 1900

# tratti da ridisegnare: (riga iniziale, riga finale, [(riga, colonna), ...] punti del vero bordo)
CORREZIONI = [
    (2318, 2530, [(2310, 2620), (2400, 2704), (2480, 2760), (2540, 2788), (2600, 2800)]),
]


def edge(a, y):
    wall = np.median(a[y, MURO_X[0]:MURO_X[1]], axis=0)
    diff = np.linalg.norm(a[y, CERCA_DA:MURO_X[1]] - wall, axis=1) > 30
    run = 0
    for i in range(len(diff) - 1, -1, -1):
        run = run + 1 if diff[i] else 0
        if run >= 8:
            return CERCA_DA + i + 7
    return None


def main():
    photo, out = sys.argv[1:3]
    im = Image.open(photo).convert("RGB")
    a = np.asarray(im).astype(float)
    profile = {}
    for y in range(RIGHE[0], RIGHE[1], 4):
        x = edge(a, y)
        if x is not None:
            profile[y] = x
    for y0, y1, pts in CORREZIONI:
        ys, xs = zip(*pts)
        for y in list(profile):
            if y0 <= y <= y1:
                profile[y] = float(np.interp(y, ys, xs))
    with open(out, "w") as f:
        json.dump({"size": im.size, "profilo": [[int(y), float(x)] for y, x in sorted(profile.items())]}, f)
    print(f"{len(profile)} righe -> {out}")
    if len(sys.argv) > 3:
        draw = ImageDraw.Draw(im)
        for y, x in profile.items():
            draw.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(0, 255, 0))
        im.crop((1800, 1800, 3072, 3600)).resize((636, 900)).save(sys.argv[3], quality=88)


if __name__ == "__main__":
    main()
