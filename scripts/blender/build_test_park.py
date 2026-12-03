"""Costruisce lo skatepark di prova della fase 1 e lo esporta (ADR 0004).

Crea un piccolo park con quarter, rail e ledge, applicando tutte le convenzioni:
geometria visibile, collisioni COL_, linee GRIND_ e punto di partenza SPAWN_.
Serve a verificare la pipeline Blender → GLB → gioco, non è un luogo reale.

Uso:
    blender -b --factory-startup --python scripts/blender/build_test_park.py -- <cartella-output>

Scrive <cartella-output>/test-park.blend e <cartella-output>/export/test-park.glb.
"""

import math
import os
import sys

import bmesh
import bpy

sys.path.append(os.path.dirname(__file__))
from export import export_glb  # noqa: E402

# --- Dimensioni (metri, Z in alto, Y "avanti") ------------------------------
GROUND_SIZE = 30.0
QUARTER = {"radius": 2.0, "height": 1.5, "width": 4.0, "deck": 1.0, "y": 8.0, "segments": 16}
RAIL = {"length": 6.0, "height": 0.5, "diameter": 0.05, "x": 5.0, "y": 0.0}
LEDGE = {"length": 5.0, "height": 0.45, "depth": 0.5, "x": -5.0, "y": 0.0}


