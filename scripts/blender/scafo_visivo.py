"""Volume della persona vestita ricostruito dalle sagome delle 8 foto (scafo visivo, ADR 0013, tappa 2).

Un punto dello spazio appartiene alla persona se cade dentro la sagoma in tutte le foto. Le sagome
vengono allargate di DILATA pixel per tollerare i piccoli spostamenti della persona tra uno scatto e
l'altro, e lo stesso margine si toglie alla fine (distanza con segno meno DILATA in metri, circa).

    <python> scripts/blender/scafo_visivo.py <cartella personaggio> <camere.json> <scafo.npz>

Scrive una griglia di passo PASSO con la distanza con segno dalla superficie (positiva fuori).
"""

import json
import os
import sys

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage

RIDUZIONE = 4
PASSO = 0.005
LIMITI = ((-0.5, 0.5), (-0.45, 0.45), (0.0, 1.95))
DILATA = 6  # pixel a un quarto di risoluzione, circa 6 mm sul corpo


def main():
    folder, cams_path, out_path = sys.argv[1:4]
    cams = json.load(open(cams_path))
    f = cams["f_px"] / RIDUZIONE
    w, h = (d // RIDUZIONE for d in cams["dimensione"])
    axes = [np.arange(a + PASSO / 2, b, PASSO) for a, b in LIMITI]
    grid = np.stack(np.meshgrid(*axes, indexing="ij"), -1).reshape(-1, 3)
    inside = np.ones(len(grid), bool)
    for name, view in cams["viste"].items():
        alpha = np.array(Image.open(os.path.join(folder, name + ".png")).getchannel("A").resize((w, h)))
        mask = cv2.dilate((alpha > 128).astype(np.uint8), np.ones((2 * DILATA + 1,) * 2, np.uint8))
        rot = np.array(view["rotazione"])
        local = (grid - np.array(view["posizione"])) @ rot  # destra, alto, indietro
        depth = -local[:, 2]
        u = f * local[:, 0] / depth + w / 2
        v = -f * local[:, 1] / depth + h / 2
        ok = (u >= 0) & (u < w) & (v >= 0) & (v < h) & (depth > 0)
        hit = np.zeros(len(grid), bool)
        hit[ok] = mask[v[ok].astype(int), u[ok].astype(int)] > 0
        inside &= hit
        print(name, "punti rimasti", inside.sum())
    occ = inside.reshape([len(a) for a in axes])
    dist = (ndimage.distance_transform_edt(~occ) - ndimage.distance_transform_edt(occ)) * PASSO
    np.savez_compressed(out_path, distanza=dist.astype(np.float32), origine=[a[0] for a in axes], passo=PASSO)
    print("volume", occ.sum() * PASSO ** 3 * 1000, "litri")


if __name__ == "__main__":
    main()
