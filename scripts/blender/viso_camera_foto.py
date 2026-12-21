"""Rendering del viso con la stessa fotocamera del primo piano frontale (ADR 0013).

La fotocamera viene ricostruita dall'allineamento foto-modello (bersagli_viso.json, voce "fronte"):
stessa posizione, inclinazione e focale della foto. Così il rendering si sovrappone alla foto pixel
per pixel, senza riallineare niente, e le parti inclinate (labbra, naso) si vedono come nella foto.

    blender -b assets-src/characters/angelo/angelo.blend --python scripts/blender/viso_camera_foto.py -- \\
        <bersagli_viso.json> <foto viso-avanti> <uscita.jpg>

Scrive <uscita.jpg>: foto | modello grigio | sovrapposizione al 50%.
"""

import json
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

LARGHEZZA = 768  # pixel del rendering (la foto viene ridotta alla stessa misura)


def setup_scene(width, height):
    scene = bpy.context.scene
    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("mondo_foto")
    scene.world = world
    world.use_nodes = True
    next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs["Color"].default_value = (0.25, 0.25, 0.25, 1)
    key = bpy.data.objects.new("chiave", bpy.data.lights.new("chiave", "SUN"))
    key.data.energy = 2.2
    key.rotation_euler = Vector((0.4, 1.0, -0.9)).to_track_quat("-Z", "Y").to_euler()
    fill = bpy.data.objects.new("riempimento", bpy.data.lights.new("riempimento", "SUN"))
    fill.data.energy = 0.5
    fill.rotation_euler = Vector((-0.6, 1.0, -0.2)).to_track_quat("-Z", "Y").to_euler()
    for light in (key, fill):
        scene.collection.objects.link(light)
    return scene


def photo_camera(scene, fronte):
    r, t = np.array(fronte["R"]), np.array(fronte["t"])
    s, dist = fronte["s"], fronte["distanza"]
    w, h = fronte["dimensione"]
    cam = bpy.data.objects.new("camera_foto", bpy.data.cameras.new("camera_foto"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = Vector(t + s * r @ np.array([0.0, -dist, 0.0]))
    forward, up = r @ np.array([0.0, 1.0, 0.0]), r @ np.array([0.0, 0.0, 1.0])
    right = np.cross(forward, up)
    # nella fotocamera di Blender -Z guarda avanti, +Y è in alto, +X a destra
    cam.rotation_euler = Matrix([list(right), list(up), list(-forward)]).transposed().to_euler()
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 24
    cam.data.lens = fronte["focale_px"] / h * 24
    cam.data.clip_start = 0.01
    return w, h


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    fit_path, photo_path, out_path = (os.path.abspath(a) for a in argv[:3])
    fronte = json.load(open(fit_path))["fronte"]
    w, h = fronte["dimensione"]
    height = round(LARGHEZZA * h / w)
    scene = setup_scene(LARGHEZZA, height)
    photo_camera(scene, fronte)
    render_path = os.path.splitext(out_path)[0] + "-modello.png"
    scene.render.filepath = render_path
    bpy.ops.render.render(write_still=True)

    # foglio: foto | modello | sovrapposizione (immagini di Blender, niente librerie esterne)
    photo = bpy.data.images.load(photo_path)
    photo.scale(LARGHEZZA, height)
    model = bpy.data.images.load(render_path)
    a = np.array(photo.pixels[:], dtype=np.float32).reshape(height, LARGHEZZA, 4)
    b = np.array(model.pixels[:], dtype=np.float32).reshape(height, LARGHEZZA, 4)
    sheet = np.concatenate([a, b, (a + b) / 2], axis=1)
    out = bpy.data.images.new("confronto_foto", LARGHEZZA * 3, height)
    out.pixels = sheet.ravel()
    out.filepath_raw = out_path
    out.file_format = "JPEG"
    out.save()
    print("scritto", out_path)


if __name__ == "__main__":
    main()
