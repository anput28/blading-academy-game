"""Posizioni bersaglio dei punti del viso, nello spazio del modello (ADR 0013).

Mette insieme:
- i 478 punti MediaPipe del primo piano frontale (punti_viso.py);
- gli stessi 478 punti trovati sul modello e riportati in 3D (angelo_corpo.py, fase "punti3d");
- la linea del profilo dalla foto di lato (profilo_viso.py).

Passi:
1. i punti della foto diventano 3D nello spazio della fotocamera, correggendo la prospettiva
   (foto a circa 0,5 m: il naso, più vicino, nella foto appare ingrandito);
2. allineamento di similitudine (Umeyama) sui punti stabili: si toglie la posa della testa;
3. la profondità lungo la linea mediana (fronte, naso, labbra, mento) viene dal profilo,
   più affidabile della profondità stimata da MediaPipe; la correzione sfuma ai lati;
4. dove la barba gonfia il contorno (mento, mandibola, baffi) il bersaglio rientra dello spessore
   della barba, che poi si aggiunge come mesh a parte.

Python normale con numpy:
    python scripts/blender/bersagli_viso.py <foto.json> <profilo.json> <modello_3d.json> <uscita.json>
"""

import json
import sys

import numpy as np

FOCALE_PX = 46.0 / 34.6 * 4096  # primo piano a 2x (46 mm equivalenti) su 3072x4096
BARBA = 0.0035  # spessore medio della barba corta, in metri

IRIDI = (468, 473)
LABBRA_E_MANDIBOLA = {
    0, 11, 12, 13, 14, 15, 16, 17, 37, 39, 40, 61, 72, 73, 78, 80, 81, 82, 84, 87, 88, 91, 95, 146, 178, 181,
    185, 191, 267, 269, 270, 291, 302, 303, 308, 310, 311, 312, 314, 317, 318, 321, 324, 375, 402, 405, 409,
    415, 58, 172, 136, 150, 149, 176, 148, 152, 377, 400, 378, 379, 365, 397, 288, 132, 361, 18, 200, 199, 175,
    32, 140, 171, 396, 369, 262, 208, 428,
}
OVALE_BASSO = [132, 58, 172, 136, 150, 149, 176, 148, 152, 377, 400, 378, 379, 365, 397, 288, 361]
# bordo interno delle labbra: sul modello a bocca chiusa il raggio entra nella fessura
LABBRA_INTERNE = {78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 191, 80, 81, 82, 13, 312, 311, 310, 415}
# contorno del viso: la profondità stimata dalla foto frontale qui non è affidabile
OVALE = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148,
         176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
# Bocca: come nella foto, labbra chiuse e mezzo sorriso (tutto il contorno esterno delle labbra).
# I punti interni restano fuori: sul modello il raggio può infilarsi tra le labbra.
LABBRA_CONTORNO = {61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 375, 321, 405, 314, 17, 84, 181, 91, 146}
LABBRA_TENUTI = LABBRA_CONTORNO
MAX_SPOSTAMENTO = 0.025
MEDIANA = [10, 151, 9, 8, 168, 6, 197, 195, 5, 4, 1, 19, 94, 2, 164, 0, 11, 12, 13, 14, 15, 16, 17, 18, 200, 199, 175, 152]
BAFFI = {164, 0, 11, 12}
MENTO = {18, 200, 199, 175, 152}


def umeyama(src, dst):
    """Similitudine (s, R, t) che porta src su dst ai minimi quadrati."""
    mu_s, mu_d = src.mean(0), dst.mean(0)
    a, b = src - mu_s, dst - mu_d
    u, sig, vt = np.linalg.svd(b.T @ a / len(src))
    d = np.sign(np.linalg.det(u @ vt))
    corr = np.diag([1, 1, d])
    r = u @ corr @ vt
    s = (sig * np.diag(corr)).sum() / (a ** 2).sum(1).mean()
    return s, r, mu_d - s * r @ mu_s


def similarity_2d(src, dst, w):
    """Similitudine 2D pesata per componente: dst ≈ σ R(φ) src + t. Pesi w (n, 2)."""
    best = None
    for phi in np.radians(np.arange(-15, 15.01, 0.25)):
        c, s = np.cos(phi), np.sin(phi)
        rs = src @ np.array([[c, -s], [s, c]]).T
        # σ e t lineari: minimi quadrati pesati
        rows, rhs, ww = [], [], []
        for p, q, wi in zip(rs, dst, w):
            rows += [[p[0], 1, 0], [p[1], 0, 1]]
            rhs += [q[0], q[1]]
            ww += [wi[0], wi[1]]
        A, bb, W = np.array(rows), np.array(rhs), np.sqrt(np.array(ww))
        sol, *_ = np.linalg.lstsq(A * W[:, None], bb * W, rcond=None)
        err = (((A @ sol - bb) * W) ** 2).sum()
        if best is None or err < best[0]:
            best = (err, sol[0], phi, sol[1:])
    return best[1], best[2], best[3]


