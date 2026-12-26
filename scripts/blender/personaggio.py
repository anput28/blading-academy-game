"""Strumenti comuni dei personaggi stilizzati (ADR 0015): dal corpo comune ai pezzi intercambiabili.

Il corpo comune è quello di MakeHuman (CC0) con lo scheletro di Nico (crea_nico.py): stesse ossa e
stessi nomi, da cui dipendono animazioni e corpo inerte. Ogni pezzo è un oggetto a sé, a tinta unita
(colore nei vertici), con i pesi delle ossa già pronti. Chi compone un personaggio li unisce alla fine.
"""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crea_nico as N  # noqa: E402
import nico_pose  # noqa: E402
from finitura import linear_color, vertex_color_material  # noqa: E402

V = Vector
MAX_BONES = 4  # ossa per vertice, il massimo che il gioco usa


# --- Pezzi ---------------------------------------------------------------------------------------


def paint(obj, color):
    """Tinta unita nei vertici: tutto il personaggio usa un solo materiale."""
    mesh = obj.data
    old = mesh.color_attributes.get("Color")
    if old:
        mesh.color_attributes.remove(old)
    layer = mesh.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
    layer.data.foreach_set("color", [*linear_color(color), 1.0] * len(mesh.loops))


def rigid(obj, weights):
    """weights: {osso: peso} uguale per tutti i vertici, oppure funzione(punto) -> {osso: peso}."""
    for v in obj.data.vertices:
        for bone, w in (weights(v.co) if callable(weights) else weights).items():
            if w > 0:
                group = obj.vertex_groups.get(bone) or obj.vertex_groups.new(name=bone)
                group.add([v.index], w, "REPLACE")
    return obj


def piece(name, bm, color, weights, smooth=True):
    """Un pezzo semplice, dai volumi al colore."""
    obj = rigid(N.mesh_object(name, bm, None, smooth), weights)
    paint(obj, color)
    return obj


def merge_bm(*bms):
    out = bmesh.new()
    for bm in bms:
        mesh = bpy.data.meshes.new("tmp")
        bm.to_mesh(mesh)
        bm.free()
        out.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)
    return out


def ellipse(center, rx, ry, segs=32, power=2.3):
    return N.ring_points(center, V((1, 0, 0)), V((0, 1, 0)), rx, ry, segs, power)


def ramp(x, points):
    """Curva morbida per punti (x crescente)."""
    if x <= points[0][0]:
        return points[0][1]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * N.smoothstep(x0, x1, x)
    return points[-1][1]


