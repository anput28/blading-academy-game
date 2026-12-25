"""Grafica finita di un luogo (ADR 0015): poche mesh già unite, con i colori nei vertici.

Le tinte unite stanno nei vertici, così un solo materiale veste tutto. Le immagini (graffiti, rete)
restano fuori dal file 3D: il materiale ne porta il nome nella proprietà `image` (ADR 0004).
"""

import math

import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree


def linear_color(code: str) -> tuple:
    """Da "#RRGGBB" ai valori lineari usati da Blender e glTF."""
    channels = (int(code[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)


WHITE = (1.0, 1.0, 1.0)


def vertex_color_material(name: str, image: str | None = None, alpha: float = 1.0, double_sided: bool = False) -> bpy.types.Material:
    """Materiale che prende il colore dai vertici; `image` è l'immagine esterna che lo moltiplica."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    color = mat.node_tree.nodes.new("ShaderNodeVertexColor")
    color.layer_name = "Color"
    mat.node_tree.links.new(color.outputs["Color"], bsdf.inputs["Base Color"])
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        mat.surface_render_method = "BLENDED"
    if image:
        mat["image"] = image
    return mat


class Batch:
    """Una mesh unita: raccoglie facce da più oggetti, con normale, colore e uv per ogni angolo."""

    def __init__(self):
        self.verts, self.faces, self.normals, self.colors, self.uvs = [], [], [], [], []

    def add(self, points, normals, color, uvs) -> None:
        start = len(self.verts)
        self.verts += points
        self.faces.append(range(start, start + len(points)))
        self.normals += normals
        self.colors += [(*color, 1.0)] * len(points)
        self.uvs += uvs

    def build(self, name: str, mat, col) -> bpy.types.Object:
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts, [], [tuple(f) for f in self.faces])
        mesh.materials.append(mat)
        colors = mesh.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
        colors.data.foreach_set("color", [c for color in self.colors for c in color])
        uv = mesh.uv_layers.new(name="UVMap")
        uv.uv.foreach_set("vector", [c for pair in self.uvs for c in pair])
        mesh.normals_split_custom_set(self.normals)
        obj = bpy.data.objects.new(name, mesh)
        col.objects.link(obj)
        return obj


def corners_of(objects):
    """Per ogni faccia degli oggetti: (oggetto, faccia, punti, normali degli angoli)."""
    for obj in objects:
        mesh = obj.data
        for poly in mesh.polygons:
            points = [obj.matrix_world @ mesh.vertices[v].co for v in poly.vertices]
            yield obj, poly, points, [Vector(mesh.corner_normals[i].vector) for i in poly.loop_indices]


def smooth(faces, max_angle: float) -> None:
    """Fonde le normali degli angoli che si toccano e differiscono meno di `max_angle` gradi.

    Vale anche tra oggetti diversi: rampe dritte e angoli stondati diventano un'unica curva,
    mentre gli spigoli veri restano netti. Modifica le liste di normali in `faces`.
    """
    corners = [(point, normals, i, normals[i].copy()) for *_, points, normals in faces for i, point in enumerate(points)]
    tree = KDTree(len(corners))
    for k, (point, *_) in enumerate(corners):
        tree.insert(point, k)
    tree.balance()
    limit = math.cos(math.radians(max_angle))
    for point, normals, i, own in corners:
        near = (corners[k][3] for _, k, _ in tree.find_range(point, 1e-3))
        normals[i] = sum((other for other in near if own.dot(other) > limit), Vector()).normalized()
