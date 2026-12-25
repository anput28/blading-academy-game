"""PROTOTIPO (branch prototype/stile): primo Angelo semplificato secondo l'ADR 0015.

Corpo MakeHuman, scheletro e animazioni di Nico (crea_nico.py, nico_pose.py); sopra, forme piene
a tinte unite: testa liscia, barba, casco, felpa larga, jeans larghi, polsiere, pattini.
Da buttare dopo la scelta dello stile: serve a giudicare i colori con una figura credibile.

    blender -b --python scripts/blender/prototipo_angelo.py -- <out.blend> <out.glb> [cartella-anteprime]
"""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crea_nico as N  # noqa: E402
import nico_pose  # noqa: E402

V = Vector
N.MACRO.update(age=0.45, muscle=0.45, weight=0.36, height=0.5, proportions=0.7)
HEAD_SCALE = 1.14
# solo le animazioni che il gioco usa già (characterAnimation.ts)
USED = {"idle", "glide_slow", "glide_fast", "glide_fakie", "push", "push_fakie", "brake", "brake_fakie", "jump_charge",
        "jump_charge_fakie", "air", "air_fakie", "land_impact", "land_recover", "soul"}
COLORS = {"pelle": "C98F6B", "felpa": "E8483A", "jeans": "23242B", "nero": "17181C", "barba": "2B1D18", "occhi": "120E0E",
          "bocca": "8F5547", "ruote": "D9D4C8", "telaio": "33353D"}
PARTS = []


def rigid(obj, weights):
    """weights: {osso: peso} uguale per tutti i vertici, oppure funzione(co) -> {osso: peso}."""
    for v in obj.data.vertices:
        for bone, w in (weights(v.co) if callable(weights) else weights).items():
            if w > 0:
                g = obj.vertex_groups.get(bone) or obj.vertex_groups.new(name=bone)
                g.add([v.index], w, "REPLACE")
    PARTS.append(obj)
    return obj


def part(name, bm, mat, weights, smooth=True):
    return rigid(N.mesh_object(name, bm, N.MAT[mat], smooth), weights)


def ellipse(c, rx, ry, segs=28, power=2.3):
    return N.ring_points(c, V((1, 0, 0)), V((0, 1, 0)), rx, ry, segs, power)


def merge_bm(*bms):
    out = bmesh.new()
    for bm in bms:
        me = bpy.data.meshes.new("tmp")
        bm.to_mesh(me)
        bm.free()
        out.from_mesh(me)
        bpy.data.meshes.remove(me)
    return out


def garment(name, bm, mat, human, tris, voxel=0.014, smooth=14):
    """Unisce i volumi in una forma sola, liscia; i pesi vengono dal corpo sotto."""
    obj = N.mesh_object(name, bm, N.MAT[mat])
    m = obj.modifiers.new("r", "REMESH")
    m.mode, m.voxel_size, m.use_smooth_shade = "VOXEL", voxel, True
    m = obj.modifiers.new("s", "SMOOTH")
    m.factor, m.iterations = 0.5, smooth
    N.bake_modifiers(obj)
    n = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    obj.modifiers.new("d", "DECIMATE").ratio = min(1, tris / n)
    N.bake_modifiers(obj)
    obj.data.materials.clear()
    obj.data.materials.append(N.MAT[mat])
    obj.data.shade_smooth()
    for g in human.vertex_groups:
        obj.vertex_groups.new(name=g.name)
    m = obj.modifiers.new("w", "DATA_TRANSFER")
    m.object, m.use_vert_data, m.data_types_verts, m.vert_mapping = human, True, {"VGROUP_WEIGHTS"}, "POLYINTERP_NEAREST"
    N.apply_modifier(obj, "w")
    return obj


