"""Posa 3D delle foto a figura intera, dai punti del corpo visti dalle 8 fotocamere (ADR 0013, tappa 2).

Ogni punto di MediaPipe Pose (spalle, gomiti, polsi, anche, ginocchia, caviglie, talloni, punte)
si ricostruisce in 3D con i minimi quadrati sulle viste in cui è visibile, pesate con la visibilità.

    <python> scripts/blender/triangola_pose.py <pose_foto.json> <camere.json> <posa_foto.json>
"""

import json
import sys

import numpy as np

PUNTI = {11: "spalla_s", 12: "spalla_d", 13: "gomito_s", 14: "gomito_d", 15: "polso_s", 16: "polso_d",
         23: "anca_s", 24: "anca_d", 25: "ginocchio_s", 26: "ginocchio_d", 27: "caviglia_s", 28: "caviglia_d",
         29: "tallone_s", 30: "tallone_d", 31: "punta_s", 32: "punta_d", 2: "occhio_s", 5: "occhio_d"}
VISIBILITA = 0.5


def projection(view, f, w, h):
    rot = np.array(view["rotazione"])  # colonne destra, alto, indietro (Blender)
    r_cv = np.stack([rot[:, 0], -rot[:, 1], -rot[:, 2]])
    t = -r_cv @ np.array(view["posizione"])
    k = np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]])
    return k @ np.hstack([r_cv, t[:, None]])


def main():
    photo, cams = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
    f, (w, h) = cams["f_px"], cams["dimensione"]
    proj = {n: projection(v, f, w, h) for n, v in cams["viste"].items()}
    out = {}
    for k, name in PUNTI.items():
        rows, used = [], []
        for view, p in proj.items():
            x, y, vis = photo[view][k]
            if vis < VISIBILITA:
                continue
            rows += [vis * (x * p[2] - p[0]), vis * (y * p[2] - p[1])]
            used.append(view)
        a = np.array(rows)
        _, _, vt = np.linalg.svd(a)
        X = vt[-1][:3] / vt[-1][3]
        errs = []
        for view in used:
            q = proj[view] @ np.append(X, 1)
            errs.append(np.hypot(*(q[:2] / q[2] - photo[view][k][:2])))
        out[name] = X.tolist()
        print(f"{name}: {np.round(X, 3)}  {len(used)} viste, errore medio {np.mean(errs):.0f} px")
    json.dump(out, open(sys.argv[3], "w"), indent=1)


if __name__ == "__main__":
    main()
