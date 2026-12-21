"""Rendering di un personaggio con le stesse inquadrature delle foto di riferimento (ADR 0013).

Le foto di Angelo sono state scattate con un POCO F8 Ultra a 23 mm equivalenti (EXIF),
in verticale 6144x8192. Per ogni foto la distanza e l'altezza della fotocamera si ricavano
dall'ingombro della persona nella foto (dalla cima del casco alle ruote) e dalla sua altezza
reale; l'angolo intorno al personaggio è quello della vista.

Uso:
    blender -b <personaggio.blend> --python scripts/blender/viste_riferimento.py -- <cartella-output> [corpo|viso] [camere.json]

Con camere.json (camere_foto.py) le viste a figura intera usano le fotocamere ricavate dalle foto.

- corpo: le 8 viste a figura intera (il corpo è alzato dell'altezza dei pattini se mancano);
- viso: davanti, lato e dietro della testa, con i punti di riferimento (occhi, bocca) in JSON
  per allineare il rendering ai primi piani.

Scrive <vista>.png (sfondo trasparente) e punti.json.
"""

import json
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Quaternion, Vector

ALTEZZA = 1.67
PATTINI = 0.12  # dal suolo alla pianta del piede, pattini aggressive
CASCO = 0.045  # dalla cima della testa alla cima del casco

SENSORE = 34.6  # lato lungo equivalente a 35 mm per il formato 3:4
FOCALE = 23.0
FOTO_W, FOTO_H = 6144, 8192
F_PX = FOCALE / SENSORE * FOTO_H

# vista: (angolo intorno al personaggio in gradi, verso la sua destra; cima, fondo, centro x in pixel)
VISTE = {
    "avanti": (0, 504, 7776, 3144),
    "avanti-lato1": (40, 568, 8176, 3052),
    "lato1": (90, 576, 7928, 3100),
    "dietro-lato1": (140, 632, 7632, 3124),
    "dietro": (180, 576, 7776, 3248),
    "dietro-lato2": (220, 600, 7752, 3100),
    "lato2": (270, 680, 7960, 3196),
    "avanti-lato2": (320, 496, 8192, 3220),
}

VISO = {"viso-avanti": 0, "viso-lato": 90, "viso-dietro": 180}


def setup_render(res_x, res_y):
    scene = bpy.context.scene
    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    world = scene.world or bpy.data.worlds.new("mondo")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.18, 0.18, 0.18, 1.0)
    bg.inputs["Strength"].default_value = 1.0


def add_light(name, direction, energy):
    data = bpy.data.lights.new(name, "SUN")
    data.energy = energy
    data.angle = math.radians(10)
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
    return obj


def camera():
    cam = bpy.data.objects.get("camera_riferimento")
    if cam is None:
        cam = bpy.data.objects.new("camera_riferimento", bpy.data.cameras.new("camera_riferimento"))
        bpy.context.scene.collection.objects.link(cam)
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = SENSORE
    cam.data.lens = FOCALE
    bpy.context.scene.camera = cam
    return cam


def place_camera(cam, azimuth, distance, height, target_z, shift_x=0.0, center=(0.0, 0.0)):
    a = math.radians(azimuth)
    cam.location = (center[0] - math.sin(a) * distance, center[1] - math.cos(a) * distance, height)
    look = Vector((center[0], center[1], target_z)) - cam.location
    cam.rotation_euler = look.to_track_quat("-Z", "Y").to_euler()
    cam.data.shift_x = shift_x


def place_photo_camera(cam, view):
    """Fotocamera ricavata da camere_foto.py: posizione e rotazione nel mondo, focale del telefono."""
    cam.matrix_world = Matrix.Translation(view["posizione"]) @ Matrix(view["rotazione"]).to_4x4()
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = SENSORE
    cam.data.lens = FOCALE
    cam.data.shift_x = 0.0
    bpy.context.view_layer.update()


def arms_down(rig):
    """Braccia lungo i fianchi e gambe poco aperte come nelle foto: solo per il rendering, la posa di riposo non cambia."""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="POSE")
    for side, sx in (("l", 1), ("r", -1)):
        targets = {
            f"upperarm_{side}": Vector((0.1 * sx, 0.04, -1.0)),
            f"lowerarm_{side}": Vector((0.06 * sx, -0.12, -1.0)),
            f"thigh_{side}": Vector((0.035 * sx, -0.02, -1.0)),
            f"calf_{side}": Vector((0.01 * sx, 0.03, -1.0)),
        }
        for name, direction in targets.items():
            pb = rig.pose.bones[name]
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion()
            bpy.context.view_layer.update()
            current = (pb.tail - pb.head).normalized()
            delta = current.rotation_difference(direction.normalized()).to_matrix().to_4x4()
            head = pb.matrix.translation.copy()
            # ruota l'osso intorno alla sua testa, in spazio armatura
            pb.matrix = Matrix.Translation(head) @ delta @ Matrix.Translation(-head) @ pb.matrix
            bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")