def clean_weights(obj, rename, passes=3):
    """rename(co, osso) -> osso (o None per togliere). Poi ammorbidisce lungo gli spigoli e tiene 4 ossa."""
    names = {g.index: g.name for g in obj.vertex_groups}
    w = []
    for v in obj.data.vertices:
        d = {}
        for g in v.groups:
            b = rename(v.co, names[g.group])
            if b:
                d[b] = d.get(b, 0) + g.weight
        w.append(d)
    near = [[] for _ in w]
    for e in obj.data.edges:
        a, b = e.vertices
        near[a].append(b)
        near[b].append(a)
    for _ in range(passes):
        new = []
        for i, d in enumerate(w):
            s = {k: x * 0.5 for k, x in d.items()}
            for j in near[i]:
                for k, x in w[j].items():
                    s[k] = s.get(k, 0) + 0.5 * x / len(near[i])
            new.append(s)
        w = new
    obj.vertex_groups.clear()
    for i, d in enumerate(w):
        top = sorted(d.items(), key=lambda t: -t[1])[:4]
        total = sum(x for _, x in top) or 1
        for k, x in top:
            g = obj.vertex_groups.get(k) or obj.vertex_groups.new(name=k)
            g.add([i], x / total, "REPLACE")
    PARTS.append(obj)


