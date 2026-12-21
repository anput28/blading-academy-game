"""Mappe di barba, baffi e sopracciglia dai primi piani (ADR 0013).

Una mappa dice dove ci sono i peli. Il contorno è segnato a mano sulle foto (punti in pixel della foto
a piena risoluzione), perché la luce di lato rende inaffidabile riconoscere i peli in automatico:
- barba: baffi separati dal resto, piccolo pizzetto sotto il labbro, barba su mento e mascella
  fino alle basette, bassa sulle guance;
- sopracciglia: dai punti MediaPipe del sopracciglio (foto frontale).

Python normale con numpy, scipy e Pillow:
    python scripts/blender/maschera_barba.py <cartella-angelo> <cartella-uscita>
Scrive barba-avanti.png, barba-lato.png, sopracciglia-avanti.png (rosso = peli, sfumato ai bordi;
verde = zona in cui la foto dice qualcosa), a metà risoluzione, più le immagini *-controllo.jpg.
"""

import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_dilation, gaussian_filter

SCALA = 0.5  # le mappe sono a metà risoluzione
SFUMATURA = 4  # pixel della mappa (poco più di 1 mm sul viso)

# foto frontale, tre zone separate da pelle scoperta (come nella foto):
# baffi sopra il labbro, piccolo pizzetto sotto il labbro, barba su mento e mascella fino alle basette.
# La barba delle guance resta bassa, lungo la mascella; ai lati della bocca e sotto il labbro c'è pelle.
AVANTI_BAFFI = [(1162, 2800), (1238, 2762), (1362, 2720), (1500, 2737), (1625, 2737), (1750, 2705), (1875, 2725),
                (1988, 2762), (2025, 2812), (2000, 2837), (1875, 2865), (1700, 2890), (1525, 2900), (1350, 2885),
                (1200, 2855)]
AVANTI_PIZZETTO = [(1560, 3075), (1640, 3075), (1665, 3110), (1630, 3170), (1570, 3170), (1535, 3110)]
AVANTI_BARBA = [(780, 2440), (850, 2650), (930, 2860), (1050, 3040), (1200, 3180), (1380, 3240), (1520, 3215),
                (1600, 3205), (1700, 3215), (1850, 3230), (2020, 3150), (2150, 3000), (2250, 2800), (2290, 2560),
                (2310, 2620), (2300, 2800), (2225, 3050), (2100, 3275), (1950, 3425), (1750, 3487), (1600, 3500),
                (1450, 3480), (1250, 3400), (1075, 3225), (950, 3000), (850, 2750), (760, 2500)]
# labbra (rosse, senza peli)
AVANTI_LABBRA = [(1200, 2855), (1350, 2885), (1525, 2905), (1700, 2900), (1875, 2875), (2012, 2837),
                 (1900, 2950), (1750, 3025), (1600, 3062), (1450, 3050), (1300, 2987)]
# zona del viso che la foto frontale vede (fuori: decide la foto di lato o niente)
AVANTI_ZONA = [(760, 2300), (2340, 2300), (2380, 2800), (2250, 3200), (1950, 3500), (1600, 3560),
               (1250, 3450), (1000, 3250), (820, 2900)]

# foto di lato (lato destro di Angelo): basetta e barba bassa lungo la mascella fino al mento; baffi a parte
LATO_BARBA = [(1660, 2380), (1800, 2400), (1840, 2820), (1980, 2980), (2200, 3100), (2400, 3170), (2530, 3190),
              (2565, 3230), (2540, 3320), (2480, 3420), (2320, 3480), (2000, 3432), (1760, 3280), (1660, 3120)]
LATO_BAFFI = [(2440, 2820), (2560, 2800), (2640, 2848), (2648, 2900), (2560, 2905), (2460, 2880)]
LATO_ZONA = [(1640, 2300), (2700, 2300), (2720, 3200), (2560, 3520), (2000, 3520), (1660, 3200)]

# sopracciglia: bordo superiore e inferiore (punti MediaPipe), da dentro verso fuori
SOPRACCIGLIA = [([107, 66, 105, 63, 70], [55, 65, 52, 53, 46]),
                ([336, 296, 334, 293, 300], [285, 295, 282, 283, 276])]


def polygon_mask(size, outer, holes=()):
    mask = Image.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    draw.polygon([(x * SCALA, y * SCALA) for x, y in outer], fill=255)
    for hole in holes:
        draw.polygon([(x * SCALA, y * SCALA) for x, y in hole], fill=0)
    return np.asarray(mask) / 255.0


def save(name, img, hair, zone, out_dir):
    hair = gaussian_filter(hair, SFUMATURA)
    red = np.clip(hair * 255, 0, 255).astype(np.uint8)
    green = (zone > 0.5).astype(np.uint8) * 255
    Image.fromarray(np.dstack([red, green, np.zeros_like(red)])).save(os.path.join(out_dir, f"{name}.png"))
    base = np.asarray(img).astype(float) * 0.6
    base[..., 0] = np.maximum(base[..., 0], red * 0.8)
    ctl = Image.fromarray(base.astype(np.uint8))
    ctl.thumbnail((1000, 1000))
    ctl.save(os.path.join(out_dir, f"{name}-controllo.jpg"), quality=85)


def load(folder, name):
    img = Image.open(os.path.join(folder, name)).convert("RGB")
    return img.resize((int(img.width * SCALA), int(img.height * SCALA)), Image.LANCZOS)


def main():
    folder, out_dir = sys.argv[1:3]
    os.makedirs(out_dir, exist_ok=True)

    front = load(folder, "viso-avanti.jpeg")
    hair = np.maximum.reduce([polygon_mask(front.size, poly, [AVANTI_LABBRA])
                              for poly in (AVANTI_BAFFI, AVANTI_PIZZETTO, AVANTI_BARBA)])
    save("barba-avanti", front, hair,
         polygon_mask(front.size, AVANTI_ZONA), out_dir)

    side = load(folder, "viso-lato.jpeg")
    hair = np.maximum(polygon_mask(side.size, LATO_BARBA), polygon_mask(side.size, LATO_BAFFI))
    save("barba-lato", side, hair, polygon_mask(side.size, LATO_ZONA), out_dir)

    pts = json.load(open(os.path.join(folder, "punti", "viso-avanti.json")))["punti"]
    brows = np.zeros(front.size[::-1])
    for upper, lower in SOPRACCIGLIA:
        outline = [tuple(pts[i][:2]) for i in upper] + [tuple(pts[i][:2]) for i in reversed(lower)]
        brows = np.maximum(brows, polygon_mask(front.size, outline))
    # i punti MediaPipe stanno dentro il sopracciglio: si allarga di circa 1,5 mm, come nella foto
    brows = binary_dilation(brows > 0.5, iterations=5).astype(float)
    zone = gaussian_filter(brows, 25) > 0.01
    save("sopracciglia-avanti", front, brows, zone.astype(float), out_dir)
    print("mappe di barba e sopracciglia in", out_dir)


if __name__ == "__main__":
    main()