def group_center(obj, group_name):
    """Centro di un gruppo di vertici dopo la posa (i gruppo "joint-" stanno nella geometria nascosta)."""
    masks = [m for m in obj.modifiers if m.type == "MASK"]
    for m in masks:
        m.show_viewport = False
    deps = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(deps)
    mesh = ev.to_mesh()
    gi = obj.vertex_groups[group_name].index
    pts = [obj.matrix_world @ mesh.vertices[v.index].co for v in obj.data.vertices
           if any(g.group == gi and g.weight > 0.5 for g in v.groups)]
    ev.to_mesh_clear()
    for m in masks:
        m.show_viewport = True
    bpy.context.view_layer.update()
    return sum(pts, Vector()) / len(pts)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    out_dir = os.path.abspath(argv[0])
    mode = argv[1] if len(argv) > 1 else "corpo"
    photo_cams = json.load(open(argv[2]))["viste"] if len(argv) > 2 else None
    os.makedirs(out_dir, exist_ok=True)

    rig = bpy.data.objects["angelo_rig"]
    body = bpy.data.objects["angelo_corpo"]
    has_skates = any(o.name.startswith("angelo_pattini") for o in bpy.data.objects)
    has_helmet = any(o.name.startswith("angelo_casco") for o in bpy.data.objects)
    arms_down(rig)
    if not has_skates:
        rig.location.z += PATTINI
    bpy.context.view_layer.update()

    cam = camera()
    points = {}
    if mode == "corpo":
        setup_render(768, 1024)
        top = ALTEZZA + PATTINI + CASCO
        for name, (az, y_top, y_bottom, x_c) in VISTE.items():
            distance = top * F_PX / (y_bottom - y_top)
            height = distance * (y_bottom - FOTO_H / 2) / F_PX
            if photo_cams:
                place_photo_camera(cam, photo_cams[name])
            else:
                # fotocamera in bolla, puntata all'altezza della fotocamera stessa
                place_camera(cam, az, distance, height, height, shift_x=-(x_c - FOTO_W / 2) / FOTO_H)
            add_lights_for(az)
            bpy.context.scene.render.filepath = os.path.join(out_dir, name + ".png")
            bpy.ops.render.render(write_still=True)
            print(f"{name}: distanza {distance:.2f} m, altezza {height:.2f} m")
    else:
        setup_render(768, 1024)
        eye_l = group_center(body, "joint-l-eye")
        eye_r = group_center(body, "joint-r-eye")
        mouth = group_center(body, "lips")
        head_z = (eye_l.z + mouth.z) / 2 + 0.03
        # centro della testa: a metà tra occhi e nuca, sopra la verticale degli occhi
        center = ((eye_l.x + eye_r.x) / 2, (eye_l.y + eye_r.y) / 2 + 0.07)
        for name, az in VISO.items():
            cam.data.lens = 45
            place_camera(cam, az, 0.75, head_z, head_z, center=center)
            add_lights_for(az)
            bpy.context.view_layer.update()
            scene = bpy.context.scene
            proj = {}
            for key, p in (("occhio_s", eye_l), ("occhio_d", eye_r), ("bocca", mouth)):
                c = world_to_camera_view(scene, cam, p)
                proj[key] = [c.x * scene.render.resolution_x, (1 - c.y) * scene.render.resolution_y]
            points[name] = proj
            scene.render.filepath = os.path.join(out_dir, name + ".png")
            bpy.ops.render.render(write_still=True)
    with open(os.path.join(out_dir, "punti.json"), "w") as f:
        json.dump(points, f, indent=1)


_lights = []


def add_lights_for(azimuth):
    for obj in _lights:
        bpy.data.objects.remove(obj)
    _lights.clear()
    a = math.radians(azimuth)
    # luce principale dall'alto a sinistra della fotocamera, riempimento dal lato opposto
    cam_dir = Vector((-math.sin(a), -math.cos(a), 0))
    side = Vector((math.cos(a), -math.sin(a), 0))
    _lights.append(add_light("chiave", -(cam_dir + side * 0.6 + Vector((0, 0, 1.2))), 2.2))
    _lights.append(add_light("riempimento", -(cam_dir - side * 0.8 + Vector((0, 0, 0.3))), 0.5))


if __name__ == "__main__":
    main()