def triangles(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def decimate(obj, target):
    count = triangles(obj)
    if count > target:
        obj.modifiers.new("d", "DECIMATE").ratio = target / count
        N.bake_modifiers(obj)


# --- Pesi ----------------------------------------------------------------------------------------


def weights_of(obj):
    names = {g.index: g.name for g in obj.vertex_groups}
    return [{names[g.group]: g.weight for g in v.groups} for v in obj.data.vertices]


def set_weights(obj, weights):
    """Scrive i pesi: al massimo quattro ossa per vertice, somma 1."""
    obj.vertex_groups.clear()
    for i, bones in enumerate(weights):
        top = sorted(bones.items(), key=lambda t: -t[1])[:MAX_BONES]
        total = sum(w for _, w in top) or 1
        for bone, w in top:
            group = obj.vertex_groups.get(bone) or obj.vertex_groups.new(name=bone)
            group.add([i], w / total, "REPLACE")


def spread_weights(obj, weights, passes):
    """Ammorbidisce i pesi lungo gli spigoli: il tessuto si piega in un tratto ampio, non in un punto."""
    near = [[] for _ in weights]
    for e in obj.data.edges:
        a, b = e.vertices
        near[a].append(b)
        near[b].append(a)
    for _ in range(passes):
        new = []
        for i, bones in enumerate(weights):
            mixed = {k: w * 0.5 for k, w in bones.items()}
            for j in near[i]:
                for k, w in weights[j].items():
                    mixed[k] = mixed.get(k, 0) + 0.5 * w / len(near[i])
            new.append(mixed)
        weights = new
    return weights


def follow(obj, *sources):
    """Gli stessi pesi del punto più vicino dei pezzi indicati: bordi e polsini si muovono con il tessuto."""
    points = [(v.co, w) for source in sources for v, w in zip(source.data.vertices, weights_of(source))]
    tree = KDTree(len(points))
    for i, (co, _) in enumerate(points):
        tree.insert(co, i)
    tree.balance()
    out = []
    for v in obj.data.vertices:
        mixed = {}
        for _, i, d in tree.find_n(v.co, 4):
            for k, w in points[i][1].items():
                mixed[k] = mixed.get(k, 0) + w / (d + 1e-3)
        out.append(mixed)
    set_weights(obj, out)
    return obj


def garment(name, volumes, color, human, tris, bone_of, adjust=None, apart=None, smooth=10, passes=8):
    """Un vestito: unisce i volumi in una forma sola, liscia, con i pesi del corpo che sta sotto.

    bone_of(punto, osso) -> osso da usare al suo posto, oppure None per toglierlo.
    adjust(punto, pesi) -> pesi corretti, alla fine.
    apart(z) -> metri di cui allontanare destra e sinistra mentre si unisce: due gambe vicine non si fondono.
    """
    def move_sides(sign):
        for v in obj.data.vertices:
            v.co.x += sign * math.copysign(apart(v.co.z), v.co.x)

    obj = N.mesh_object(name, merge_bm(*volumes))
    if apart:
        move_sides(1)
    m = obj.modifiers.new("r", "REMESH")
    m.mode, m.voxel_size, m.use_smooth_shade = "VOXEL", 0.012, True
    m = obj.modifiers.new("s", "SMOOTH")
    m.factor, m.iterations = 0.5, smooth
    N.bake_modifiers(obj)
    # griglia regolare di quadrati: piegandosi fa onde pulite, con i triangoli sparsi di DECIMATE farebbe grinze
    m = obj.modifiers.new("g", "REMESH")
    m.mode, m.voxel_size, m.use_smooth_shade = "VOXEL", math.sqrt(2.3 * sum(p.area for p in obj.data.polygons) / tris), True
    m = obj.modifiers.new("s", "SMOOTH")
    m.factor, m.iterations = 0.5, 2
    N.bake_modifiers(obj)
    if apart:
        move_sides(-1)
    obj.data.shade_smooth()
    for g in human.vertex_groups:
        obj.vertex_groups.new(name=g.name)
    m = obj.modifiers.new("w", "DATA_TRANSFER")
    m.object, m.use_vert_data, m.data_types_verts, m.vert_mapping = human, True, {"VGROUP_WEIGHTS"}, "POLYINTERP_NEAREST"
    N.apply_modifier(obj, "w")
    weights = []
    for v, bones in zip(obj.data.vertices, weights_of(obj)):
        kept = {}
        for bone, w in bones.items():
            target = bone_of(v.co, bone)
            if target:
                kept[target] = kept.get(target, 0) + w
        weights.append(kept)
    weights = spread_weights(obj, weights, passes)
    if adjust:
        weights = [adjust(v.co, bones) for v, bones in zip(obj.data.vertices, weights)]
    set_weights(obj, weights)
    paint(obj, color)
    return obj


# --- Testa ---------------------------------------------------------------------------------------


class Head:
    """La testa del corpo comune, semplificata: una superficie chiusa e liscia, da cui si ritagliano
    barba, capelli, sopracciglia, occhi e labbra come forme piene dal bordo netto.

    Misure e campi (`patch`) sono nella testa a riposo; `scale` la ingrandisce solo alla fine.
    """

    def __init__(self, human, rig, eyes, scale):
        bones = rig.data.bones
        neck, head = bones["neck_01"].head_local, bones["head"].head_local
        zs = [v.co.z for v in eyes.data.vertices]
        xs = [abs(v.co.x) for v in eyes.data.vertices]
        self.eye_z, self.eye_x = (min(zs) + max(zs)) / 2, (min(xs) + max(xs)) / 2
        self.pivot, self.scale = V((0, neck.y, head.z - 0.01)), scale
        self.center = V((0, head.y - 0.012, self.eye_z))
        bm = bmesh.new()
        bm.from_mesh(human.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < neck.z - 0.02], context="VERTS")
        self.top = max(v.co.z for v in bm.verts)
        bm.from_mesh(eyes.data)
        tree = BVHTree.FromBMesh(bm)
        bm.free()
        # si guarda dal centro verso l'esterno: narici, bocca e palpebre restano chiuse
        self.dense = bmesh.new()
        bmesh.ops.create_icosphere(self.dense, subdivisions=7, radius=1.0)
        for v in self.dense.verts:
            d = v.co.normalized()
            hit = tree.ray_cast(self.center + d * 0.4, -d, 0.4)[0]
            v.co = hit if hit else self.center + d * 0.09
            # sotto la nuca e la mandibola comincia il collo, che è un pezzo a parte: qui la testa ci si infila dentro
            inside = N.smoothstep(0.078, 0.100, self.eye_z - v.co.z) * N.smoothstep(-0.105, -0.080, v.co.y)
            v.co.x *= 1 - 0.55 * inside
            v.co.y += (neck.y - 0.012 - v.co.y) * 0.45 * inside
        for _ in range(14):
            bmesh.ops.smooth_vert(self.dense, verts=self.dense.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        self.dense.normal_update()
        self.surface = BVHTree.FromBMesh(self.dense)

    def grow(self, p):
        return self.pivot + (p - self.pivot) * self.scale

    def grown(self, bm):
        for v in bm.verts:
            v.co = self.grow(v.co)
        return bm

    def on_surface(self, direction, off=0.0):
        """Il punto della pelle in una direzione dal centro della testa, staccato di `off` metri."""
        d = direction.normalized()
        return self.surface.ray_cast(self.center + d * 0.4, -d, 0.4)[0] + d * off

    def skin(self, color, tris):
        obj = piece("testa", self.grown(self.dense.copy()), color, {})
        decimate(obj, tris)
        obj.data.shade_smooth()
        return rigid(obj, {"head": 1})

    def patch(self, name, field, color, thickness, tris, soft=0.006):
        """Una forma piena appoggiata alla pelle dove field(punto) > 0 (circa la distanza dal bordo, in metri).

        Il bordo segue la curva field = 0, senza denti; lo spessore cresce in `soft` metri.
        """
        bm = self.dense.copy()
        value = {v: field(v.co) for v in bm.verts}
        far = [v for v in bm.verts if value[v] <= 0 and all(value[e.other_vert(v)] <= 0 for e in v.link_edges)]
        bmesh.ops.delete(bm, geom=far, context="VERTS")
        cut = set()
        for e in list(bm.edges):
            a, b = e.verts
            fa, fb = value[a], value[b]
            if (fa > 0) != (fb > 0):
                _, new = bmesh.utils.edge_split(e, a, fa / (fa - fb))
                value[new] = 0.0
                cut.add(new)
        for f in list(bm.faces):
            on = [v for v in f.verts if v in cut]
            if len(on) == 2 and not bm.edges.get(on):
                bmesh.utils.face_split(f, *on)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if value[v] <= 0 and v not in cut], context="VERTS")
        bmesh.ops.triangulate(bm, faces=bm.faces)
        for v in bm.verts:
            v.co += v.normal * (0.0008 + (thickness - 0.0008) * N.smoothstep(0, soft, value[v]))
        obj = piece(name, self.grown(bm), color, {})
        decimate(obj, tris)
        obj.data.shade_smooth()
        return rigid(obj, {"head": 1})