# --- Utilità -----------------------------------------------------------------
def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def material(name: str, color: tuple, roughness: float = 0.8, metallic: float = 0.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


def mesh_object(name: str, verts, faces, col, edges=()) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, list(edges), faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


def box(name, size, center, col, mat=None) -> bpy.types.Object:
    sx, sy, sz = (s / 2 for s in size)
    cx, cy, cz = center
    verts = [(cx + x * sx, cy + y * sy, cz + z * sz) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
    faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    obj = mesh_object(name, verts, faces, col)
    if mat:
        obj.data.materials.append(mat)
    return obj


def collider(obj: bpy.types.Object, surface: str) -> bpy.types.Object:
    obj["surface"] = surface
    obj.display_type = "WIRE"
    obj.hide_render = True
    return obj


def grind_line(name: str, points, col, surface: str, kind: str) -> bpy.types.Object:
    edges = [(i, i + 1) for i in range(len(points) - 1)]
    obj = mesh_object(name, points, [], col, edges)
    obj["surface"] = surface
    obj["kind"] = kind
    obj.hide_render = True
    return obj


def checker_material() -> bpy.types.Material:
    """Scacchiera da 1 m come immagine (le texture procedurali di Blender non si esportano)."""
    size, cells = 64, 2
    image = bpy.data.images.new("checker", size, size)
    light, dark = (0.61, 0.61, 0.6, 1.0), (0.42, 0.42, 0.41, 1.0)
    cell = size // cells
    pixels = []
    for y in range(size):
        for x in range(size):
            pixels.extend(light if ((x // cell) + (y // cell)) % 2 == 0 else dark)
    image.pixels = pixels
    image.pack()

    mat = material("ground", (1, 1, 1))
    nodes = mat.node_tree.nodes
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.interpolation = "Closest"
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


# --- Elementi del park -------------------------------------------------------
def build_ground(visual, collision, mats) -> None:
    half = GROUND_SIZE / 2
    obj = mesh_object(
        "ground",
        [(-half, -half, 0), (half, -half, 0), (half, half, 0), (-half, half, 0)],
        [(0, 1, 2, 3)],
        visual,
    )
    obj.data.materials.append(mats["ground"])
    # UV ripetute: una cella della scacchiera = 1 m (l'immagine contiene 2×2 celle).
    uv = obj.data.uv_layers.new(name="UVMap")
    repeat = GROUND_SIZE / 2
    for loop, (u, v) in zip(uv.data, [(0, 0), (repeat, 0), (repeat, repeat), (0, repeat)]):
        loop.uv = (u, v)
    collider(box("COL_ground", (GROUND_SIZE, GROUND_SIZE, 0.2), (0, 0, -0.1), collision), "concrete")


def quarter_profile(segments: int):
    """Profilo (y, z) del quarter: arco di cerchio fino all'altezza indicata, poi il deck."""
    r, h = QUARTER["radius"], QUARTER["height"]
    end_angle = math.acos((r - h) / r)  # angolo in cima alla curva
    profile = []
    for i in range(segments + 1):
        a = end_angle * i / segments
        profile.append((r * math.sin(a), r - r * math.cos(a)))
    top_y = profile[-1][0]
    profile.append((top_y + QUARTER["deck"], h))  # fine del deck
    profile.append((top_y + QUARTER["deck"], 0.0))  # retro, fino a terra
    return profile


def extrude_profile(name, profile, width, offset_y, col, mat=None) -> bpy.types.Object:
    """Estrude un profilo chiuso (y, z) lungo X, centrato in x = 0."""
    n = len(profile)
    verts = [(x, offset_y + y, z) for x in (-width / 2, width / 2) for (y, z) in profile]
    faces = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
    faces.append((n - 1, 0, n, 2 * n - 1))  # fondo
    faces.append(tuple(range(n - 1, -1, -1)))  # fianco sinistro
    faces.append(tuple(range(n, 2 * n)))  # fianco destro
    obj = mesh_object(name, verts, faces, col)
    # Normali verso l'esterno, qualunque sia l'ordine dei vertici
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    if mat:
        obj.data.materials.append(mat)
    return obj


def build_quarter(visual, collision, grind, mats) -> None:
    w, y0 = QUARTER["width"], QUARTER["y"]
    extrude_profile("quarter", quarter_profile(QUARTER["segments"]), w, y0, visual, mats["concrete"])
    # Collisione con meno segmenti: più leggera, stessa forma
    collider(extrude_profile("COL_quarter", quarter_profile(8), w, y0, collision), "concrete")
    top_y = y0 + quarter_profile(1)[1][0]
    grind_line("GRIND_quarter_coping", [(-w / 2, top_y, QUARTER["height"]), (w / 2, top_y, QUARTER["height"])], grind, "concrete", "coping")


def build_rail(visual, collision, grind, mats) -> None:
    length, h, d, x, y = RAIL["length"], RAIL["height"], RAIL["diameter"], RAIL["x"], RAIL["y"]
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=d / 2, depth=length, location=(x, y, h))
    tube = bpy.context.object
    tube.name = "rail"
    tube.rotation_euler = (math.radians(90), 0, 0)  # lungo l'asse Y
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    tube.data.materials.append(mats["metal"])
    for col in tube.users_collection:
        col.objects.unlink(tube)
    visual.objects.link(tube)
    for end in (-1, 1):
        box(f"rail_leg_{'a' if end < 0 else 'b'}", (0.05, 0.05, h), (x, y + end * (length / 2 - 0.4), h / 2), visual, mats["metal"])
    collider(box("COL_rail", (d, length, d), (x, y, h), collision), "metal")
    grind_line("GRIND_rail", [(x, y - length / 2, h + d / 2), (x, y + length / 2, h + d / 2)], grind, "metal", "rail")


def build_ledge(visual, collision, grind, mats) -> None:
    length, h, depth, x, y = LEDGE["length"], LEDGE["height"], LEDGE["depth"], LEDGE["x"], LEDGE["y"]
    box("ledge", (depth, length, h), (x, y, h / 2), visual, mats["concrete"])
    collider(box("COL_ledge", (depth, length, h), (x, y, h / 2), collision), "concrete")
    # Un solo oggetto con due linee: i due spigoli superiori del ledge
    points, edges = [], []
    for side in (-1, 1):
        start = len(points)
        points += [(x + side * depth / 2, y - length / 2, h), (x + side * depth / 2, y + length / 2, h)]
        edges.append((start, start + 1))
    obj = mesh_object("GRIND_ledge", points, [], grind, edges)
    obj["surface"] = "concrete"
    obj["kind"] = "ledge"
    obj.hide_render = True


def build_spawn(markers) -> None:
    spawn = bpy.data.objects.new("SPAWN_start", None)
    spawn.empty_display_type = "SINGLE_ARROW"
    spawn.location = (0, -6, 0)
    spawn.rotation_euler = (math.radians(-90), 0, 0)  # freccia (Z dell'empty) verso +Y, cioè verso il quarter
    markers.objects.link(spawn)


def main() -> None:
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    out_dir = os.path.abspath(args[0] if args else "assets-src/locations/test-park")
    os.makedirs(out_dir, exist_ok=True)

    reset_scene()
    bpy.context.scene.unit_settings.system = "METRIC"
    visual, collision, grind, markers = (collection(n) for n in ("visual", "collision", "grind", "markers"))
    mats = {
        "ground": checker_material(),
        "concrete": material("concrete", (0.62, 0.62, 0.6)),
        "metal": material("metal", (0.55, 0.57, 0.6), roughness=0.35, metallic=1.0),
    }

    build_ground(visual, collision, mats)
    build_quarter(visual, collision, grind, mats)
    build_rail(visual, collision, grind, mats)
    build_ledge(visual, collision, grind, mats)
    build_spawn(markers)

    blend_path = os.path.join(out_dir, "test-park.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[build] salvato {blend_path}")
    export_glb(os.path.join(out_dir, "export", "test-park.glb"))


if __name__ == "__main__":
    main()
