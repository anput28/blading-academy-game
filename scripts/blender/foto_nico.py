"""Render di controllo di un personaggio GLB: giro attorno e fotogrammi di ogni animazione.

Importa il GLB esportato (quello che legge il gioco), non il .blend.

    blender -b --factory-startup --python scripts/blender/foto_nico.py -- <file.glb> <cartella> [giro|anim|tutto]

Scrive <cartella>/giro_<vista>.png e <cartella>/<animazione>_<n>.png.
"""

import math
import os
import sys

import bpy
from mathutils import Vector


def setup(glb):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 30
    bpy.ops.import_scene.gltf(filepath=glb)
    arm = next(o for o in scene.objects if o.type == "ARMATURE")
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 520
    scene.render.resolution_y = 680
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    world = bpy.data.worlds.new("mondo")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (0.55, 0.6, 0.68, 1)
    bg.inputs[1].default_value = 0.6
    # pavimento
    bpy.ops.mesh.primitive_plane_add(size=8)
    floor = bpy.context.active_object
    mat = bpy.data.materials.new("pavimento")
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.32, 0.32, 0.33, 1)
    bsdf.inputs["Roughness"].default_value = 0.9
    floor.data.materials.append(mat)
    # luci
    sun = bpy.data.objects.new("sole", bpy.data.lights.new("sole", "SUN"))
    sun.data.energy = 3.5
    sun.data.angle = math.radians(8)
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
    scene.collection.objects.link(sun)
    fill = bpy.data.objects.new("riempimento", bpy.data.lights.new("riempimento", "AREA"))
    fill.data.energy = 300
    fill.data.size = 3
    fill.location = (2.5, -2.5, 2.2)
    fill.rotation_euler = (math.radians(60), 0, math.radians(45))
    scene.collection.objects.link(fill)
    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    cam.data.lens = 50
    scene.collection.objects.link(cam)
    scene.camera = cam
    return scene, arm, cam


def aim(cam, yaw_deg, dist=4.6, height=1.0, target_z=0.9):
    a = math.radians(yaw_deg)
    # yaw 0 = davanti al personaggio (che guarda -Y)
    cam.location = Vector((dist * math.sin(a), -dist * math.cos(a), height))
    direction = Vector((0, 0, target_z)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def render(scene, path):
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    glb, out = os.path.abspath(args[0]), os.path.abspath(args[1])
    what = args[2] if len(args) > 2 else "tutto"
    os.makedirs(out, exist_ok=True)
    scene, arm, cam = setup(glb)
    arm.animation_data_create()
    if what in ("giro", "tutto"):
        arm.animation_data.action = None
        for pb in arm.pose.bones:
            pb.matrix_basis.identity()
        for name, yaw in (("davanti", 0), ("tre_quarti", 35), ("lato", 90), ("dietro", 180)):
            aim(cam, yaw)
            render(scene, os.path.join(out, f"giro_{name}.png"))
        aim(cam, 20, dist=0.9, height=1.72, target_z=1.70)
        render(scene, os.path.join(out, "giro_viso.png"))
    if what in ("anim", "tutto"):
        only = args[3].split(",") if len(args) > 3 else None
        for act in bpy.data.actions:
            name = act.name.split("_nico")[0]
            if only and name not in only:
                continue
            arm.animation_data.action = act
            if arm.animation_data.action_suggested_slot if hasattr(arm.animation_data, "action_suggested_slot") else False:
                pass
            start, end = act.frame_range
            for i in range(4):
                f = start + (end - start) * i / 4
                scene.frame_set(int(round(f)))
                aim(cam, 35 if "soul" not in name else 0)
                render(scene, os.path.join(out, f"{name}_{i}.png"))
            print(f"[foto] {name}: {start:.0f}-{end:.0f}")


if __name__ == "__main__":
    main()
