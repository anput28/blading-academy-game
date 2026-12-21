"""Punti del corpo (MediaPipe Pose, 33 punti) nelle 8 foto a figura intera (ADR 0013, tappa 2).

    <python con mediapipe> scripts/blender/pose_foto.py <pose_landmarker.task> <cartella personaggio> <uscita.json>

Le foto (PNG con sfondo trasparente) si leggono a un quarto della risoluzione su sfondo grigio.
Scrive, per ogni vista, i 33 punti in pixel della foto a piena risoluzione e la loro visibilità.
"""

import json
import os
import sys

import mediapipe as mp
import numpy as np
from PIL import Image

VISTE = ["avanti", "avanti-lato1", "lato1", "dietro-lato1", "dietro", "dietro-lato2", "lato2", "avanti-lato2"]
RIDUZIONE = 4


def main():
    model, folder, out_path = sys.argv[1:4]
    options = mp.tasks.vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=model), num_poses=1)
    out = {}
    with mp.tasks.vision.PoseLandmarker.create_from_options(options) as det:
        for name in VISTE:
            im = Image.open(os.path.join(folder, name + ".png")).convert("RGBA")
            w, h = im.size
            small = im.resize((w // RIDUZIONE, h // RIDUZIONE))
            bg = Image.new("RGB", small.size, (128, 128, 128))
            bg.paste(small, (0, 0), small)
            res = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.array(bg)))
            if not res.pose_landmarks:
                print(name, "nessuna posa")
                continue
            out[name] = [[p.x * w, p.y * h, p.visibility] for p in res.pose_landmarks[0]]
    json.dump(out, open(out_path, "w"), indent=0)
    print("pose di", len(out), "viste")


if __name__ == "__main__":
    main()
