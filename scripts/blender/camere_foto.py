"""Fotocamera di ognuna delle 8 foto a figura intera, ricavata dai punti del corpo (ADR 0013, tappa 2).

Per ogni foto: i punti di MediaPipe Pose (pose_foto.py) e gli stessi punti sul modello nella posa
delle foto (vestiti_misure.py punti) danno posizione e orientamento della fotocamera (solvePnP).
La focale è quella vera del telefono (23 mm equivalenti), il centro ottico al centro della foto.
Gomiti e polsi non si usano: le braccia nelle foto non sono esattamente nella posa del modello.

    <python con opencv> scripts/blender/camere_foto.py <pose_foto.json> <pose_modello.json> <camere.json>

Scrive, per ogni vista, la posizione della fotocamera e la sua matrice di rotazione nel mondo di
Blender (colonne: destra, alto, indietro), più l'errore medio in pixel.
"""

import json
import math
import sys

import cv2
import numpy as np

FOTO_W, FOTO_H = 6144, 8192
F_PX = 23.0 / 34.6 * FOTO_H
ANGOLI = {"avanti": 0, "avanti-lato1": 40, "lato1": 90, "dietro-lato1": 140, "dietro": 180,
          "dietro-lato2": 220, "lato2": 270, "avanti-lato2": 320}
PUNTI = [2, 5, 11, 12, 23, 24, 25, 26, 27, 28]
VISIBILITA = 0.5


def main():
    photo, model = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
    K = np.array([[F_PX, 0, FOTO_W / 2], [0, F_PX, FOTO_H / 2], [0, 0, 1]])
    out = {}
    for name, az in ANGOLI.items():
        pts = [k for k in PUNTI if photo[name][k][2] > VISIBILITA]
        obj = np.array([model[str(k)] for k in pts], dtype=np.float64)
        img = np.array([photo[name][k][:2] for k in pts], dtype=np.float64)
        # stima iniziale: fotocamera in bolla a 3 m, girata dell'angolo della vista
        a = math.radians(az)
        loc = np.array([-math.sin(a) * 3.0, -math.cos(a) * 3.0, 1.0])
        fwd = -loc * np.array([1, 1, 0])
        fwd /= np.linalg.norm(fwd)
        right = np.cross(fwd, [0, 0, 1])
        down = np.cross(fwd, right)
        r_cv = np.array([right, down, fwd])  # mondo -> fotocamera di OpenCV
        rvec, _ = cv2.Rodrigues(r_cv)
        tvec = -r_cv @ loc
        ok, rvec, tvec = cv2.solvePnP(obj, img, K, None, rvec, tvec.reshape(3, 1), True, cv2.SOLVEPNP_ITERATIVE)
        r_cv, _ = cv2.Rodrigues(rvec)
        proj, _ = cv2.projectPoints(obj, rvec, tvec, K, None)
        err = float(np.linalg.norm(proj.reshape(-1, 2) - img, axis=1).mean())
        loc = (-r_cv.T @ tvec).ravel()
        # Blender: colonne destra, alto, indietro
        rot = np.stack([r_cv[0], -r_cv[1], -r_cv[2]], axis=1)
        azimuth = math.degrees(math.atan2(-loc[0], -loc[1]))
        out[name] = {"posizione": loc.tolist(), "rotazione": rot.tolist(), "errore_px": err, "punti": pts}
        print(f"{name}: angolo {azimuth % 360:.0f}° (nominale {az}), distanza {np.linalg.norm(loc[:2]):.2f} m, "
              f"altezza {loc[2]:.2f} m, errore {err:.0f} px su {len(pts)} punti")
    json.dump({"f_px": F_PX, "dimensione": [FOTO_W, FOTO_H], "viste": out}, open(sys.argv[3], "w"), indent=1)


if __name__ == "__main__":
    main()