def main():
    photo_path, profile_path, model_path, out_path = sys.argv[1:5]
    photo = json.load(open(photo_path))
    w, h = photo["size"]
    p = np.array(photo["punti"])
    model = json.load(open(model_path))["punti"]
    valid = np.array([m is not None for m in model])
    m = np.array([mm if mm is not None else [np.nan] * 3 for mm in model])

    # 1. foto -> 3D nello spazio della fotocamera (metri), assi del modello: X destra, Y profondità, Z su
    ipd_px = np.linalg.norm(p[IRIDI[0], :2] - p[IRIDI[1], :2])
    ipd_m = np.linalg.norm(m[IRIDI[0]] - m[IRIDI[1]])
    dist = FOCALE_PX * ipd_m / ipd_px
    depth = dist + p[:, 2] * dist / FOCALE_PX
    q = np.stack([(p[:, 0] - w / 2) * depth / FOCALE_PX,
                  depth - dist,
                  -(p[:, 1] - h / 2) * depth / FOCALE_PX], 1)

    # 2. allineamento sui punti stabili (niente bocca e mandibola: sorriso e barba)
    valid &= np.array([i not in LABBRA_CONTORNO or i in LABBRA_TENUTI for i in range(len(valid))])
    stable = np.array([i for i in range(468) if valid[i] and i not in LABBRA_E_MANDIBOLA and i not in OVALE])
    s, r, t = umeyama(q[stable], m[stable])
    target = (s * (r @ q.T)).T + t
    res = np.linalg.norm(target[stable] - m[stable], axis=1)
    print(f"distanza foto-modello {dist:.3f} m, scala {s:.3f}, scarto medio {res.mean() * 1000:.1f} mm")

    # cambiare la profondità di un punto lo sposta lungo il raggio della fotocamera della foto:
    # così nella foto resta esattamente dove è stato visto (la foto è inclinata, non frontale)
    cam = t + s * r @ np.array([0.0, -dist, 0.0])

    def set_depth(j, y_new):
        d = target[j] - cam
        target[j] = cam + d * (y_new - cam[1]) / d[1]

    # profondità della foto: piena al centro del viso, verso i lati sfuma in quella del modello;
    # sul contorno del viso resta quella del modello
    mid_x = target[[168, 1, 152]][:, 0].mean()
    for j in range(len(target)):
        if not valid[j]:
            continue
        keep = 0.0 if j in OVALE else np.exp(-((target[j, 0] - mid_x) / 0.045) ** 2)
        set_depth(j, m[j, 1] + (target[j, 1] - m[j, 1]) * keep)

    # 3. profilo: (colonna u, riga v) -> (Y, Z) con una similitudine sui punti caratteristici
    prof = np.array(json.load(open(profile_path))["profilo"], float)  # [riga, colonna]
    v, u = prof[:, 0], prof[:, 1]
    nose_rows = (v > 2350) & (v < 2800)
    i_tip = np.where(nose_rows)[0][np.argmax(u[nose_rows])]
    above = (v > 2050) & (v < v[i_tip] - 150)
    i_nasion = np.where(above)[0][np.argmin(u[above])]
    below = (v > v[i_tip]) & (v < v[i_tip] + 250)
    i_sub = np.where(below)[0][np.argmin(u[below])]
    chin_rows = v > v[i_tip] + 600
    i_pog = np.where(chin_rows)[0][np.argmax(u[chin_rows])]
    pairs = [(i_nasion, 168), (i_tip, 1), (i_sub, 2), (i_pog, 175)]
    src = np.array([[-u[i], -v[i]] for i, _ in pairs])
    dst = np.array([[target[j, 1], target[j, 2]] for _, j in pairs])
    dst[3, 0] -= BARBA  # il mento del profilo è con la barba
    sigma, phi, tt = similarity_2d(src, dst, np.array([[0.3, 1.0]] * len(pairs)))
    c, sn = np.cos(phi), np.sin(phi)
    curve = (np.array([-u, -v]).T @ np.array([[c, -sn], [sn, c]]).T) * sigma + tt  # (Y, Z)
    print(f"profilo: scala {sigma * 1000:.4f} mm/px, rotazione {np.degrees(phi):.1f}°")

    order = np.argsort(curve[:, 1])
    def profile_y(z):
        return np.interp(z, curve[order, 1], curve[order, 0])

    delta_z, delta_y = [], []
    for j in MEDIANA:
        y_new = profile_y(target[j, 2])
        if j in BAFFI:
            y_new += BARBA * 0.8
        if j in MENTO:
            y_new += BARBA
        delta_z.append(target[j, 2])
        delta_y.append(y_new - target[j, 1])
        set_depth(j, y_new)
    order = np.argsort(delta_z)
    dz, dy = np.array(delta_z)[order], np.array(delta_y)[order]
    mid_x = np.mean([target[j, 0] for j in MEDIANA])
    for j in range(len(target)):
        if j in MEDIANA:
            continue
        fall = np.exp(-((target[j, 0] - mid_x) / 0.03) ** 2)
        set_depth(j, target[j, 1] + np.interp(target[j, 2], dz, dy) * fall)

    # 4. il contorno basso del viso nella foto include la barba: rientra verso il centro
    center = target[[1, 152]].mean(0)
    for j in OVALE_BASSO:
        d = target[j] - center
        d[1] = 0
        target[j] -= d / np.linalg.norm(d) * BARBA

    moved = np.linalg.norm(target - m, axis=1)
    outliers = [j for j in range(len(target)) if valid[j] and moved[j] > MAX_SPOSTAMENTO]
    if outliers:
        print("punti scartati (spostamento eccessivo):", outliers)
        valid[outliers] = False
    out = {
        "bersagli": [list(map(float, target[j])) if valid[j] else None for j in range(len(target))],
        "fronte": {"focale_px": FOCALE_PX, "distanza": dist, "dimensione": [w, h],
                   "s": s, "R": r.tolist(), "t": t.tolist()},
        "lato": {"sigma": sigma, "phi": phi, "t": list(map(float, tt))},
    }
    json.dump(out, open(out_path, "w"))
    moved = np.linalg.norm(target - m, axis=1)[valid]
    print(f"spostamento dei punti: medio {np.nanmean(moved) * 1000:.1f} mm, massimo {np.nanmax(moved) * 1000:.1f} mm")


if __name__ == "__main__":
    main()
