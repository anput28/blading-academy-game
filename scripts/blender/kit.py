"""Funzioni comuni agli script che costruiscono i luoghi (ADR 0004).

Geometria in metri, Z in alto. Le forme sono costruite direttamente con i dati
della mesh (niente operatori), così gli script girano anche con Blender in background.
"""

import math

import bmesh
import bpy


# --- Scena e collezioni --------------------------------------------------------
def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"


def collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def material(name: str, color: tuple, roughness: float = 0.8, metallic: float = 0.0, alpha: float = 1.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
    return mat


# --- Mesh ----------------------------------------------------------------------
def mesh_object(name: str, verts, faces, col, edges=(), mat=None) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], list(edges), [tuple(f) for f in faces])
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    return obj


def fix_normals(obj: bpy.types.Object) -> bpy.types.Object:
    """Normali verso l'esterno, qualunque sia l'ordine dei vertici."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def box(name, size, center, col, mat=None) -> bpy.types.Object:
    sx, sy, sz = (s / 2 for s in size)
    cx, cy, cz = center
    verts = [(cx + x * sx, cy + y * sy, cz + z * sz) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
    faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    return mesh_object(name, verts, faces, col, mat=mat)


def box_between(name, lo, hi, col, mat=None) -> bpy.types.Object:
    """Scatola tra due angoli opposti (x, y, z)."""
    size = tuple(h - l for l, h in zip(lo, hi))
    center = tuple((h + l) / 2 for l, h in zip(lo, hi))
    return box(name, size, center, col, mat)


def prism(name, profile, a, b, normal, col, mat=None) -> bpy.types.Object:
    """Estrude un profilo chiuso (s, z) da `a` a `b` (punti in pianta, z = 0).

    `s` è la distanza in pianta lungo `normal` (vettore unitario orizzontale).
    """
    n = len(profile)
    verts = []
    for (px, py) in (a, b):
        for (s, z) in profile:
            verts.append((px + normal[0] * s, py + normal[1] * s, z))
    faces = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
    faces.append((n - 1, 0, n, 2 * n - 1))
    faces.append(tuple(range(n - 1, -1, -1)))
    faces.append(tuple(range(n, 2 * n)))
    return fix_normals(mesh_object(name, verts, faces, col, mat=mat))


def extrude_up(name, outline, z0, z1, col, mat=None) -> bpy.types.Object:
    """Estrude in verticale un poligono in pianta [(x, y)] da z0 a z1 (anche concavo)."""
    n = len(outline)
    verts = [(x, y, z0) for (x, y) in outline] + [(x, y, z1) for (x, y) in outline]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return fix_normals(mesh_object(name, verts, faces, col, mat=mat))


def tube(name, points, radius, col, mat=None, sides: int = 12) -> bpy.types.Object:
    """Tubo a sezione tonda lungo una polilinea orizzontale (es. un coping che gira attorno a un angolo)."""
    verts, faces = [], []
    for i, (x, y, z) in enumerate(points):
        a = points[max(i - 1, 0)]
        b = points[min(i + 1, len(points) - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length, dx / length  # perpendicolare orizzontale
        for k in range(sides):
            angle = 2 * math.pi * k / sides
            u, v = math.cos(angle) * radius, math.sin(angle) * radius
            verts.append((x + nx * u, y + ny * u, z + v))
    for i in range(len(points) - 1):
        a, b = sides * i, sides * (i + 1)
        for k in range(sides):
            faces.append((a + k, a + (k + 1) % sides, b + (k + 1) % sides, b + k))
    caps = [tuple(range(sides - 1, -1, -1)), tuple(range(sides * (len(points) - 1), sides * len(points)))]
    obj = fix_normals(mesh_object(name, verts, faces + caps, col, mat=mat))
    for poly in obj.data.polygons[: len(faces)]:  # fianchi lisci, tappi piatti
        poly.use_smooth = True
    return obj


def revolve(name, curve, center, angle_from, angle_to, steps, col, mat=None) -> bpy.types.Object:
    """Ruota una curva (s, z) attorno all'asse verticale in `center`: angoli arrotondati delle rampe.

    La curva parte da s = 0 (sull'asse) e scende a z = 0; la base è chiusa.
    """
    cx, cy = center
    verts = [(cx, cy, curve[0][1])]  # punto sull'asse, in cima
    ring = len(curve) - 1
    for k in range(steps + 1):
        t = angle_from + (angle_to - angle_from) * k / steps
        c, s_ = math.cos(t), math.sin(t)
        for (s, z) in curve[1:]:
            verts.append((cx + c * s, cy + s_ * s, z))
    base = len(verts)
    verts.append((cx, cy, 0.0))
    faces = []
    for k in range(steps):
        r0, r1 = 1 + k * ring, 1 + (k + 1) * ring
        faces.append((0, r0, r1))
        for i in range(ring - 1):
            faces.append((r0 + i, r0 + i + 1, r1 + i + 1, r1 + i))
        faces.append((base, r1 + ring - 1, r0 + ring - 1))  # base
    # fianchi
    for k, sign in ((0, 1), (steps, -1)):
        r = 1 + k * ring
        side = [0] + [r + i for i in range(ring)] + [base]
        faces.append(tuple(side if sign > 0 else reversed(side)))
    return fix_normals(mesh_object(name, verts, faces, col, mat=mat))


# --- Profili delle rampe (s = distanza dal bordo del deck, z = altezza) -------------
def quarter_curve(height: float, radius: float, segments: int):
    """Curva di un quarter: dal coping (s = 0, z = h) fino a terra."""
    run = math.sqrt(radius**2 - (radius - height) ** 2)
    pts = []
    for i in range(segments + 1):
        s = run * i / segments
        pts.append((s, radius - math.sqrt(radius**2 - (run - s) ** 2)))
    pts[-1] = (run, 0.0)
    return pts


def bank_curve(height: float, run: float):
    return [(0.0, height), (run, 0.0)]


def closed(curve):
    """Chiude una curva rampa (dal deck a terra) con il retro verticale."""
    return [*curve, (0.0, 0.0)]


def run_of(curve) -> float:
    return curve[-1][0]


# --- Ruoli (ADR 0004) --------------------------------------------------------------
def collider(obj: bpy.types.Object, surface: str) -> bpy.types.Object:
    obj["surface"] = surface
    obj.display_type = "WIRE"
    obj.hide_render = True
    return obj


def grind_lines(name: str, chains, col, surface: str, kind: str) -> bpy.types.Object:
    """Una o più polilinee (catene di punti) in un solo oggetto di soli spigoli."""
    verts, edges = [], []
    for chain in chains:
        start = len(verts)
        verts += [tuple(p) for p in chain]
        edges += [(start + i, start + i + 1) for i in range(len(chain) - 1)]
    obj = mesh_object(name, verts, [], col, edges)
    obj["surface"] = surface
    obj["kind"] = kind
    obj.hide_render = True
    return obj


def spawn(name: str, location, heading_deg: float, col) -> bpy.types.Object:
    """Empty di partenza; heading 0 = verso +Y, positivo in senso antiorario."""
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = "SINGLE_ARROW"
    obj.location = location
    # La freccia (Z locale) va portata in orizzontale: prima verso +Y, poi ruotata attorno a Z.
    obj.rotation_euler = (math.radians(-90), 0, math.radians(heading_deg))
    col.objects.link(obj)
    return obj


def join_by_material(col: bpy.types.Collection, prefix: str) -> None:
    """Unisce gli oggetti di una collezione per materiale: meno draw call nel gioco."""
    groups: dict[str, list] = {}
    for obj in list(col.objects):
        if obj.type != "MESH" or not obj.data.materials:
            continue
        groups.setdefault(obj.data.materials[0].name, []).append(obj)
    for mat_name, objs in groups.items():
        if len(objs) < 2:
            continue
        with bpy.context.temp_override(active_object=objs[0], selected_editable_objects=objs, selected_objects=objs):
            bpy.ops.object.join()
        objs[0].name = f"{prefix}_{mat_name}"
