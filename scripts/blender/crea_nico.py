"""Nico, personaggio di prova realistico: skater con maglia, jeans e pattini aggressive.

Nico non è più nel gioco: questo script resta perché corpo comune, scheletro e strumenti di Angelo
(build_angelo.py, personaggio.py) vengono da qui.

Prova fuori dalla procedura dell'ADR 0013, senza riferimenti dell'utente:
- corpo, viso, pelle, occhi, sopracciglia, ciglia e capelli dal modello umano di MPFB
  (asset MakeHuman, CC0), rimesso in una posa di riposo pulita e alzato sui pattini;
- vestiti dal completo MakeHuman "male_casualsuit02" (CC0): maglia ridipinta senza logo,
  jeans accorciati che si accumulano sopra la cuffia dei pattini;
- pattini aggressive modellati sul Razors Cult Level One (forme, senza marchi): la cuffia
  segue lo stinco, la scarpetta il piede;
- scheletro "game engine" di MPFB con IK per i pattini; animazioni da nico_pose.py.

Va lanciato con le estensioni dell'utente attive (MPFB), quindi senza --factory-startup:
    blender -b --python scripts/blender/crea_nico.py -- <out.blend> <out.glb>
"""

import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nico_pose  # noqa: E402

from bl_ext.blender_org.mpfb.services.humanservice import HumanService  # noqa: E402
from bl_ext.blender_org.mpfb.services.targetservice import TargetService  # noqa: E402

V = Vector
MPFB = os.path.join(os.environ["APPDATA"], "Blender Foundation", "Blender", "5.2", "extensions", ".user",
                    "blender_org", "mpfb", "data")
TEX_DIR = None  # cartella delle texture generate (accanto al .blend)

MACRO = {"gender": 1.0, "age": 0.42, "muscle": 0.55, "weight": 0.42, "proportions": 0.65, "height": 0.6,
         "cupsize": 0.5, "firmness": 0.5, "race": {"asian": 0.15, "caucasian": 0.65, "african": 0.2}}
ANKLE_Z = 0.17  # caviglia sopra il fondo delle ruote
FINGER_PREFIX = ("thumb", "index", "middle", "ring", "pinky")


# ---------------------------------------------------------------------------
# Utilità
# ---------------------------------------------------------------------------


def update():
    bpy.context.view_layer.update()


