"""Mappe delle parti del corpo nelle 8 viste a figura intera, per misurare i vestiti (ADR 0013, tappa 2).

Il corpo, nella posa delle foto (braccia lungo i fianchi), viene renderizzato con le stesse fotocamere
di viste_riferimento.py, a un quarto della risoluzione delle foto. Ogni parte ha un colore pieno:
busto rosso, braccio sinistro verde, braccio destro blu, gamba sinistra giallo, gamba destra magenta,
il resto (testa, mani, piedi) bianco, sfondo nero. Confrontando queste mappe con le sagome delle
foto (sagome_vestiti.py) si misura di quanto i vestiti sporgono dal corpo.

    blender -b angelo.blend --python scripts/blender/vestiti_misure.py -- punti <pose_modello.json>
    blender -b angelo.blend --python scripts/blender/vestiti_misure.py -- <cartella> <camere.json>

"punti" scrive i punti del corpo per camere_foto.py; l'altra forma scrive <vista>.png con le
fotocamere ricavate da camere_foto.py.
"""

import json
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import viste_riferimento as vr  # noqa: E402

RIDUZIONE = 4  # mappe a un quarto della risoluzione delle foto
PARTI = {
    "busto": ((1, 0, 0), ("pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r")),
    "braccio_s": ((0, 1, 0), ("upperarm_l", "lowerarm_l")),
    "braccio_d": ((0, 0, 1), ("upperarm_r", "lowerarm_r")),
    "gamba_s": ((1, 1, 0), ("thigh_l", "calf_l")),
    "gamba_d": ((1, 0, 1), ("thigh_r", "calf_r")),
}
ALTRO = (1, 1, 1)


def part_of_vertices(body):
    """Parte di ogni vertice: quella dell'osso che pesa di più."""
    names = {g.index: g.name for g in body.vertex_groups}
    bone_part = {b: p for p, (_, bones) in PARTI.items() for b in bones}
    out = []
    for v in body.data.vertices:
        best, weight = None, 0.0
        for g in v.groups:
            name = names[g.group]
            if name in bone_part or name in ("head", "neck_01", "hand_l", "hand_r", "foot_l", "foot_r",
                                             "ball_l", "ball_r") or name.startswith(("thumb", "index", "middle",
                                                                                      "ring", "pinky")):
                if g.weight > weight:
                    best, weight = name, g.weight
        out.append(bone_part.get(best))
    return out


def flat(name, color):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (*color, 1)
    out = nodes.new("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(emit.outputs[0], out.inputs[0])
    return mat


# punti di MediaPipe Pose -> (osso, 0 = testa dell'osso / 1 = coda) oppure gruppo di vertici
POSE_MODELLO = {
    2: ("gruppo", "joint-l-eye"), 5: ("gruppo", "joint-r-eye"),
    11: ("osso", "upperarm_l", 0), 12: ("osso", "upperarm_r", 0),
    13: ("osso", "lowerarm_l", 0), 14: ("osso", "lowerarm_r", 0),
    15: ("osso", "hand_l", 0), 16: ("osso", "hand_r", 0),
    23: ("osso", "thigh_l", 0), 24: ("osso", "thigh_r", 0),
    25: ("osso", "calf_l", 0), 26: ("osso", "calf_r", 0),
    27: ("osso", "foot_l", 0), 28: ("osso", "foot_r", 0),
}


def posed_rig():
    rig = bpy.data.objects["angelo_rig"]
    vr.arms_down(rig)
    rig.location.z += vr.PATTINI
    bpy.context.view_layer.update()
    return rig


def export_points(out_path):
    """Posizione nel mondo, nella posa delle foto, dei punti del corpo che MediaPipe Pose riconosce."""
    rig = posed_rig()
    body = bpy.data.objects["angelo_corpo"]
    out = {}
    for k, ref in POSE_MODELLO.items():
        if ref[0] == "osso":
            pb = rig.pose.bones[ref[1]]
            p = rig.matrix_world @ (pb.head if ref[2] == 0 else pb.tail)
        else:
            p = vr.group_center(body, ref[1])
        out[k] = list(p)
    json.dump(out, open(out_path, "w"), indent=1)
    print("punti del modello in", out_path)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    if argv[0] == "punti":
        export_points(os.path.abspath(argv[1]))
        return
    out_dir = os.path.abspath(argv[0])
    os.makedirs(out_dir, exist_ok=True)
    body = bpy.data.objects["angelo_corpo"]
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj is not body:
            obj.hide_render = True
    rig = posed_rig()

    parts = part_of_vertices(body)
    names = list(PARTI) + ["altro"]
    body.data.materials.clear()
    for p in names:
        body.data.materials.append(flat("parte_" + p, PARTI[p][0] if p in PARTI else ALTRO))
    index = [names.index(p) if p else len(names) - 1 for p in parts]
    mats = [max(index[v] for v in poly.vertices) if all(index[v] == index[poly.vertices[0]] for v in poly.vertices)
            else index[poly.vertices[0]] for poly in body.data.polygons]
    body.data.polygons.foreach_set("material_index", mats)

    scene = bpy.context.scene
    vr.setup_render(vr.FOTO_W // RIDUZIONE, vr.FOTO_H // RIDUZIONE)
    scene.render.film_transparent = False
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0, 0, 0, 1)
    scene.render.filter_size = 0.0
    scene.view_settings.view_transform = "Standard"
    try:
        scene.eevee.taa_render_samples = 1
    except AttributeError:
        pass

    cam = vr.camera()
    cam.data.shift_x = 0.0
    cams = json.load(open(argv[1]))
    for name, view in cams["viste"].items():
        vr.place_photo_camera(cam, view)
        scene.render.filepath = os.path.join(out_dir, name + ".png")
        bpy.ops.render.render(write_still=True)
    print("mappe delle parti in", out_dir)


if __name__ == "__main__":
    main()
