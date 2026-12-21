"""Punti del viso da una foto di riferimento (ADR 0013), per adattare la testa del modello.

Usa MediaPipe Face Landmarker: 478 punti del volto con profondità relativa.
Python normale (non Blender), con mediapipe e il modello face_landmarker.task:
    python scripts/blender/punti_viso.py <foto> <face_landmarker.task> <uscita.json> [controllo.jpg]

Il JSON contiene la dimensione della foto e, per ogni punto, x e y in pixel e z
nella stessa scala (MediaPipe la esprime in proporzione alla larghezza dell'immagine;
negativa verso la fotocamera).
"""

import json
import sys

import mediapipe as mp
import numpy as np
from PIL import Image, ImageDraw, ImageOps


def detect(photo_path, model_path):
    im = ImageOps.exif_transpose(Image.open(photo_path)).convert("RGB")
    options = mp.tasks.vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=model_path),
        num_faces=1,
        output_face_blendshapes=False,
    )
    with mp.tasks.vision.FaceLandmarker.create_from_options(options) as landmarker:
        result = landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.asarray(im)))
    if not result.face_landmarks:
        raise RuntimeError(f"nessun viso trovato in {photo_path}")
    w, h = im.size
    points = [[p.x * w, p.y * h, p.z * w] for p in result.face_landmarks[0]]
    return im, points


def main():
    photo, model, out = sys.argv[1:4]
    im, points = detect(photo, model)
    with open(out, "w") as f:
        json.dump({"size": im.size, "punti": points}, f)
    print(f"{len(points)} punti -> {out}")
    if len(sys.argv) > 4:
        draw = ImageDraw.Draw(im)
        r = max(2, im.size[0] // 600)
        for i, (x, y, _) in enumerate(points):
            draw.ellipse((x - r, y - r, x + r, y + r), fill=(0, 255, 0))
        im.thumbnail((1400, 1400))
        im.save(sys.argv[4], quality=88)


if __name__ == "__main__":
    main()