def apply_modifier(obj, name):
    with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj]):
        bpy.ops.object.modifier_apply(modifier=name)


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def srgb(hexstr):
    out = []
    for i in (0, 2, 4):
        c = int(hexstr[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def frame_for(axis, ref=V((0, 0, 1))):
    axis = axis.normalized()
    if abs(axis.dot(ref.normalized())) > 0.95:
        ref = V((0, 1, 0)) if abs(axis.y) < 0.9 else V((1, 0, 0))
    u = axis.cross(ref).normalized()
    v = u.cross(axis).normalized()
    return u, v


def ring_points(center, u, v, ra, rb, segs, power=2.0, shape=None):
    pts = []
    for i in range(segs):
        t = 2 * math.pi * i / segs
        c, s = math.cos(t), math.sin(t)
        if power != 2.0:
            c = math.copysign(abs(c) ** (2 / power), c)
            s = math.copysign(abs(s) ** (2 / power), s)
        k = shape(t) if shape else 1.0
        pts.append(center + u * (ra * c * k) + v * (rb * s * k))
    return pts


def loft(rings, cap_start=False, cap_end=False, closed=False, tile=0.25, wrap=True):
    """Tubo dagli anelli, con UV in metri / tile (u attorno, v lungo il tubo)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    vr = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rings[0])
    us = [0.0]
    for i in range(n):
        d = sum((r[(i + 1) % n] - r[i]).length for r in rings) / len(rings)
        us.append(us[-1] + d)
    vs = [0.0]
    for j in range(1, len(rings) + (1 if closed else 0)):
        a, b = rings[j - 1], rings[j % len(rings)]
        vs.append(vs[-1] + sum((b[i] - a[i]).length for i in range(n)) / n)
    count = len(vr) if closed else len(vr) - 1
    for j in range(count):
        a, b = vr[j], vr[(j + 1) % len(vr)]
        for i in range(n if wrap else n - 1):
            f = bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
            uvs = ((us[i], vs[j]), (us[i + 1], vs[j]), (us[i + 1], vs[j + 1]), (us[i], vs[j + 1]))
            for loop, (cu, cv) in zip(f.loops, uvs):
                loop[uv].uv = (cu / tile, cv / tile)
    if not closed:
        if cap_start:
            bm.faces.new(list(reversed(vr[0])))
        if cap_end:
            bm.faces.new(vr[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def tube_rings(points, radii, segs, ref=V((0, 0, 1)), power=2.0, shape=None):
    rings = []
    for j, p in enumerate(points):
        if j == 0:
            d = points[1] - points[0]
        elif j == len(points) - 1:
            d = points[-1] - points[-2]
        else:
            d = points[j + 1] - points[j - 1]
        u, v = frame_for(d, ref)
        r = radii[j]
        ra, rb = (r, r) if isinstance(r, (int, float)) else r
        rings.append(ring_points(p, u, v, ra, rb, segs, power, (lambda t, j=j: shape(t, j)) if shape else None))
    return rings


def box_bm(center, size, rot=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    m = Matrix.Diagonal((*size, 1.0))
    if rot:
        m = rot.to_matrix().to_4x4() @ m
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ m, verts=bm.verts)
    return bm


def cylinder_bm(center, radius, depth, axis="X", segs=16):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=radius, radius2=radius, depth=depth)
    rot = {"X": Matrix.Rotation(math.pi / 2, 4, "Y"), "Y": Matrix.Rotation(math.pi / 2, 4, "X"), "Z": Matrix.Identity(4)}[axis]
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rot, verts=bm.verts)
    return bm


def mesh_object(name, bm, mat=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = link(bpy.data.objects.new(name, me))
    if mat:
        me.materials.append(mat)
    if smooth:
        me.shade_smooth()
    return obj


def bake_modifiers(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
    obj.modifiers.clear()
    old = obj.data
    obj.data = me
    bpy.data.meshes.remove(old)


def coords(obj):
    a = np.empty(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


# ---------------------------------------------------------------------------
# Materiali e texture (solo Principled + immagini: si esportano nel glTF)
# ---------------------------------------------------------------------------


def principled(name, color=None, rough=0.7, metal=0.0, image=None, normal=None, normal_strength=1.0, alpha_clip=None,
               double=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    mat.use_backface_culling = not double
    if color:
        bsdf.inputs["Base Color"].default_value = (*color, 1)
        mat.diffuse_color = (*color, 1)
    if image:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = image if isinstance(image, bpy.types.Image) else bpy.data.images.load(image)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha_clip is not None:
            gt = nt.nodes.new("ShaderNodeMath")
            gt.operation = "GREATER_THAN"
            gt.inputs[1].default_value = alpha_clip
            nt.links.new(tex.outputs["Alpha"], gt.inputs[0])
            nt.links.new(gt.outputs[0], bsdf.inputs["Alpha"])
    if normal:
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = normal if isinstance(normal, bpy.types.Image) else bpy.data.images.load(normal)
        ntex.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = normal_strength
        nt.links.new(ntex.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def noise2(n, scale, seed, octaves=4):
    """Rumore morbido che si ripete senza giunture (onde con periodi interi)."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:n, 0:n] / n
    out = np.zeros((n, n))
    amp, freq = 1.0, scale
    for _ in range(octaves):
        for _k in range(6):
            fx, fy = rng.integers(-freq, freq + 1, 2)
            out += amp * np.sin(2 * np.pi * (fx * x + fy * y) + rng.random() * 2 * np.pi)
        amp *= 0.5
        freq *= 2
    out -= out.min()
    return out / out.max()


def save_image(name, rgb, non_color=False):
    n = rgb.shape[0]
    img = bpy.data.images.new(name, n, n, alpha=False)
    # i pixel di un'immagine a 8 bit si scrivono già codificati (sRGB per i colori), Blender non li converte
    img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    rgba = np.ones((n, n, 4), dtype=np.float32)
    rgba[..., :3] = rgb
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = os.path.join(TEX_DIR, name + ".png")
    img.file_format = "PNG"
    img.save()
    return img


MAT = {}


def make_materials(clothes):
    MAT["suit"] = suit_material(clothes)
    MAT["shell"] = principled("scarpetta", srgb("242427"), 0.52)
    MAT["sole"] = principled("suola", srgb("1B1B1D"), 0.7)
    MAT["liner"] = principled("scarpetta_interna", srgb("1F1F22"), 0.95, double=True)
    MAT["lace"] = principled("lacci", srgb("161618"), 0.85)
    MAT["eyelet"] = principled("occhielli", srgb("3A3B3F"), 0.35, 1.0)
    MAT["strap"] = principled("cinghie", srgb("1C1C1E"), 0.75, double=True)
    MAT["buckle"] = principled("fibbia", srgb("202023"), 0.4)
    MAT["metal"] = principled("viti", srgb("9A9DA3"), 0.3, 1.0)
    MAT["frame"] = principled("telaio", srgb("1E1E21"), 0.6)
    MAT["wheel"] = principled("ruote", srgb("8C9096"), 0.32)
    MAT["core"] = principled("nuclei", srgb("141416"), 0.5)
    MAT["anti"] = principled("antirocker", srgb("2A2A2D"), 0.45)


# ---------------------------------------------------------------------------
# Corpo
# ---------------------------------------------------------------------------


def build_human():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    human = HumanService.create_human(macro_detail_dict=MACRO)
    TargetService.bake_targets(human)
    rig = HumanService.add_builtin_rig(human, "game_engine")
    HumanService.set_character_skin(os.path.join(MPFB, "skins", "young_caucasian_male", "young_caucasian_male.mhmat"),
                                    human, skin_type="GAMEENGINE")
    parts = {}
    for kind, f in (("Eyes", "eyes/high-poly/high-poly.mhclo"), ("Eyebrows", "eyebrows/eyebrow002/eyebrow002.mhclo"),
                    ("Eyelashes", "eyelashes/eyelashes02/eyelashes02.mhclo"), ("Hair", "hair/short02/short02.mhclo")):
        parts[kind] = HumanService.add_mhclo_asset(os.path.join(MPFB, f), human, asset_type=kind, subdiv_levels=0,
                                                   material_type="MAKESKIN")
    parts["Clothes"] = HumanService.add_mhclo_asset(os.path.join(MPFB, "clothes", SUIT, f"{SUIT}.mhclo"), human,
                                                    asset_type="Clothes", subdiv_levels=0, material_type="MAKESKIN")
    human.name = "nico_corpo"
    rig.name = rig.data.name = "nico_scheletro"
    for b in rig.data.bones:
        b.use_deform = True  # anche Root: l'esportatore tiene solo le ossa che deformano
    return human, rig, parts


def aim(rig, name, direction):
    pb = rig.pose.bones[name]
    update()
    head = pb.head.copy()
    cur = (pb.tail - pb.head).normalized()
    rot = cur.rotation_difference(direction.normalized()).to_matrix().to_4x4()
    pb.matrix = Matrix.Translation(head) @ rot @ Matrix.Translation(-head) @ pb.matrix
    update()


def rest_pose(human, rig, parts):
    """Gambe dritte sotto il bacino, braccia a 40° (A), avambracci distesi; corpo alzato sui pattini."""
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    update()
    lift = ANKLE_Z - rig.pose.bones["calf_l"].tail.z
    pel = rig.pose.bones["pelvis"]
    pel.matrix = Matrix.Translation(V((0, 0, lift))) @ pel.matrix
    update()
    for s, sx in (("l", 1), ("r", -1)):
        aim(rig, f"thigh_{s}", V((0.012 * sx, -0.03, -1)))
        aim(rig, f"calf_{s}", V((0.0, 0.04, -1)))
        aim(rig, f"upperarm_{s}", V((0.766 * sx, 0.02, -0.643)))
        aim(rig, f"lowerarm_{s}", V((0.74 * sx, -0.12, -0.66)))
        aim(rig, f"hand_{s}", V((0.70 * sx, -0.14, -0.70)))
    meshes = [human] + [p for p in parts.values() if p]
    for obj in meshes:
        for mod in list(obj.modifiers):
            if mod.type == "MASK":
                obj.modifiers.remove(mod)
            elif mod.type == "ARMATURE":
                apply_modifier(obj, mod.name)
    # via la geometria di aiuto di MPFB (gonna, calzamaglia, capelli…): resta solo il gruppo "body"
    gi = human.vertex_groups["body"].index
    bm = bmesh.new()
    bm.from_mesh(human.data)
    dl = bm.verts.layers.deform.active
    helpers = [v for v in bm.verts if v[dl].get(gi, 0.0) < 0.5]
    bmesh.ops.delete(bm, geom=helpers, context="VERTS")
    bm.to_mesh(human.data)
    bm.free()
    print(f"[nico] tolta la geometria di aiuto: {len(helpers)} vertici")
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    clothes = parts["Clothes"]
    clothes.modifiers.new("liscio", "SUBSURF").levels = 1  # più vertici per le pieghe dei jeans
    apply_modifier(clothes, "liscio")
    for obj in meshes:
        obj.modifiers.new("scheletro", "ARMATURE").object = rig
    update()
    leg = rig.data.bones["thigh_l"].length + rig.data.bones["calf_l"].length
    nico_pose.SCALE["leg"] = leg / nico_pose.REF_LEG
    print(f"[nico] altezza {max(v.co.z for v in human.data.vertices):.3f} m, gambe {leg:.3f} m, sollevato di {lift:.3f}")


def add_ik(rig):
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones
    for s in ("l", "r"):
        foot = eb[f"foot_{s}"]
        ik = eb.new(f"foot_ik_{s}")
        ik.head, ik.tail, ik.roll = foot.head.copy(), foot.tail.copy(), foot.roll
        ik.parent = eb["Root"]
        ik.use_deform = False
        knee = eb[f"calf_{s}"].head.copy()
        pole = eb.new(f"knee_pole_{s}")
        pole.head = knee + V((0, -0.6, 0))
        pole.tail = knee + V((0, -0.68, 0))
        pole.parent = ik
        pole.use_deform = False
    bpy.ops.object.mode_set(mode="OBJECT")
    for s in ("l", "r"):
        c = rig.pose.bones[f"calf_{s}"].constraints.new("IK")
        c.target, c.subtarget = rig, f"foot_ik_{s}"
        c.pole_target, c.pole_subtarget = rig, f"knee_pole_{s}"
        c.chain_count = 2
        cr = rig.pose.bones[f"foot_{s}"].constraints.new("COPY_ROTATION")
        cr.target, cr.subtarget = rig, f"foot_ik_{s}"
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    for s in ("l", "r"):
        c = rig.pose.bones[f"calf_{s}"].constraints[0]
        knee_rest = rig.data.bones[f"calf_{s}"].head_local
        best = None
        for deg in range(-180, 180, 5):
            c.pole_angle = math.radians(deg)
            update()
            err = (rig.pose.bones[f"calf_{s}"].head - knee_rest).length
            if best is None or err < best[0]:
                best = (err, deg)
        c.pole_angle = math.radians(best[1])
        print(f"[nico] polo {s}: {best[1]} gradi, scarto {best[0] * 1000:.1f} mm")
    update()


def remove_cornea(eyes):
    """Ogni occhio ha bulbo e cornea trasparente sopra: senza trasparenza la cornea lo coprirebbe."""
    bm = bmesh.new()
    bm.from_mesh(eyes.data)
    bm.verts.ensure_lookup_table()
    seen, parts = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, comp = [v], []
        seen.add(v.index)
        while stack:
            a = stack.pop()
            comp.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b.index not in seen:
                    seen.add(b.index)
                    stack.append(b)
        c = sum((x.co for x in comp), V()) / len(comp)
        parts.append((comp, c, max((x.co - c).length for x in comp)))
    kill = []
    for side in (1, -1):
        mine = [p for p in parts if p[1].x * side > 0]
        if len(mine) > 1:
            kill += max(mine, key=lambda p: p[2])[0]
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    bm.to_mesh(eyes.data)
    bm.free()
    print(f"[nico] occhi: {len(parts)} parti, tolte le cornee ({len(kill)} vertici)")


def body_materials(human, parts):
    """Materiali esportabili: immagine collegata direttamente al Principled."""
    def first_image(obj):
        for slot in obj.material_slots:
            if slot.material and slot.material.node_tree:
                for n in slot.material.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image:
                        return n.image
        return None

    skin = first_image(human)
    human.data.materials.clear()
    human.data.materials.append(principled("pelle", image=skin, rough=0.55))
    eyes = parts["Eyes"]
    remove_cornea(eyes)
    eyes.data.materials.clear()
    eyes.data.materials.append(principled("occhi", image=os.path.join(MPFB, "eyes", "materials", "brown_eye.png"), rough=0.15))
    for kind, name in (("Eyebrows", "sopracciglia"), ("Eyelashes", "ciglia")):
        img = first_image(parts[kind])
        parts[kind].data.materials.clear()
        parts[kind].data.materials.append(principled(name, image=img, rough=0.8, alpha_clip=0.35, double=True))
    hair = parts["Hair"]
    img = first_image(hair)
    hair.data.materials.clear()
    hair.data.materials.append(principled("capelli", image=img, normal=os.path.join(MPFB, "hair", "short02", "short02_normal.png"),
                                          rough=0.6, alpha_clip=0.4, double=True))


# ---------------------------------------------------------------------------
# Vestiti: completo MakeHuman (maglia a maniche lunghe e jeans) ridipinto
# ---------------------------------------------------------------------------

SUIT = "male_casualsuit02"
SWEATER = "222224"  # nero (non assoluto, così la maglia lavorata e le pieghe si leggono)
HEM_Z = 0.37  # orlo dei jeans, appoggiato sul bordo della scarpetta interna
JEANS_TOP = 0.56  # sotto questa quota la gamba dei jeans si accorcia e si accumula
CUFF = {"rx": 0.074, "ry": 0.08, "dy": 0.012}  # cuffia del pattino attorno alla caviglia


def smoothstep(e0, e1, x):
    t = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def image_array(path):
    img = bpy.data.images.load(path)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return img, a.reshape(h, w, 4)


def shirt_mask(clothes, h, w):
    """Pixel della texture usati dalla maglia: le UV delle parti staccate che stanno sopra i fianchi."""
    bm = bmesh.new()
    bm.from_mesh(clothes.data)
    uv = bm.loops.layers.uv.active
    seen, mask = set(), np.zeros((h, w), dtype=bool)
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        stack, comp = [f0], []
        seen.add(f0.index)
        while stack:
            f = stack.pop()
            comp.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        zs = [v.co.z for f in comp for v in f.verts]
        if sum(zs) / len(zs) < 1.0:  # jeans
            continue
        for f in comp:
            pts = np.array([[lp[uv].uv.x * w, lp[uv].uv.y * h] for lp in f.loops])
            for k in range(1, len(pts) - 1):
                a, b, c = pts[0], pts[k], pts[k + 1]
                x0, y0 = np.floor(np.minimum(np.minimum(a, b), c)).astype(int) - 1
                x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c)).astype(int) + 1
                x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w), min(y1, h)
                if x1 <= x0 or y1 <= y0:
                    continue
                yy, xx = np.mgrid[y0:y1, x0:x1] + 0.5
                d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
                if abs(d) < 1e-9:
                    continue
                l1 = ((b[1] - c[1]) * (xx - c[0]) + (c[0] - b[0]) * (yy - c[1])) / d
                l2 = ((c[1] - a[1]) * (xx - c[0]) + (a[0] - c[0]) * (yy - c[1])) / d
                e = 1.5 / max(abs(d) ** 0.5, 1.0)  # un pixel di margine
                mask[y0:y1, x0:x1] |= (l1 >= -e) & (l2 >= -e) & (1 - l1 - l2 >= -e)
    bm.free()
    return mask