def build(human, rig, eyes):
    B = {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in rig.data.bones}
    is_bone = {b.name for b in rig.data.bones}
    neck = B["neck_01"][0]
    sh = B["upperarm_l"][0]
    hip = B["thigh_l"][0]
    print("[angelo] collo", neck, "spalla", sh, "anca", hip, "testa", B["head"])

    # --- testa: sfera proiettata sul viso, così è liscia e chiusa
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    bm = bmesh.new()
    bm.from_mesh(human.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < neck.z - 0.02], context="VERTS")
    top = max(v.co.z for v in bm.verts)
    me = bpy.data.meshes.new("t")
    me.from_pydata([], [], [])
    bm.from_mesh(eyes.data)
    tree = BVHTree.FromBMesh(bm)
    head_pts = [v.co.copy() for v in bm.verts]
    bm.free()
    ec = [v.co for v in eyes.data.vertices]
    eye_z = sum(c.z for c in ec) / len(ec)
    eye_x = sum(abs(c.x) for c in ec) / len(ec)
    front = [p for p in head_pts if abs(p.x) < 0.012 and p.y < B["head"][0].y]
    chin_z = eye_z - 0.112
    chin = min((p for p in front if abs(p.z - chin_z) < 0.02), key=lambda p: p.y)
    c = V((0, B["head"][0].y - 0.012, eye_z + 0.0))
    print(f"[angelo] occhi z {eye_z:.3f} x {eye_x:.3f}, cima {top:.3f}, mento {chin}")
    pivot = V((0, neck.y, B["head"][0].z - 0.01))

    def grow(p):
        return pivot + (p - pivot) * HEAD_SCALE

    def surface(d, off=0.0):
        d = d.normalized()
        hit = tree.ray_cast(c + d * 0.4, -d, 0.4)
        return (hit[0] if hit[0] else c + d * 0.09) + d * off

    def head_ball(sub, off=0.0, smooth=3):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
        for v in bm.verts:
            v.co = surface(v.co, off)
        for _ in range(smooth):
            bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        return bm

    def finish(bm):
        for v in bm.verts:
            v.co = grow(v.co)
        return bm

    part("testa", finish(head_ball(4)), "pelle", {"head": 1})
    # naso: un cuneo morbido, basta a dare un profilo
    tip = surface(V((0, -0.09, -0.036)))
    bridge = surface(V((0, -0.09, -0.002)), -0.004)
    part("naso", finish(N.loft(N.tube_rings([bridge, bridge.lerp(tip, 0.6) + V((0, 0.0, 0)), tip + V((0, 0.0015, 0.002)), tip + V((0, 0.004, -0.009))],
                                            [(0.006, 0.006), (0.0085, 0.009), (0.0125, 0.011), (0.009, 0.005)], 14, ref=V((1, 0, 0))), True, True)), "pelle", {"head": 1})

    # --- barba corta e capelli sotto il casco: guscio appena sopra la pelle
    mouth_z = eye_z - 0.070
    nose_z = eye_z - 0.047
    ear_y = c.y + 0.012
    bm = head_ball(6, 0.0, 8)
    bm.normal_update()

    def hairy(p):
        ax = abs(p.x)
        if p.y > ear_y + 0.018:  # nuca
            return p.z > mouth_z + 0.012
        if p.z < chin_z - 0.03:
            return False
        t = max(0.0, min(1.0, (ear_y - p.y) / 0.085))  # 0 all'orecchio, 1 davanti
        line = (eye_z - 0.0) + (mouth_z - 0.004 - eye_z) * min(1.0, t * 1.25) ** 0.7
        if ax < 0.033 and p.y < c.y - 0.05:  # baffi, e pelle libera attorno alla bocca
            lips = (ax / 0.021) ** 2 + ((p.z - mouth_z) / 0.005) ** 2 < 1
            return p.z < nose_z + 0.001 and not lips
        return p.z < line
    keep = {v for v in bm.verts if hairy(v.co)}
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v not in keep], context="VERTS")
    for _ in range(4):  # bordi puliti
        rim = [v for v in bm.verts if v.is_boundary]
        pos = {v: sum((e.other_vert(v).co for e in v.link_edges if e.is_boundary), V()) / max(1, sum(e.is_boundary for e in v.link_edges)) for v in rim}
        for v, p in pos.items():
            v.co = v.co.lerp(p, 0.5)
    for v in bm.verts:
        v.co += (v.co - c).normalized() * (0.0015 if v.is_boundary else 0.005)
    beard = N.mesh_object("barba", finish(bm), N.MAT["barba"])
    beard.modifiers.new("d", "DECIMATE").ratio = 0.16
    N.bake_modifiers(beard)
    rigid(beard, {"head": 1})

    # --- occhi, sopracciglia, bocca
    for s in (-1, 1):
        p = surface(V((s * eye_x, -0.075, 0.0)) + V((0, 0, 0)), 0.0)
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1)
        bmesh.ops.transform(bm, matrix=Matrix.Translation(p + V((0, 0.001, 0))) @ Matrix.Diagonal((0.0085, 0.005, 0.0095, 1)), verts=bm.verts)
        part("occhio", finish(bm), "occhi", {"head": 1})
        arc = [surface(V((s * (eye_x + dx), -0.075, dz)), 0.0035) for dx, dz in ((-0.017, 0.017), (-0.004, 0.0215), (0.010, 0.021), (0.019, 0.015))]
        part("sopracciglio", finish(N.loft(N.tube_rings(arc, [(0.0024, 0.0035), (0.003, 0.0045), (0.0028, 0.004), (0.0015, 0.002)], 8), True, True)), "barba", {"head": 1})
    line = [surface(V((x, -0.085, mouth_z - c.z)), 0.0015) for x in (-0.019, -0.009, 0, 0.009, 0.019)]
    part("bocca", finish(N.loft(N.tube_rings(line, [0.0012, 0.0024, 0.0026, 0.0024, 0.0012], 8), True, True)), "bocca", {"head": 1})

    # --- casco da skate: calotta tonda, più bassa dietro
    hc = V((0, c.y + 0.012, eye_z + 0.028))
    rx, ry, rz = 0.092, 0.112, top + 0.02 - hc.z
    rings = []
    segs = 40
    for j in range(15):
        ring = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)  # sa = -1 davanti
            low = -0.10 if sa < -0.4 else 0.0
            edge = {True: 0.05, False: -0.62}[sa < 0] * abs(sa) ** 1.4 - 0.12 * (1 - abs(sa))
            low = math.asin(max(-0.75, min(0.3, edge)))
            phi = low + (math.pi / 2 - 0.02 - low) * j / 14
            k = 1.0 + 0.05 * math.exp(-((phi - low) / 0.18) ** 2)  # bordo leggermente svasato
            f = abs(math.cos(phi)) ** 0.85
            ring.append(hc + V((rx * ca * f * k, ry * sa * f * k, rz * math.sin(phi))))
        rings.append(ring)
    bm = finish(N.loft(rings, False, True))
    helmet = N.mesh_object("casco", bm, N.MAT["nero"])
    m = helmet.modifiers.new("s", "SOLIDIFY")
    m.thickness, m.offset = 0.012, 1.0
    N.bake_modifiers(helmet)
    helmet.data.shade_smooth()
    rigid(helmet, {"head": 1})
    for s in (-1, 1):  # cinghie
        pts = [V((s * 0.088, c.y - 0.028, eye_z + 0.02)), surface(V((s * 0.075, -0.01, -0.05)), 0.004), surface(V((s * 0.045, -0.02, -0.095)), 0.004),
               surface(V((0, -0.035, -0.115)), 0.005)]
        part("cinghia", finish(N.loft(N.tube_rings(pts, [0.0042] * 4, 8), True, True)), "nero", {"head": 1})

    # --- collo
    pts = [neck + V((0, 0.012, -0.03)), neck.lerp(B["head"][0], 0.5), grow(B["head"][0]) + V((0, -0.005, 0.03))]
    part("collo", N.loft([ellipse(p, 0.056, 0.058, 20, 2) for p in pts], True, True), "pelle",
         lambda co: {"neck_01": 1 - N.smoothstep(neck.z + 0.03, B["head"][0].z + 0.02, co.z), "head": N.smoothstep(neck.z + 0.03, B["head"][0].z + 0.02, co.z)})

    # --- felpa: busto a botte, spalle scese, maniche larghe che si stringono al polsino
    hem = hip.z - 0.045
    y = sh.y
    H = neck.z - hem
    torso = N.loft([ellipse(V((0, y + dy, hem + H * h)), a, b) for h, a, b, dy in (
        (0.0, 0.166, 0.138, 0.012), (0.05, 0.186, 0.158, 0.012), (0.18, 0.186, 0.156, 0.004), (0.45, 0.176, 0.138, -0.008), (0.68, 0.176, 0.128, -0.004),
        (0.84, 0.162, 0.11, 0.006), (0.93, 0.115, 0.086, 0.012), (0.985, 0.078, 0.07, 0.01))], True, True)
    sleeves = []
    for s in ("l", "r"):
        a, e, w = B[f"upperarm_{s}"][0], B[f"lowerarm_{s}"][0], B[f"hand_{s}"][0]
        inner = a + V((-0.05 if s == "l" else 0.05, 0, -0.01))
        pts = [inner, a, a.lerp(e, 0.5), e, e.lerp(w, 0.45), e.lerp(w, 0.72), e.lerp(w, 0.86)]
        sleeves.append(N.loft(N.tube_rings(pts, [0.082, 0.082, 0.076, 0.07, 0.071, 0.07, 0.042], 20), True, True))
    felpa = garment("felpa", merge_bm(torso, *sleeves), "felpa", human, 3800)

    def felpa_bone(co, n):
        if n.startswith(("head", "hand", "thumb", "index", "middle", "ring", "pinky")):
            return "neck_01" if n == "head" else "lowerarm_" + n[-1]
        if n.startswith("thigh"):
            return "pelvis"
        return n if n in is_bone else None
    clean_weights(felpa, felpa_bone, 5)
    # collo della felpa
    ring = [ellipse(V((0, y + 0.004 + d * 0.1, neck.z - 0.008 + d)), r, r, 28, 2) for d, r in ((-0.02, 0.078), (0.0, 0.076), (0.018, 0.071), (0.02, 0.064), (0.0, 0.06))]
    part("girocollo", N.loft(ring), "felpa", {"spine_03": 0.7, "neck_01": 0.3})

    # --- jeans: bacino e due gambe larghe che si accumulano sopra il pattino
    vols = [N.loft([ellipse(V((0, hip.y + 0.004, z)), a, b) for z, a, b in (
        (hip.z + 0.06, 0.125, 0.095), (hip.z + 0.0, 0.15, 0.112), (hip.z - 0.07, 0.165, 0.122), (hip.z - 0.115, 0.12, 0.09))], True, True)]
    for s, sx in (("l", 1), ("r", -1)):
        h, k, a = B[f"thigh_{s}"][0], B[f"calf_{s}"][0], B[f"foot_{s}"][0]
        out = V((0.008 * sx, 0, 0))
        pts = [h + V((0, 0, -0.02)), h.lerp(k, 0.35) + out, h.lerp(k, 0.75) + out, k + out + V((0, -0.004, -0.02)), k.lerp(a, 0.4) + out]
        pts += [V((a.x + 0.004 * sx, a.y + 0.012, z)) for z in (0.41, 0.365, 0.335, 0.30, 0.275)]
        vols.append(N.loft(N.tube_rings(pts, [0.088, 0.092, 0.087, 0.084, 0.084, 0.092, 0.099, 0.09, 0.1, 0.094], 22), True, True))
    jeans = garment("jeans", merge_bm(*vols), "jeans", human, 4600, 0.013, 7)

    def jeans_bone(co, n):
        side = "l" if co.x > 0 else "r"
        if n.startswith(("foot", "ball")):
            return "calf_" + side
        if n.startswith(("thigh", "calf")):
            return n[:-1] + (side if abs(co.x) > 0.02 else n[-1])
        return n if n in ("pelvis", "spine_01") else ("pelvis" if n in is_bone else None)
    clean_weights(jeans, jeans_bone, 5)

    # --- mani e polsiere
    names = {g.index: g.name for g in human.vertex_groups}
    hands = human.copy()
    hands.data = human.data.copy()
    N.link(hands)
    hands.modifiers.clear()
    bm = bmesh.new()
    bm.from_mesh(hands.data)
    dl = bm.verts.layers.deform.active
    fingers = ("hand",) + N.FINGER_PREFIX
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if sum(w for g, w in v[dl].items() if names[g].startswith(fingers)) < 0.5], context="VERTS")
    bm.to_mesh(hands.data)
    bm.free()
    m = hands.modifiers.new("s", "SMOOTH")
    m.factor, m.iterations = 0.4, 2
    N.bake_modifiers(hands)
    hands.modifiers.new("d", "DECIMATE").ratio = 0.45
    N.bake_modifiers(hands)
    hands.data.materials.clear()
    hands.data.materials.append(N.MAT["pelle"])
    hands.data.shade_smooth()
    for g in list(hands.vertex_groups):
        if g.name not in is_bone:
            hands.vertex_groups.remove(g)
    PARTS.append(hands)
    for s in ("l", "r"):
        e, w, t = B[f"lowerarm_{s}"][0], B[f"hand_{s}"][0], B[f"middle_01_{s}"][0]
        pts = [e.lerp(w, 0.7), e.lerp(w, 0.8), w, w.lerp(t, 0.45), w.lerp(t, 0.8)]
        L = (w - e).length
        ax = (w - e).normalized()

        def wrist(co, w=w, ax=ax, s=s):
            k = N.smoothstep(-0.02, 0.02, (co - w).dot(ax))
            return {f"lowerarm_{s}": 1 - k, f"hand_{s}": k}
        part("polsiera", N.loft(N.tube_rings(pts, [(0.036, 0.036), (0.042, 0.04), (0.04, 0.034), (0.026, 0.049), (0.022, 0.05)], 18, ref=V((0, 1, 0))), True, True), "nero", wrist)

    # --- pattini aggressive essenziali
    for s, sx in (("l", 1), ("r", -1)):
        a = B[f"foot_{s}"][0]

        def P(x, y, z):
            return V((a.x + x * sx, a.y + y, z))
        foot, calf = {f"foot_{s}": 1}, {f"calf_{s}": 1}
        lv = [(N.FRAME_TOP - 0.004, 0.0), (N.FRAME_TOP, 0.008), (0.104, 0.011), (0.114, 0.006)]
        part("suola", N.loft([[P(x, y, z) for x, y in N.outline(o, 16)] for z, o in lv], True, True), "telaio", foot)
        part("scarpa", N.loft([[P(*p) for p in N.shell_section(y, w, h, 20)] for y, w, h in N.SHELL], True, True), "nero", foot)
        cy = N.CUFF["dy"]
        rows = [(0.165, 0.062, 0.07), (0.2, 0.07, 0.078), (0.27, 0.074, 0.081), (0.335, 0.077, 0.083), (0.35, 0.07, 0.076)]
        part("gambale", N.loft([[P(rx * math.cos(2 * math.pi * i / 24), cy + ry * math.sin(2 * math.pi * i / 24), z) for i in range(24)] for z, rx, ry in rows], True, True), "nero", calf)
        back, fr = N.AXLES[0][0], N.AXLES[-1][0]
        for wall in (-0.024, 0.024):
            f = N.box_bm(P(wall, (back + fr) / 2, 0.05), (0.008, back - fr + 0.04, 0.05))
            bmesh.ops.bevel(f, geom=f.edges[:], offset=0.003, segments=1, affect="EDGES")
            part("telaio", f, "telaio", foot, smooth=False)
        for ya, r, _ in N.AXLES:
            part("ruota", N.cylinder_bm(P(0, ya, 0.0285), 0.0285 if r > 0.025 else r, 0.026, "X", 16), "ruote", foot)


