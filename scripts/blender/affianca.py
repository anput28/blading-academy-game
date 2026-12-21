"""Affianca i rendering di viste_riferimento.py alle foto di riferimento (ADR 0013).

Python normale con Pillow (non Blender):
    python scripts/blender/affianca.py <cartella-foto> <cartella-rendering> <file-output.jpg> [corpo|viso]

- corpo: per ogni vista, foto | rendering | sovrapposizione, a parità di inquadratura;
- viso: il rendering è scalato e spostato in modo che occhi e bocca cadano sugli stessi
  punti del primo piano (PUNTI_FOTO, segnati a mano sulle foto a piena risoluzione).
"""

import json
import os
import sys

from PIL import Image, ImageDraw

Image.MAX_IMAGE_PIXELS = None

VISTE = ["avanti", "avanti-lato1", "lato1", "dietro-lato1", "dietro", "dietro-lato2", "lato2", "avanti-lato2"]

# Punti dei primi piani (pixel nelle foto 3072x4096): centro occhio sinistro e destro di Angelo, centro bocca.
PUNTI_FOTO = {
    "viso-avanti": {"occhio_d": (1230, 2110), "occhio_s": (1920, 2100), "bocca": (1580, 2930)},
    "viso-lato": {"occhio_d": (2360, 2270), "bocca": (2530, 2940)},
}


def load_photo(folder, name, size):
    for ext in (".png", ".jpeg", ".jpg"):
        path = os.path.join(folder, name + ext)
        if os.path.exists(path):
            im = Image.open(path)
            if im.mode == "RGBA":
                bg = Image.new("RGB", im.size, "white")
                bg.paste(im, mask=im.getchannel("A"))
                im = bg
            return im.convert("RGB").resize(size, Image.LANCZOS) if size else im.convert("RGB")
    raise FileNotFoundError(name)


def on_white(render):
    bg = Image.new("RGB", render.size, "white")
    bg.paste(render, mask=render.getchannel("A"))
    return bg


def sheet_body(photos, renders, out):
    w, h = 384, 512
    tiles = []
    for name in VISTE:
        photo = load_photo(photos, name, (w, h))
        render = Image.open(os.path.join(renders, name + ".png")).convert("RGBA").resize((w, h), Image.LANCZOS)
        overlay = photo.copy()
        tint = Image.new("RGBA", (w, h), (255, 0, 80, 0))
        tint.putalpha(render.getchannel("A").point(lambda a: int(a * 0.45)))
        overlay.paste(tint, mask=tint)
        tiles.append((name, [photo, on_white(render), overlay]))
    cols = 2
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 3 * w, rows * (h + 24)), "white")
    draw = ImageDraw.Draw(sheet)
    for i, (name, imgs) in enumerate(tiles):
        x0, y0 = (i % cols) * 3 * w, (i // cols) * (h + 24)
        draw.text((x0 + 6, y0 + 4), name, fill="black")
        for j, im in enumerate(imgs):
            sheet.paste(im, (x0 + j * w, y0 + 24))
    sheet.save(out, quality=88)


def sheet_face(photos, renders, out):
    with open(os.path.join(renders, "punti.json")) as f:
        points = json.load(f)
    w, h = 600, 800
    rows = []
    for name, ref in PUNTI_FOTO.items():
        photo = load_photo(photos, name, None)
        render = Image.open(os.path.join(renders, name + ".png")).convert("RGBA")
        rp = points[name]
        keys = [k for k in ref if k in rp]
        eye = "occhio_d"
        if "occhio_s" in ref:
            # davanti: scala dalla distanza tra gli occhi, posizione dal loro punto medio
            def mid(p):
                return ((p["occhio_s"][0] + p["occhio_d"][0]) / 2, (p["occhio_s"][1] + p["occhio_d"][1]) / 2)
            s = (ref["occhio_s"][0] - ref["occhio_d"][0]) / (rp["occhio_s"][0] - rp["occhio_d"][0])
            anchor_ref, anchor_r = mid(ref), mid(rp)
        else:
            # di lato: scala dalla distanza verticale occhio-bocca, posizione dall'occhio
            s = (ref["bocca"][1] - ref[eye][1]) / (rp["bocca"][1] - rp[eye][1])
            anchor_ref, anchor_r = ref[eye], rp[eye]
        big = render.resize((int(render.width * s), int(render.height * s)), Image.LANCZOS)
        dx = anchor_ref[0] - anchor_r[0] * s
        dy = anchor_ref[1] - anchor_r[1] * s
        canvas = Image.new("RGBA", photo.size, (255, 255, 255, 0))
        canvas.paste(big, (int(dx), int(dy)), big)
        # ritaglio intorno alla testa
        cx = sum(ref[k][0] for k in keys) / len(keys)
        cy = sum(ref[k][1] for k in keys) / len(keys)
        span = 2.6 * (ref["bocca"][1] - ref[eye][1])
        box = (int(cx - span * 0.75), int(cy - span), int(cx + span * 0.75), int(cy + span))
        p = photo.crop(box).resize((w, h), Image.LANCZOS)
        r = canvas.crop(box).resize((w, h), Image.LANCZOS)
        # fusione al 50%: si vedono insieme i lineamenti della foto e del modello
        rr = r.copy()
        rr.putalpha(r.getchannel("A").point(lambda a: int(a * 0.5)))
        overlay = p.copy()
        overlay.paste(rr, mask=rr)
        rows.append([p, on_white(r), overlay])
    sheet = Image.new("RGB", (3 * w, len(rows) * h), "white")
    for i, row in enumerate(rows):
        for j, im in enumerate(row):
            sheet.paste(im, (j * w, i * h))
    sheet.save(out, quality=88)


def main():
    photos, renders, out = sys.argv[1:4]
    mode = sys.argv[4] if len(sys.argv) > 4 else "corpo"
    (sheet_body if mode == "corpo" else sheet_face)(photos, renders, out)
    print("scritto", out)


if __name__ == "__main__":
    main()