def suit_material(clothes):
    """Nuovo colore della maglia (senza logo né strisce), jeans originali, ombre d'occlusione nel colore."""
    folder = os.path.join(MPFB, "clothes", SUIT)
    _, diff = image_array(os.path.join(folder, f"{SUIT}_diffuse.png"))
    _, ao = image_array(os.path.join(folder, f"{SUIT}_ao.png"))
    h, w = diff.shape[:2]
    rgb = diff[..., :3].copy()  # valori sRGB così come sono nel file
    rows = np.arange(h)[:, None] / h  # 0 in basso, 1 in alto (ordine di Blender)
    cols = np.arange(w)[None, :] / w
    shirt = shirt_mask(clothes, h, w)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    base_lum = np.median(lum[shirt])
    orange = (r > g + 0.12) & (g > b)
    rib = shirt & (cols < 0.70) & ((orange & (rows < 0.70)) | ((rows > 0.93) & (lum < base_lum * 0.8)))
    yy, xx = np.mgrid[0:h, 0:w]
    jersey = (0.93 + 0.07 * np.abs(np.sin(np.pi * xx / 5.0))) * (0.96 + 0.04 * np.sin(2 * np.pi * yy / 4.0))
    ribs = 0.84 + 0.16 * np.abs(np.sin(np.pi * xx / 7.0))
    mottling = 0.94 + 0.1 * noise2(h, 3, 11)
    base = np.array([int(SWEATER[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    knit = np.where(rib, ribs * 0.86, jersey) * mottling
    rgb[shirt] = (base[None, :] * knit[shirt][:, None])
    occl = np.clip(ao[..., 0], 0, 1) ** 0.6
    rgb *= occl[..., None]
    color = save_image("vestiti_colore", np.clip(rgb, 0, 1))
    normal = bpy.data.images.load(os.path.join(folder, f"{SUIT}_normal.png"))
    normal.colorspace_settings.name = "Non-Color"
    if normal.size[0] > 2048:
        normal.scale(2048, 2048)
        normal.filepath_raw = os.path.join(TEX_DIR, "vestiti_normal.png")
        normal.file_format = "PNG"
        normal.save()
    return principled("vestiti", image=color, normal=normal, normal_strength=1.0, rough=0.88, double=True)


def fit_jeans(clothes, rig):
    """Accorcia i jeans: la gamba si accumula e l'orlo si appoggia sopra la cuffia del pattino."""
    co = coords(clothes)
    groups = {g.name: g for g in clothes.vertex_groups}
    names = {g.index: g.name for g in clothes.vertex_groups}
    moved = []
    for s, sx in (("l", 1), ("r", -1)):
        ankle = rig.data.bones[f"foot_{s}"].head_local
        c = np.array([ankle.x, ankle.y + CUFF["dy"]])
        side = np.nonzero((co[:, 0] * sx > 0.0) & (co[:, 2] < JEANS_TOP))[0]
        h0 = co[side, 2].min()
        rx, ry = CUFF["rx"] + 0.014, CUFF["ry"] + 0.014
        for i in side:
            x, y, z = co[i]
            z2 = HEM_Z + (z - h0) * (JEANS_TOP - HEM_Z) / (JEANS_TOP - h0)
            d = np.array([x, y]) - c
            r = float(np.linalg.norm(d)) or 1e-6
            th = math.atan2(d[1], d[0])
            req = rx * ry / math.sqrt((ry * math.cos(th)) ** 2 + (rx * math.sin(th)) ** 2)
            near_hem = max(0.0, 1.0 - (z2 - HEM_Z) / 0.11)
            fold = 0.006 * near_hem * math.sin(2 * math.pi * (z2 - HEM_Z) / 0.032 + 2 * th + sx)
            blend = 1.0 - smoothstep(0.43, 0.50, z2)
            target = max(r, req) + fold
            rn = r + (target - r) * blend
            co[i] = (c[0] + d[0] / r * rn, c[1] + d[1] / r * rn, z2)
            moved.append(int(i))
    clothes.data.vertices.foreach_set("co", co.ravel())
    clothes.data.update()
    # la gamba bassa dei jeans segue lo stinco, come la cuffia del pattino
    for i in moved:
        v = clothes.data.vertices[i]
        for gr in list(v.groups):
            n = names[gr.group]
            if n.startswith(("foot_", "ball_")):
                calf = groups["calf_" + n[-1]]
                calf.add([i], gr.weight, "ADD")
                groups[n].remove([i])
    print(f"[nico] jeans: orlo a {HEM_Z} m, {len(moved)} vertici spostati")


# ---------------------------------------------------------------------------
# Pattini: sul modello dei Razors Cult Level One (senza marchi)
# ---------------------------------------------------------------------------

SKATES = []
AXLES = ((0.064, 0.0285, "wheel"), (-0.017, 0.022, "anti"), (-0.095, 0.022, "anti"), (-0.176, 0.0285, "wheel"))
FRAME_TOP = 0.074
SOLE_TOP = 0.112
# pianta della scarpa: (y, mezza larghezza, altezza sopra la suola); y negativo = punta
SHELL = [(0.089, 0.018, 0.085), (0.084, 0.036, 0.112), (0.068, 0.046, 0.124), (0.042, 0.051, 0.13), (0.01, 0.052, 0.13),
         (-0.02, 0.053, 0.124), (-0.05, 0.054, 0.111), (-0.08, 0.055, 0.096), (-0.11, 0.056, 0.082), (-0.14, 0.055, 0.071),
         (-0.165, 0.052, 0.064), (-0.185, 0.046, 0.057), (-0.2, 0.037, 0.05), (-0.21, 0.025, 0.041), (-0.216, 0.011, 0.03)]


def shell_at(y):
    for (y0, w0, h0), (y1, w1, h1) in zip(SHELL, SHELL[1:]):
        if y1 <= y <= y0:
            t = (y0 - y) / (y0 - y1)
            return w0 + (w1 - w0) * t, h0 + (h1 - h0) * t
    return SHELL[-1][1:] if y < SHELL[-1][0] else SHELL[0][1:]


def shell_section(y, w, h, segs, inflate=0.0):
    """Sezione della scarpetta: fondo piatto, fianchi dritti, dorso arrotondato."""
    pts = []
    for i in range(segs):
        t = 2 * math.pi * i / segs
        c, s = math.cos(t), math.sin(t)
        x = (w + inflate) * math.copysign(abs(c) ** (2 / 3.2), c)
        e = 2 / (3.6 if s < 0 else 2.3)
        z = SOLE_TOP - 0.004 + (h + inflate) * (0.5 + 0.5 * math.copysign(abs(s) ** e, s))
        pts.append((x, y, z))
    return pts


def outline(o, n=26):
    """Contorno della pianta allargato di o (per la suola)."""
    ys = [SHELL[0][0] + o - (SHELL[0][0] - SHELL[-1][0] + 2 * o) * (1 - math.cos(math.pi * k / (n - 1))) / 2 for k in range(n)]
    right = [(shell_at(y)[0] + o, y) for y in ys]
    return right + [(-x, y) for x, y in reversed(right)]


def build_skates(rig):
    for s, sx in (("l", 1), ("r", -1)):
        ankle = rig.data.bones[f"foot_{s}"].head_local
        parts = []
        calf_weight = {}

        def P(x, y, z):
            return V((ankle.x + x * sx, ankle.y + y, z))

        def add(name, bm, mat, bevel=0.0, seg=2, sub=0, calf=0.0):
            obj = mesh_object(f"{name}_{s}", bm, MAT[mat])
            if bevel:
                m = obj.modifiers.new("bevel", "BEVEL")
                m.width, m.segments, m.limit_method = bevel, seg, "ANGLE"
            if sub:
                obj.modifiers.new("sub", "SUBSURF").levels = sub
            calf_weight[obj.name] = calf  # numero: peso fisso sullo stinco; funzione: peso per vertice
            parts.append(obj)
            return obj

        # suola in un pezzo (soul plate), con la scanalatura che gira tutto attorno
        levels = [(FRAME_TOP - 0.002, 0.002), (FRAME_TOP + 0.004, 0.007), (0.096, 0.009), (0.099, 0.0055), (0.102, 0.0055),
                  (0.105, 0.009), (SOLE_TOP + 0.002, 0.007), (SOLE_TOP + 0.005, 0.001)]
        rings = [[P(x, y, z) for x, y in outline(o)] for z, o in levels]
        add("suola", loft(rings, True, True), "sole", sub=1)
        # scarpetta rigida
        rings = [[P(*p) for p in shell_section(y, w, h, 40)] for y, w, h in SHELL]
        add("scarpetta", loft(rings, True, True), "shell", sub=1)
        # cuciture finte stampate: arco sulla punta e linea sul fianco
        for y0 in (-0.118, -0.128):
            w, h = shell_at(y0)
            sec = shell_section(y0, w, h, 64, inflate=0.0018)
            arc = [P(*p) for k, p in enumerate(sec) if 4 <= k <= 28]
            add("cucitura", loft(tube_rings(arc, [0.0014] * len(arc), 6)), "shell")
        for side in (-1, 1):
            line = []
            for k in range(22):
                y = 0.07 - 0.26 * k / 21
                w, _ = shell_at(y)
                line.append(P(side * (w + 0.0012), y, SOLE_TOP + 0.016))
            add("bordo", loft(tube_rings(line, [0.0016] * len(line), 6)), "shell")
        # allacciatura: linguetta, passanti, occhielli e lacci incrociati
        rows = []
        for k in range(6):
            y = -0.142 + 0.021 * k
            w, h = shell_at(y)
            half = 0.022 + 0.0015 * k
            rows.append((y, SOLE_TOP + h * 0.985 - 0.004, half))
        for k, z in enumerate((0.245, 0.272, 0.299)):
            rows.append((-0.058 - 0.002 * k, z, 0.029))
        tongue_path = [P(0, y + (0.004 if j >= 6 else 0.0), z + 0.004) for j, (y, z, _) in enumerate(rows)]
        tongue_path = [P(0, -0.165, SOLE_TOP + shell_at(-0.165)[1] - 0.006)] + tongue_path + [P(0, -0.063, 0.372)]
        tongue = tube_rings(tongue_path, [(0.026, 0.008)] * len(tongue_path), 20, ref=V((1, 0, 0)))
        add("linguetta", loft(tongue, True, True), "liner", sub=1, calf=lambda co: smoothstep(0.23, 0.29, co.z))
        holes = []
        for j, (y, z, half) in enumerate(rows):
            pair = []
            for side in (-1, 1):
                p = P(side * half, y + (0.004 if j >= 6 else 0.0), z)
                pair.append(p)
                axis = "Z" if j < 6 else "Y"
                add("occhiello", cylinder_bm(p, 0.0042, 0.0035, axis, 10), "eyelet",
                    calf=1.0 if j >= 6 else 0.0)
            holes.append(pair)
        guard = [[], []]
        for j, (y, z, half) in enumerate(rows[:6]):
            for side in (0, 1):
                guard[side].append(P((1 if side else -1) * (half + 0.009), y, z - 0.003))
        for g in guard:
            add("passalacci", loft(tube_rings(g, [(0.0055, 0.0035)] * len(g), 10)), "shell")
        lift = V((0, 0, 0.007))
        for j in range(len(holes) - 1):
            for a, b in ((holes[j][0], holes[j + 1][1]), (holes[j][1], holes[j + 1][0])):
                fwd = V((0, -0.006, 0)) if j >= 5 else lift
                mid = (a + b) / 2 + fwd
                pts = [a + fwd * 0.5, mid, b + fwd * 0.5]
                add("laccio", loft(tube_rings(pts, [(0.0028, 0.0016)] * 3, 6, ref=V((0, 1, 0)))), "lace",
                    calf=lambda co: smoothstep(0.23, 0.29, co.z))
        top = (holes[-1][0] + holes[-1][1]) / 2 + V((0, -0.008, 0.004))
        for side in (-1, 1):  # fiocco: due anse e due capi che pendono
            loop = [top, top + V((side * 0.018, -0.006, 0.012)), top + V((side * 0.032, -0.004, 0.002)),
                    top + V((side * 0.02, -0.003, -0.008)), top]
            add("fiocco", loft(tube_rings(loop, [0.0026] * 5, 6)), "lace", calf=1.0)
            end = [top, top + V((side * 0.012, -0.006, -0.03)), top + V((side * 0.016, -0.004, -0.065))]
            add("capo", loft(tube_rings(end, [0.0026] * 3, 6)), "lace", calf=1.0)
        # cuffia: guscio aperto davanti, perno alla caviglia, fibbia a cricchetto
        cy = CUFF["dy"]
        cuff_rings = []
        for z in (0.2, 0.235, 0.27, 0.305, 0.338, 0.36):
            k = (z - 0.2) / 0.16
            rx, ry = CUFF["rx"] + 0.004 * k, CUFF["ry"] + 0.003 * k
            gap = math.radians(38 + 6 * k)
            ring = []
            for i in range(41):
                t = -math.pi / 2 + gap + (2 * math.pi - 2 * gap) * i / 40
                ring.append(P(rx * math.cos(t), cy + ry * math.sin(t), z))
            cuff_rings.append(ring)
        cuff = add("cuffia", loft(cuff_rings, wrap=False), "shell", calf=1.0)
        sol = cuff.modifiers.new("spessore", "SOLIDIFY")
        sol.thickness, sol.offset = 0.006, 1.0
        for side in (-1, 1):  # ali della cuffia giù fino al perno
            add("ala_cuffia", box_bm(P(side * (CUFF["rx"] + 0.004), cy, 0.19), (0.007, 0.056, 0.05)), "shell", 0.003, 2,
                calf=1.0)
            pivot = P(side * (CUFF["rx"] + 0.008), cy, ANKLE_Z + 0.008)
            add("perno", cylinder_bm(pivot, 0.012, 0.005, "X", 24), "buckle", 0.0015, 2, calf=1.0)
            add("perno_vite", cylinder_bm(pivot + V((side * sx * 0.003, 0, 0)), 0.005, 0.003, "X", 16), "metal", 0.001, 1,
                calf=1.0)
        # cinghia sopra il collo del piede e fibbia sul lato esterno
        z = 0.318
        band = []
        for dz in (-0.013, 0.013):
            ring = []
            for i in range(40):
                t = 2 * math.pi * i / 40
                rx, ry = CUFF["rx"] + 0.011, CUFF["ry"] + 0.012
                yy = cy + ry * math.sin(t)
                if math.sin(t) < -0.6:  # davanti passa sopra la linguetta
                    yy -= 0.004
                ring.append(P(rx * math.cos(t), yy, z + dz))
            band.append(ring)
        add("cinghia", loft(band, closed=False), "strap", calf=1.0)
        bpos = P(CUFF["rx"] * 0.55, cy - CUFF["ry"] - 0.016, z)
        rot = Euler((0, 0, math.radians(-30 * sx)))
        add("fibbia", box_bm(bpos, (0.034, 0.012, 0.03), rot), "buckle", 0.003, 2, calf=1.0)
        add("leva", box_bm(bpos + V((0, -0.006, 0.002)), (0.028, 0.006, 0.016), rot), "buckle", 0.002, 2, calf=1.0)
        for k in range(7):  # scaletta dentata della cinghia
            add("dente", box_bm(P(-0.006 - 0.006 * k, cy - CUFF["ry"] - 0.017, z), (0.0022, 0.004, 0.02)), "buckle",
                calf=1.0)
        # scarpetta interna: bordo imbottito e linguetta per calzarla
        collar = [[P(rx * math.cos(2 * math.pi * i / 36), cy + ry * math.sin(2 * math.pi * i / 36), z)
                   for i in range(36)] for z, rx, ry in ((0.34, 0.07, 0.076), (0.366, 0.073, 0.079), (0.38, 0.068, 0.074),
                                                         (0.382, 0.058, 0.064), (0.37, 0.054, 0.06), (0.33, 0.053, 0.059))]
        add("collo_scarpetta", loft(collar), "liner", sub=1, calf=1.0)
        tab = [P(0, cy + CUFF["ry"] + 0.004, z) for z in (0.33, 0.37, 0.405, 0.418)]
        add("tirante", loft(tube_rings(tab, [(0.011, 0.002)] * 4, 8, ref=V((0, 1, 0)))), "strap", calf=1.0)
        # telaio piatto (Ground Control): due fianchi sagomati, piastra sopra, H-block per i grind
        y_back, y_front = AXLES[0][0], AXLES[-1][0]
        ys = [y_back + 0.0135 - (y_back - y_front + 0.027) * (1 - math.cos(math.pi * k / 48)) / 2 for k in range(49)]

        def bottom(y):  # fianco pieno sotto i perni, arrotondato alle estremità
            if y_front <= y <= y_back:
                return 0.0175
            ya = y_back if y > y_back else y_front
            return 0.0285 - math.sqrt(max(0.0135 ** 2 - (y - ya) ** 2, 0.0)) + 0.002

        for wall in (-0.0235, 0.0235):
            bm = bmesh.new()
            top = [bm.verts.new(P(wall, y, FRAME_TOP if y_front - 0.006 < y < y_back + 0.006 else bottom(y) + 0.03)) for y in ys]
            bot = [bm.verts.new(P(wall, y, bottom(y))) for y in ys]
            for k in range(len(ys) - 1):
                bm.faces.new((top[k], top[k + 1], bot[k + 1], bot[k]))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            ext = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
            vs = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
            bmesh.ops.translate(bm, verts=vs, vec=V((0.007 * (1 if wall > 0 else -1) * sx, 0, 0)))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            add("telaio", bm, "frame", 0.0025, 2)
        add("piastra", box_bm(P(0, -0.056, FRAME_TOP - 0.004), (0.054, 0.284, 0.008)), "frame", 0.003, 2)
        add("h_block", box_bm(P(0, -0.056, FRAME_TOP - 0.013), (0.047, 0.05, 0.012)), "frame", 0.003, 2)
        for ya, r, kind in AXLES:
            if kind == "wheel":
                add("ruota", cylinder_bm(P(0, ya, 0.0285), r, 0.024, "X", 32), "wheel", 0.008, 3)
                add("nucleo", cylinder_bm(P(0, ya, 0.0285), 0.018, 0.0246, "X", 24), "core", 0.002, 1)
            else:
                add("antirocker", cylinder_bm(P(0, ya, 0.0285), r, 0.022, "X", 32), "anti", 0.006, 3)
            for side in (-1, 1):
                add("vite", cylinder_bm(P(side * 0.033, ya, 0.0285), 0.0065, 0.004, "X", 6), "metal")
        for obj in parts:
            bake_modifiers(obj)
            fn = calf_weight[obj.name]
            gf = obj.vertex_groups.new(name=f"foot_{s}")
            gc = obj.vertex_groups.new(name=f"calf_{s}")
            for v in obj.data.vertices:
                w = fn(v.co) if callable(fn) else fn
                if w < 1.0:
                    gf.add([v.index], 1.0 - w, "REPLACE")
                if w > 0.0:
                    gc.add([v.index], w, "REPLACE")
            obj.parent = rig
            obj.modifiers.new("scheletro", "ARMATURE").object = rig
        SKATES.extend(parts)
    print(f"[nico] pattini: {len(SKATES)} pezzi")


def trim_body(human):
    """Toglie il corpo coperto: quello sotto la maglia (gruppo Delete del completo) e le gambe nei jeans."""
    dg = human.vertex_groups.get(f"Delete.{SUIT}")
    names = {g.index: g.name for g in human.vertex_groups}
    kill = []
    for v in human.data.vertices:
        groups = {names.get(g.group, ""): g.weight for g in v.groups}
        hand = any(n.startswith(("hand",) + FINGER_PREFIX) and w > 0.2 for n, w in groups.items())
        if hand:
            continue
        if (dg and groups.get(dg.name, 0.0) > 0.5) or v.co.z < JEANS_TOP + 0.02:
            kill.append(v.index)
    bm = bmesh.new()
    bm.from_mesh(human.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in kill], context="VERTS")
    bm.to_mesh(human.data)
    bm.free()
    print(f"[nico] corpo: tolti {len(kill)} vertici nascosti, ne restano {len(human.data.vertices)}")

def join_all(objs, name):
    for o in objs:
        for m in list(o.modifiers):
            if m.type != "ARMATURE":
                o.modifiers.remove(m)
    with bpy.context.temp_override(active_object=objs[0], selected_editable_objects=objs, selected_objects=objs):
        bpy.ops.object.join()
    obj = objs[0]
    obj.name = obj.data.name = name
    return obj


# ---------------------------------------------------------------------------
# Esportazione
# ---------------------------------------------------------------------------


def export(glb):
    os.makedirs(os.path.dirname(os.path.abspath(glb)), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=os.path.abspath(glb), export_format="GLB", export_yup=True, export_apply=True,
        export_skins=True, export_def_bones=True, export_animations=True, export_animation_mode="ACTIONS",
        export_force_sampling=True, export_optimize_animation_size=False, export_anim_slide_to_zero=True,
        export_reset_pose_bones=True, export_cameras=False, export_lights=False, export_materials="EXPORT",
        export_image_format="AUTO")
    print(f"[nico] scritto {glb} ({os.path.getsize(glb) / 1024:.0f} KB)")


def main():
    global TEX_DIR
    args = sys.argv[sys.argv.index("--") + 1:]
    blend, glb = os.path.abspath(args[0]), args[1]
    TEX_DIR = os.path.join(os.path.dirname(blend), "texture")
    os.makedirs(TEX_DIR, exist_ok=True)
    bpy.context.scene.render.fps = nico_pose.FPS
    human, rig, parts = build_human()
    rest_pose(human, rig, parts)
    add_ik(rig)
    body_materials(human, parts)
    clothes = parts.pop("Clothes")
    make_materials(clothes)
    clothes.data.materials.clear()
    clothes.data.materials.append(MAT["suit"])
    fit_jeans(clothes, rig)
    build_skates(rig)
    trim_body(human)
    meshes = [human] + [p for p in parts.values() if p] + SKATES + [clothes]
    nico = join_all(meshes, "nico")
    tris = sum(len(p.vertices) - 2 for p in nico.data.polygons)
    print(f"[nico] mesh: {len(nico.data.vertices)} vertici, {tris} triangoli, {len(nico.data.materials)} materiali")
    nico_pose.build_animations(rig)
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    export(glb)


if __name__ == "__main__":
    main()