# --- Unione ed esportazione ----------------------------------------------------------------------


def add_half_bones(rig):
    """Un osso intermedio per anca e ginocchio, che ruota sempre di metà rispetto all'articolazione: il tessuto si piega
    in una curva invece che in uno spigolo. Nel corpo inerte lo muove il gioco (Avatar.followJoints)."""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    edit = rig.data.edit_bones
    pairs = [(f"{half}_half_{s}", f"{bone}_{s}") for half, bone in (("hip", "thigh"), ("knee", "calf")) for s in ("l", "r")]
    for half, bone in pairs:
        source, new = edit[bone], edit.new(half)
        new.head, new.tail, new.roll, new.parent = source.head.copy(), source.tail.copy(), source.roll, source.parent
    bpy.ops.object.mode_set(mode="OBJECT")
    for half, bone in pairs:
        rig.pose.bones[half].rotation_mode = "QUATERNION"
        c = rig.pose.bones[half].constraints.new("COPY_ROTATION")
        c.target, c.subtarget, c.influence = rig, bone, 0.5
        c.target_space = c.owner_space = "LOCAL"
    N.update()


def share_joint(k):
    """Pesi (prima, osso intermedio, dopo) attraverso un'articolazione, con k da 0 a 1."""
    return (1 - k) ** 2, 2 * k * (1 - k), k * k