def previews(rig, folder):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.render.resolution_x, scene.render.resolution_y = 500, 900
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    N.link(cam)
    scene.camera = cam
    cam.data.type = "ORTHO"
    shots = [("fronte", None, 0, 1.9, 0.9), ("trequarti", None, 35, 1.9, 0.9), ("lato", None, 90, 1.9, 0.9), ("retro", None, 180, 1.9, 0.9),
             ("viso", None, 25, 0.5, 1.58), ("viso_lato", None, 90, 0.5, 1.58), ("spinta", "push", 145, 1.9, 0.9), ("soul", "soul", 35, 1.9, 0.9)]
    for name, clip, deg, size, z in shots:
        rig.animation_data.action = bpy.data.actions.get(clip) if clip else bpy.data.actions["idle"] if "viso" not in name else None
        if "viso" in name:
            for pb in rig.pose.bones:
                pb.matrix_basis.identity()
        scene.frame_set(8)
        t = math.radians(deg)
        cam.location = (math.sin(t) * 5, -math.cos(t) * 5, z)
        cam.rotation_euler = (math.pi / 2, 0, t)
        cam.data.ortho_scale = size
        scene.render.filepath = os.path.join(folder, f"{name}.png")
        bpy.ops.render.render(write_still=True)
    rig.animation_data.action = None
    bpy.data.objects.remove(cam)


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    blend, glb = os.path.abspath(args[0]), args[1]
    os.makedirs(os.path.dirname(blend), exist_ok=True)
    bpy.context.scene.render.fps = nico_pose.FPS
    human, rig, parts = N.build_human()
    N.rest_pose(human, rig, parts)
    N.add_ik(rig)
    for name, color in COLORS.items():
        N.MAT[name] = N.principled(name, N.srgb(color), 0.8)
    build(human, rig, parts["Eyes"])
    for o in [human, *[p for p in parts.values() if p]]:
        bpy.data.objects.remove(o)
    for o in PARTS:
        o.parent = rig
    angelo = N.join_all(PARTS, "angelo")
    angelo.modifiers.clear()
    angelo.modifiers.new("scheletro", "ARMATURE").object = rig
    print(f"[angelo] {sum(len(p.vertices) - 2 for p in angelo.data.polygons)} triangoli, {len(angelo.data.materials)} materiali, "
          f"altezza {max(v.co.z for v in angelo.data.vertices):.3f}")
    make = nico_pose.make_action  # solo le animazioni usate: lo script finisce molto prima
    nico_pose.make_action = lambda arm, name, keys, period=0: make(arm, name, keys, period) if name in USED else None
    nico_pose.build_animations(rig)
    for track in list(rig.animation_data.nla_tracks):
        if track.name not in USED:
            rig.animation_data.nla_tracks.remove(track)
    for act in list(bpy.data.actions):
        if act.name not in USED:
            bpy.data.actions.remove(act)
    if len(args) > 2:
        os.makedirs(args[2], exist_ok=True)
        previews(rig, os.path.abspath(args[2]))
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    N.export(glb)


if __name__ == "__main__":
    main()