def attach(objects, rig):
    material = bpy.data.materials.get("tinte") or vertex_color_material("tinte")
    for obj in objects:
        obj.data.materials.clear()
        obj.data.materials.append(material)
        obj.data.color_attributes.active_color = obj.data.color_attributes["Color"]
        obj.parent = rig
        obj.modifiers.clear()
        obj.modifiers.new("scheletro", "ARMATURE").object = rig


def open_arms(pose, degrees):
    """La stessa posa con le braccia più aperte, a (sinistra, destra) gradi."""
    out = dict(pose)
    for side, sign, angle in (("L", -1, degrees[0]), ("R", 1, degrees[1])):
        x, y, z = pose.get(f"upper_arm.{side}", (0, 0, 0))
        out[f"upper_arm.{side}"] = (x, y + sign * angle, z)
    return out


def build_clips(rig, clips, arms):
    """Le animazioni di Nico (nico_pose.py), solo quelle richieste.

    arms: {animazione: (sinistra, destra)}, di quanti gradi aprire le braccia perché le maniche larghe non entrino nelle cosce.
    """
    make = nico_pose.make_action

    def wanted(arm, name, keys, period=0, **options):
        if name in clips:
            make(arm, name, [(f, open_arms(pose, arms.get(name, (0, 0)))) for f, pose in keys], period, **options)
    nico_pose.make_action = wanted
    try:
        nico_pose.build_animations(rig)
    finally:
        nico_pose.make_action = make
    missing = set(clips) - {a.name for a in bpy.data.actions}
    if missing:
        raise RuntimeError(f"animazioni non trovate: {sorted(missing)}")


def rest_on_ground(rig, objects, clip, contact=0):
    """Alza o abbassa il corpo in ogni fotogramma perché il suo punto più basso, vestiti compresi, stia a terra (z = 0).

    contact: il fotogramma in cui tocca terra; prima è in aria, e si alza soltanto se affonderebbe.
    """
    action = bpy.data.actions[clip]
    rig.animation_data.action = action
    rig.animation_data.action_slot = action.slots[0]
    frames = range(int(action.frame_end) + 1)
    lows = []
    for frame in frames:
        bpy.context.scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        lows.append(min((obj.matrix_world @ v.co).z for obj in objects for v in obj.evaluated_get(graph).data.vertices))
    for frame, low in zip(frames, lows):
        bpy.context.scene.frame_set(frame)
        up = V((0, 0, -low if frame >= contact else max(0.0, -low)))
        for name in ("pelvis", "foot_ik_l", "foot_ik_r"):
            bone = rig.pose.bones[name]
            bone.location += rig.data.bones[name].matrix_local.to_3x3().inverted() @ up
            bone.keyframe_insert("location", frame=frame)
    print(f"[{clip}] corretto in altezza da {-max(lows) * 100:.1f} a {-min(lows) * 100:.1f} cm")


def reset_pose(rig):
    rig.animation_data.action = None
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    N.update()


def export(objects, name, glb):
    """Unisce i pezzi in una mesh sola, con un solo materiale, e scrive il GLB."""
    body = N.join_all(objects, name)
    os.makedirs(os.path.dirname(os.path.abspath(glb)), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=os.path.abspath(glb), export_format="GLB", export_yup=True, export_apply=True,
        export_skins=True, export_def_bones=True, export_animations=True, export_animation_mode="ACTIONS",
        export_force_sampling=True, export_optimize_animation_size=False, export_anim_slide_to_zero=True,
        export_reset_pose_bones=True, export_cameras=False, export_lights=False, export_materials="EXPORT",
        export_vertex_color="MATERIAL", export_texcoords=False)
    print(f"[{name}] scritto {glb}: {triangles(body)} triangoli, {os.path.getsize(glb) / 1024:.0f} KB")
