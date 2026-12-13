"""
Genera l'avatar di Angelo (ADR 0009) con MPFB (MakeHuman per Blender) e lo esporta in GLB.

Riferimenti (solo locali, ADR 0002): assets-src/characters/angelo/angelo.mp4 e i frame estratti.
Angelo: 1,65 m, magro, barba corta scura. Pattina con casco nero, maglietta nera oversize a maniche corte,
cargo mimetici oversize fino al ginocchio, ginocchiere, gomitiere e polsiere nere, pattini aggressive neri.
Il personaggio è ispirato a lui, non una copia esatta (ADR 0002). La maglia è nera e senza
scritte: il logo della maglia vera è un marchio registrato.

Uso (Blender 5.2 con l'estensione MPFB installata; servono le preferenze utente, quindi niente
--factory-startup):
  blender -b --python scripts/blender/build_avatar.py -- assets-src/characters/angelo
Scrive <cartella>/angelo.blend e <cartella>/export/angelo.glb; poi `npm run assets`.

Assi: MPFB guarda verso -Y; z = 0 sotto i piedi. L'esportatore glTF porta -Y di Blender su +Z,
cioè il personaggio guarda verso +Z come lo skater nel gioco.
"""

import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from bl_ext.blender_org.mpfb.services.humanservice import HumanService

HUMAN = {
    "name": "angelo",
    "phenotype": {
        "gender": 1.0,
        "age": 0.5,  # circa 25 anni
        "muscle": 0.45,
        "weight": 0.3,  # magro
        "proportions": 0.6,
        "height": 0.35,  # 1,65 m senza scarpe
        "cupsize": 0.5,
        "firmness": 0.5,
        "race": {"asian": 0.0, "caucasian": 1.0, "african": 0.0},
    },
    "rig": "game_engine",
    "proxy": "male1591.proxy",  # corpo a bassa risoluzione per il gioco (circa 2.100 triangoli)
    "eyes": "low-poly.mhclo",
    "eyebrows": "eyebrow009.mhclo",  # folte e dritte (viso.jpg)
    "eyelashes": "",
    "teeth": "",
    "tongue": "",
    "hair": "",  # sempre sotto il casco
    "clothes": ["male_casualsuit04.mhclo", "shoes03.mhclo"],  # maglia e jeans da tagliare; le scarpe misurano il piede e nascondono i piedi nei pattini
    "skin_mhmat": "young_caucasian_male.mhmat",
    "skin_material_type": "MAKESKIN",
    "eyes_material_type": "MAKESKIN",
    "clothes_material_type": "MAKESKIN",
    "alternative_materials": {},
    # Viso (assets-src/characters/angelo/viso.jpg): mandibola larga, naso largo con la punta tonda,
    # labbra piene, sopracciglia basse e folte, palpebre un po' pesanti, orecchie un po' sporgenti.
    # Viso e testa adattati alle foto (viso.jpg, viso2.jpg, viso-avanti/lato/dietro.jpeg)
    "targets": [
        {"target": "head-square", "value": 0.15},
        {"target": "head-scale-horiz-incr", "value": 0.4},
        {"target": "head-scale-depth-incr", "value": 0.7},  # testa lunga dalla fronte alla nuca
        {"target": "head-back-scale-depth-incr", "value": 0.8},
        {"target": "chin-triangle", "value": 0.4},  # mento più stretto, viso a V
        {"target": "chin-height-incr", "value": 0.6},  # parte bassa del viso lunga
        {"target": "l-cheek-volume-incr", "value": 0.2},
        {"target": "r-cheek-volume-incr", "value": 0.2},
        {"target": "forehead-scale-vert-incr", "value": 0.2},
        {"target": "nose-scale-horiz-incr", "value": 0.25},
        {"target": "nose-scale-vert-incr", "value": 0.3},
        {"target": "nose-trans-backward", "value": 0.6},  # compensa la testa più profonda
        {"target": "nose-point-width-incr", "value": 0.4},
        {"target": "nose-volume-incr", "value": 0.25},
        {"target": "nose-flaring-incr", "value": 0.25},
        {"target": "mouth-scale-horiz-incr", "value": 0.5},
        {"target": "mouth-trans-down", "value": 0.3},
        {"target": "mouth-upperlip-volume-incr", "value": 0.2},
        {"target": "mouth-lowerlip-volume-incr", "value": 0.3},
        {"target": "eyebrows-trans-down", "value": 0.3},
        {"target": "l-eye-scale-incr", "value": 0.3},
        {"target": "r-eye-scale-incr", "value": 0.3},
        {"target": "l-eye-eyefold-down", "value": 0.3},
        {"target": "r-eye-eyefold-down", "value": 0.3},
        {"target": "l-ear-trans-backward", "value": 1.0},  # orecchie più indietro e più grandi
        {"target": "r-ear-trans-backward", "value": 1.0},
        {"target": "l-ear-scale-incr", "value": 0.4},
        {"target": "r-ear-scale-incr", "value": 0.4},
        {"target": "neck-scale-depth-incr", "value": 0.4},
        {"target": "neck-back-scale-depth-incr", "value": 0.5},
    ],
    "expressions": [],
}

COLORS = {
    "skin_tint": (0.95, 0.82, 0.70),  # pelle mediterranea, un po' più scura della texture di base
    "beard": (0.03, 0.025, 0.023),
    "hair": (0.05, 0.04, 0.034),
    "eyebrows": (0.035, 0.028, 0.024),
    "shirt": (0.038, 0.038, 0.042),  # nero appena sollevato: si leggono le pieghe della normal map
    # protezioni: tela nera tipo denim, guscio di plastica opaca, strap elastico, etichetta senza logo
    "pad_fabric": (0.032, 0.032, 0.035),
    "pad_cap": (0.012, 0.012, 0.013),
    "pad_strap": (0.016, 0.016, 0.017),
    "pad_label": (0.05, 0.05, 0.052),
    "pad_rivet": (0.05, 0.05, 0.055),
    # pattini: guscio nero opaco, ruote grigie
    "skate_shell": (0.02, 0.02, 0.021),
    "skate_soul": (0.014, 0.014, 0.015),
    "skate_frame": (0.012, 0.012, 0.013),
    "skate_wheel": (0.17, 0.17, 0.18),
    "skate_hub": (0.01, 0.01, 0.011),
    "skate_strap": (0.012, 0.012, 0.013),
    "skate_lace": (0.008, 0.008, 0.009),
    # mimetica woodland scura (riferimento cargo.png): fondo grigio oliva, macchie beige-grigio,
    # grigio scuro e nero
    "camo": [(0.19, 0.19, 0.175), (0.35, 0.34, 0.30), (0.075, 0.08, 0.082), (0.02, 0.02, 0.02)],
}
TEXTURE_SIZE = 1024
BEARD_DENSITY = 0.8  # copertura della barba (2 mm, poco folta); 1 = pelle invisibile
SHORTS_BELOW_KNEE = 0.035  # i pantaloncini arrivano appena sotto il ginocchio (m)


# --- utilità ----------------------------------------------------------------------------------

def out_dir():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return os.path.abspath(args[0] if args else "assets-src/characters/angelo")


def obj(suffix):
    return next(o for o in bpy.data.objects if o.name.endswith(suffix))


def bone_world(arm, name, tail=False):
    b = arm.data.bones[name]
    return arm.matrix_world @ (b.tail_local if tail else b.head_local)


def vertices_world(o):
    return [o.matrix_world @ v.co for v in o.data.vertices]


def group_vertices(o, name, threshold=0.5):
    g = o.vertex_groups.get(name)
    if g is None:
        return []
    return [v.index for v in o.data.vertices if any(e.group == g.index and e.weight >= threshold for e in v.groups)]


def image_array(img):
    a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)


def new_image(name, arr):
    h, w = arr.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels.foreach_set(arr.astype(np.float32).ravel())
    img.pack()
    return img


def scaled(img, size=TEXTURE_SIZE):
    if img.size[0] > size:
        img.scale(size, size)
    img.pack()
    return img


def blur(arr, radius, passes=3):
    """Sfocatura a scatola separabile (approssima una gaussiana)."""
    k = 2 * radius + 1
    for _ in range(passes):
        for axis in (0, 1):
            pad = [(0, 0)] * arr.ndim
            pad[axis] = (radius, radius)
            c = np.cumsum(np.pad(arr, pad, mode="edge"), axis=axis)
            c = np.insert(c, 0, 0, axis=axis)
            arr = (np.take(c, range(k, c.shape[axis]), axis=axis) - np.take(c, range(0, c.shape[axis] - k), axis=axis)) / k
    return arr


def fill_triangles(mask, uv_tris):
    """Riempie con 1 i triangoli (in coordinate UV) sulla maschera."""
    h, w = mask.shape
    for tri in uv_tris:
        p = np.array([(u * w, v * h) for u, v in tri])
        x0, y0 = np.floor(p.min(axis=0)).astype(int)
        x1, y1 = np.ceil(p.max(axis=0)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w - 1), min(y1, h - 1)
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        (ax, ay), (bx, by), (cx, cy) = p
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-9:
            continue
        l1 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / d
        l2 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / d
        inside = (l1 >= -0.02) & (l2 >= -0.02) & (l1 + l2 <= 1.02)
        mask[y0:y1 + 1, x0:x1 + 1][inside] = 1.0


def simple_material(name, color=None, image=None, normal=None, roughness=0.8, alpha=False):
    """Materiale Principled semplice, letto bene dall'esportatore glTF."""
    m = bpy.data.materials.new(name)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = roughness
    if color:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    if image:
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = image
        links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha:
            links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
            m.surface_render_method = "DITHERED"
    if normal:
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = normal
        normal.colorspace_settings.name = "Non-Color"
        nmap = nodes.new("ShaderNodeNormalMap")
        links.new(tex.outputs["Color"], nmap.inputs["Color"])
        links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def material_image(o, kind="diffuse"):
    for slot in o.material_slots:
        for n in slot.material.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image and kind in n.image.name:
                return n.image
    return None


def rigid_skin(o, arm, bone):
    """Accessorio rigido: pesato al 100% su un osso, deformato dallo scheletro come il corpo."""
    g = o.vertex_groups.new(name=bone)
    g.add(range(len(o.data.vertices)), 1.0, "REPLACE")
    o.parent = arm
    o.modifiers.new("Armature", "ARMATURE").object = arm


# --- costruzione --------------------------------------------------------------------------------

def build_human():
    bpy.ops.wm.read_homefile(use_empty=True)
    settings = HumanService.get_default_deserialization_settings()
    settings["subdiv_levels"] = 0  # i gruppi "joint-*" degli helper servono a posizionare le ossa: si tengono
    HumanService.deserialize_from_dict(HUMAN, settings)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    return arm


def head_landmarks(body):
    """Punti di riferimento del viso dai gruppi di vertici di MPFB (labbra, orecchie)."""
    vs = vertices_world(body)
    lips = [vs[i] for i in group_vertices(body, "lips")]
    ears = [vs[i] for i in group_vertices(body, "ears")]
    lip_top = max(v.z for v in lips)
    lip_bottom = min(v.z for v in lips)
    lip_half_width = max(abs(v.x) for v in lips)
    ear_y = sum(v.y for v in ears) / len(ears)
    ear_top = max(v.z for v in ears)
    ear_bottom = min(v.z for v in ears)
    head_top = max(v.z for v in vs)
    head_front = min(v.y for v in vs if v.z > lip_top)
    return dict(lips=set(group_vertices(body, "lips")), lip_top=lip_top, lip_bottom=lip_bottom,
                lip_half_width=lip_half_width, ear_y=ear_y, ear_top=ear_top, ear_bottom=ear_bottom,
                head_top=head_top, head_front=head_front)


def fill_values(mask, uv_tris, values):
    """Dipinge sulla maschera i triangoli UV interpolando i valori dei tre vertici (si tiene il massimo)."""
    h, w = mask.shape
    for tri, val in zip(uv_tris, values):
        p = np.array([(u * w, v * h) for u, v in tri])
        x0, y0 = np.floor(p.min(axis=0)).astype(int)
        x1, y1 = np.ceil(p.max(axis=0)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w - 1), min(y1, h - 1)
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        (ax, ay), (bx, by), (cx, cy) = p
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-9:
            continue
        l1 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / d
        l2 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / d
        l3 = 1 - l1 - l2
        inside = (l1 >= -0.01) & (l2 >= -0.01) & (l3 >= -0.01)
        value = np.clip(l1 * val[0] + l2 * val[1] + l3 * val[2], 0, 1)
        region = mask[y0:y1 + 1, x0:x1 + 1]
        region[inside] = np.maximum(region[inside], value[inside])


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def beard_density(v, f):
    """Barba (0-1) in un punto del viso, dalle foto: intorno alla bocca solo baffi e pizzetto,
    separati; sulle guance la barba sta sotto una linea dritta che scende
    dalla basetta, a metà orecchio, fino al lato del pizzetto, dove le due parti si uniscono.
    Bordi netti (3 mm)."""
    ax = abs(v.x)
    if v.y > f["ear_y"] + 0.01 or v.z < f["chin_z"] - 0.02:
        return 0.0
    edge = 0.003
    d = 0.0
    # baffi (viso2.jpg): fascia ordinata sopra il labbro superiore, alta 1 cm al centro, più bassa
    # verso gli angoli della bocca, dove finisce arrotondata; staccata dal pizzetto
    end = f["lip_hw"] + 0.003
    if ax < end + edge:
        r = min(ax / end, 1.0)
        top = f["lip_top"] + 0.010 - 0.005 * r * r
        bottom = f["lip_top"] - 0.003 - 0.003 * r * r  # agli angoli scende appena
        d = max(d, smoothstep(bottom - edge, bottom, v.z) * (1 - smoothstep(top, top + edge, v.z))
                * (1 - smoothstep(end, end + edge, ax)))
    # pizzetto: sotto il labbro inferiore, largo poco più della bocca
    if v.z < f["lip_bottom"] - 0.003:
        d = max(d, 1 - smoothstep(f["goatee_hw"], f["goatee_hw"] + edge, ax))
    # guance: sotto la linea dritta dalla basetta al lato del pizzetto (in angolo attorno alla testa)
    angle = math.atan2(ax, f["ear_y"] - v.y)
    a0, z0 = f["goatee_angle"], f["lip_bottom"] - 0.012
    a1, z1 = f["sideburn_angle"], f["ear_mid"]
    if angle >= a0 - 0.05:
        k = max(0.0, min(1.0, (angle - a0) / (a1 - a0)))
        line = z0 + (z1 - z0) * k
        d = max(d, 1 - smoothstep(line - edge, line, v.z))
    # sotto il mento la barba finisce con un bordo morbido
    if v.z < f["chin_z"]:
        d *= 1 - smoothstep(f["chin_z"] - 0.004, f["chin_z"] - 0.02, v.z)
    return d


def skin_with_beard(body):
    """Pelle un po' più scura con barba corta e capelli rasati dipinti nella texture. Le zone si
    calcolano sulla mesh di base di MPFB (alta risoluzione, stesse UV della pelle del proxy)."""
    base = obj("angelo.body")
    mods = [(m, m.show_viewport) for m in base.modifiers]
    for m, _ in mods:
        m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get()
    ev = base.evaluated_get(dg)
    mesh = ev.to_mesh()
    vs = [base.matrix_world @ v.co for v in mesh.vertices]
    lips = [vs[i] for i in group_vertices(base, "lips")]
    lip_ids = set(group_vertices(base, "lips"))
    ears = [vs[i] for i in group_vertices(base, "ears")]
    scalp = set(group_vertices(base, "scalp", 0.3))
    f = dict(lip_top=max(v.z for v in lips), lip_bottom=min(v.z for v in lips), lip_hw=max(abs(v.x) for v in lips),
             ear_y=sum(v.y for v in ears) / len(ears), ear_mid=sum(v.z for v in ears) / len(ears))
    f["nose_bottom"] = f["lip_top"] + 0.017
    f["goatee_hw"] = f["lip_hw"] + 0.01
    corner = min((v for v in lips if v.x > 0), key=lambda v: -v.x)  # angolo della bocca
    f["goatee_angle"] = math.atan2(f["goatee_hw"], f["ear_y"] - corner.y)
    ear_x = max(abs(v.x) for v in ears)
    f["sideburn_angle"] = math.atan2(ear_x, 0.025)  # basetta: appena davanti all'orecchio
    lip_front = min(v.y for v in lips)
    chin_pts = [v for v in vs if abs(v.x) < 0.012 and v.y < lip_front + 0.035 and f["lip_bottom"] - 0.08 < v.z < f["lip_bottom"]]
    f["chin_z"] = min(v.z for v in chin_pts)
    ear_ids = set(group_vertices(base, "ears", 0.3))
    beard = [0.0 if i in lip_ids or i in ear_ids else beard_density(v, f) for i, v in enumerate(vs)]
    hair = [1.0 if i in scalp else 0.0 for i in range(len(vs))]

    src = material_image(body)
    arr = image_array(src)[:, :, :3] * np.array(COLORS["skin_tint"])
    size = arr.shape[0]
    beard_mask = np.zeros(arr.shape[:2], dtype=np.float32)
    hair_mask = np.zeros(arr.shape[:2], dtype=np.float32)
    uv = mesh.uv_layers.active.data
    for values, mask in ((beard, beard_mask), (hair, hair_mask)):
        tris, vals = [], []
        for poly in mesh.polygons:
            vv = [values[i] for i in poly.vertices]
            if max(vv) <= 0:
                continue
            loops = list(poly.loop_indices)
            for k in range(1, len(loops) - 1):
                tris.append([tuple(uv[loops[j]].uv) for j in (0, k, k + 1)])
                vals.append([vv[0], vv[k], vv[k + 1]])
        fill_values(mask, tris, vals)
    ev.to_mesh_clear()
    for m, shown in mods:
        m.show_viewport = shown

    # Peli corti: la maschera morbida moltiplicata per un rumore fine
    rng = np.random.default_rng(5)
    grain = blur(rng.random(arr.shape[:2]).astype(np.float32), 1, passes=1)
    grain = np.clip((grain - grain.mean()) * 2 + 0.9, 0.7, 1.0)
    # Barba di 2 mm: uniforme ma poco folta, la pelle si vede tra i peli
    stubble = np.clip((rng.random(arr.shape[:2]).astype(np.float32) - 0.5) * 1.2 + 0.6, 0.25, 1.0)
    beard_mask = blur(beard_mask, size // 1024) * stubble * BEARD_DENSITY
    hair_mask = np.clip(blur(hair_mask, size // 256) * 1.2, 0, 1) * grain * 0.92
    for mask, color in ((hair_mask, COLORS["hair"]), (beard_mask, COLORS["beard"])):
        m = mask[:, :, None]
        arr = arr * (1 - m) + np.array(color) * m
    rgba = np.concatenate([arr, np.ones(arr.shape[:2] + (1,), dtype=np.float32)], axis=2)
    img = scaled(new_image("angelo_skin", rgba))
    body.data.materials.clear()
    body.data.materials.append(simple_material("skin", image=img, roughness=0.6))
    print(f"[avatar] barba: mento a {f['chin_z']:.3f}, labbra {f['lip_bottom']:.3f}-{f['lip_top']:.3f}, capelli: {len(scalp)} vertici")


def noise(rng, size, cells, stretch=1.0):
    """Rumore morbido a più scale; stretch > 1 allunga le macchie in orizzontale."""
    field = np.zeros((size, size), dtype=np.float32)
    for octave, weight in ((1, 1.0), (2, 0.45), (4, 0.2), (8, 0.08)):
        cy, cx = cells * octave, max(1, int(cells * octave / stretch))
        g = rng.random((cy + 1, cx + 1)).astype(np.float32)

        def axis(n):
            t = np.linspace(0, n, size, endpoint=False)
            i = t.astype(int)
            f = t - i
            return i, f * f * (3 - 2 * f)
        iy, fy = axis(cy)
        ix, fx = axis(cx)
        top = g[iy][:, ix] * (1 - fx)[None, :] + g[iy][:, ix + 1] * fx[None, :]
        bottom = g[iy + 1][:, ix] * (1 - fx)[None, :] + g[iy + 1][:, ix + 1] * fx[None, :]
        field += weight * (top * (1 - fy)[:, None] + bottom * fy[:, None])
    return field


def camo(size, seed=3):
    """Mimetica woodland: sul fondo, tre strati di macchie indipendenti (chiare, scure, nere), con i
    bordi frastagliati come quelli stampati."""
    rng = np.random.default_rng(seed)
    colors = np.array(COLORS["camo"], dtype=np.float32)
    idx = np.zeros((size, size), dtype=np.int64)
    for layer, (cells, share) in enumerate(((26, 0.32), (28, 0.27), (34, 0.12)), start=1):
        field = noise(rng, size, cells, stretch=1.25)
        idx[field > np.quantile(field, 1 - share)] = layer
    return colors[idx]


# Zona dei jeans nella texture di male_casualsuit04 (coordinate UV): i due pezzi in basso a sinistra.
JEANS_UV = {"u_max": 0.72, "v_max": 0.585}  # jeans: tutta la metà bassa; maniche: a destra in alto


def clothes_texture(suit):
    """Una sola texture per maglia e pantaloncini: la maglia nera uniforme (le pieghe vengono dalla
    normal map), i jeans ridipinti in mimetica conservando cuciture e tasche."""
    src = image_array(material_image(suit))[:, :, :3]
    n = src.shape[0] // TEXTURE_SIZE
    src = src.reshape(TEXTURE_SIZE, n, TEXTURE_SIZE, n, 3).mean(axis=(1, 3))  # 2048 → 1024
    lum = src.mean(axis=2)
    detail = np.clip(lum / np.maximum(blur(lum, TEXTURE_SIZE // 64), 1e-3), 0.6, 1.35)[:, :, None]
    v, u = np.meshgrid(np.linspace(0, 1, TEXTURE_SIZE), np.linspace(0, 1, TEXTURE_SIZE), indexing="ij")
    jeans = (v < JEANS_UV["v_max"])[:, :, None]
    shirt = np.broadcast_to(np.array(COLORS["shirt"], dtype=np.float32), src.shape)
    rgb = np.where(jeans, camo(TEXTURE_SIZE) * detail, shirt)
    # cuciture attorno a tasca e patta delle cargo: un filo d'ombra lungo il bordo
    for u0, u1, v0, v1 in (CARGO["pocket_uv"], CARGO["flap_uv"]):
        inside = (u > u0) & (u < u1) & (v > v0) & (v < v1)
        edge = np.minimum.reduce([u - u0, u1 - u, v - v0, v1 - v])
        seam = inside & (edge > 0.004) & (edge < 0.0065)
        rgb[seam] *= 0.55
    return new_image("angelo_clothes", np.concatenate([rgb, np.ones(rgb.shape[:2] + (1,), dtype=np.float32)], axis=2))


OVERSIZE = {
    # Vestibilità da t-shirt oversize "boxy" (riferimento tshirt-vestibilita.png): dal petto in giù
    # il corpo della maglia cade dritto, largo quanto il petto più l'agio; spalle scese, maniche
    # larghe e dritte fino quasi al gomito, orlo sotto i fianchi
    "ease_top": 0.008,  # agio su spalle e collo
    "ease": 0.03,  # agio dal petto in giù
    "longer": 0.11,  # orlo sotto i fianchi, sulle cosce
    "follow_thighs": 0.6,  # quanto l'orlo segue le cosce piegate
    "sleeve_longer": 2.5,
    "sleeve_wider": 1.7,
    # poi la stoffa cade sul corpo: simulazione di tessuto con gravità e collisioni
    "drape_frames": 70,
    "collider": 0.01,  # spessore attorno al corpo (la stoffa non tocca la pelle)
}


def oversize(suit, arm, body):
    """Maglietta oversize boxy: prima la forma (dritta dal petto, maniche larghe), poi la stoffa
    cade sul corpo con una simulazione di tessuto, che dà pieghe e appoggio sulle spalle."""
    me = suit.data
    uv = me.uv_layers.active.data
    jeans, sleeve = set(), set()
    for loop in me.loops:
        u, v = uv[loop.index].uv
        if v < JEANS_UV["v_max"]:
            jeans.add(loop.vertex_index)
        elif u >= JEANS_UV["u_max"]:
            sleeve.add(loop.vertex_index)
    sleeve -= jeans
    mw = suit.matrix_world
    inv = mw.inverted()
    pts = [mw @ v.co for v in me.vertices]
    torso = [i for i in range(len(pts)) if i not in jeans and i not in sleeve]
    o = OVERSIZE
    shoulder_z = bone_world(arm, "upperarm_l").z
    chest_z = bone_world(arm, "spine_03").z
    waist_z = bone_world(arm, "spine_01").z
    hem_z = min(pts[i].z for i in torso)
    axis_y = bone_world(arm, "spine_03").y

    # Raggio del petto per direzione attorno al busto: sotto il petto la stoffa non rientra
    bins = 48
    chest_r = [0.0] * bins

    def polar(p):
        a = math.atan2(p.x, p.y - axis_y)
        return int((a + math.pi) / (2 * math.pi) * bins) % bins, math.hypot(p.x, p.y - axis_y)
    for i in torso:
        if abs(pts[i].z - chest_z) < 0.03:
            b, r = polar(pts[i])
            chest_r[b] = max(chest_r[b], r)
    for _ in range(2):  # direzioni senza campioni: dalle vicine
        chest_r = [r or max(chest_r[(b - 1) % bins], chest_r[(b + 1) % bins]) for b, r in enumerate(chest_r)]

    for i in torso:
        p = pts[i]
        b, r = polar(p)
        k = max(0.0, min(1.0, (shoulder_z - p.z) / (shoulder_z - chest_z)))
        target = r + o["ease_top"] + (o["ease"] - o["ease_top"]) * k
        if p.z < chest_z:
            target = max(r, chest_r[b]) + o["ease"]
        scale = target / max(r, 1e-6)
        p = Vector((p.x * scale, axis_y + (p.y - axis_y) * scale, p.z))
        if p.z < waist_z:
            p.z -= (waist_z - p.z) / (waist_z - hem_z) * o["longer"]
        pts[i] = p
    for i in sleeve:
        p = pts[i]
        side = "l" if p.x > 0 else "r"
        a = bone_world(arm, f"upperarm_{side}")
        d = (bone_world(arm, f"upperarm_{side}", tail=True) - a).normalized()
        t = (p - a).dot(d)
        r = p - a - d * t
        f = max(0.0, min(1.0, t / 0.05))  # attacco alla spalla invariato
        pts[i] = a + d * (t * (1 + (o["sleeve_longer"] - 1) * f)) + r * (1 + (o["sleeve_wider"] - 1) * f)
    for i, p in enumerate(pts):
        me.vertices[i].co = inv @ p
    me.update()

    # Maglia più fitta, perché la stoffa possa piegarsi (i jeans restano com'erano)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    shirt_ids = set(torso) | sleeve
    edges = [e for e in bm.edges if all(v.index in shirt_ids for v in e.verts)]
    bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)
    bm.to_mesh(me)
    bm.free()
    me.update()
    uv = me.uv_layers.active.data
    jeans = {l.vertex_index for l in me.loops if uv[l.index].uv[1] < JEANS_UV["v_max"]}
    torso = [i for i in range(len(me.vertices)) if i not in jeans]

    # Caduta della stoffa: il collo e i jeans restano fermi, il resto scende sul corpo
    pin = suit.vertex_groups.new(name="drape_pin")
    pin.add(list(jeans), 1.0, "REPLACE")
    bm = bmesh.new()
    bm.from_mesh(me)
    torso_set = set(torso)
    collar = [v.index for v in bm.verts if v.is_boundary and v.index in torso_set and (mw @ v.co).z > shoulder_z - 0.02]
    bm.free()
    pin.add(collar, 1.0, "REPLACE")
    collider = body.copy()
    collider.data = body.data.copy()
    bpy.context.collection.objects.link(collider)
    for m in list(collider.modifiers):
        collider.modifiers.remove(m)  # senza maschere: tutto il corpo fa da ostacolo
    # anche i pantaloncini fanno da ostacolo: una copia con i soli jeans
    shorts = suit.copy()
    shorts.data = me.copy()
    bpy.context.collection.objects.link(shorts)
    for m in list(shorts.modifiers):
        shorts.modifiers.remove(m)
    bm = bmesh.new()
    bm.from_mesh(shorts.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in jeans], context="VERTS")
    bm.to_mesh(shorts.data)
    bm.free()
    for c in (collider, shorts):
        c.modifiers.new("collisione", "COLLISION")
        c.collision.thickness_outer = o["collider"]
        c.collision.cloth_friction = 5.0
    cloth = suit.modifiers.new("stoffa", "CLOTH")
    bpy.context.view_layer.objects.active = suit
    bpy.ops.object.modifier_move_to_index(modifier=cloth.name, index=0)
    st = cloth.settings
    st.quality = 12
    st.mass = 0.3
    st.air_damping = 3.0
    st.tension_stiffness = st.compression_stiffness = 15
    st.shear_stiffness = 10
    st.bending_stiffness = 0.05  # cotone morbido
    st.vertex_group_mass = pin.name
    cloth.collision_settings.distance_min = 0.004
    cloth.collision_settings.use_self_collision = False
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, o["drape_frames"]
    cloth.point_cache.frame_start, cloth.point_cache.frame_end = 1, o["drape_frames"]
    before = [v.co.copy() for v in me.vertices]
    for f in range(1, o["drape_frames"] + 1):
        scene.frame_set(f)
    bpy.ops.object.modifier_apply(modifier=cloth.name)
    moved = [(v.co - c).length for v, c in zip(suit.data.vertices, before)]
    print(f"[avatar] stoffa: spostamento medio {sum(moved) / len(moved) * 100:.1f} cm, massimo {max(moved) * 100:.1f} cm")
    scene.frame_set(1)
    suit.vertex_groups.remove(suit.vertex_groups["drape_pin"])
    bpy.data.objects.remove(collider, do_unlink=True)
    bpy.data.objects.remove(shorts, do_unlink=True)

    # La parte bassa della maglia segue in parte le cosce, che nella posa si piegano in avanti
    from mathutils.kdtree import KDTree
    me = suit.data
    pts = [mw @ v.co for v in me.vertices]
    kd = KDTree(len(jeans))
    for i in jeans:
        kd.insert(pts[i], i)
    kd.balance()
    hip_z = bone_world(arm, "thigh_l").z + 0.04
    names = {g.index: g.name for g in suit.vertex_groups}
    for i in torso:
        p = pts[i]
        if p.z >= hip_z:
            continue
        f = o["follow_thighs"] * min(1.0, (hip_z - p.z) / max(hip_z - (hem_z - o["longer"]), 1e-3))
        _, j, _ = kd.find(p)
        own = {names[g.group]: g.weight for g in me.vertices[i].groups}
        near = {names[g.group]: g.weight for g in me.vertices[j].groups}
        for name in set(own) | set(near):
            w = own.get(name, 0.0) * (1 - f) + near.get(name, 0.0) * f
            suit.vertex_groups[name].add([i], w, "REPLACE")


CARGO = {
    # Cargo militari oversize (riferimento cargo.png): gambe larghe e dritte, appena svasate,
    # e una grande tasca a soffietto con patta sul lato esterno di ogni coscia
    "ease": 0.03,  # agio sul lato esterno della gamba
    "inner_ease": 0.008,  # agio all'interno coscia, dove le due gambe si toccano
    "flare": 0.012,  # in più all'orlo
    "hip_ease": 0.008,  # agio su fianchi e sedere
    "hang_from_thigh": 0.8,  # quota del peso del polpaccio passata alla coscia
    "pocket_height": 0.16,
    "pocket_width": 0.15,
    "pocket_above_hem": 0.065,  # dal fondo della tasca all'orlo
    "pocket_forward": 10,  # gradi: la tasca è appena spostata in avanti rispetto al fianco
    "pocket_depth": 0.011,  # quanto si gonfia il soffietto
    "flap_height": 0.05,
    # zone vuote della texture dove dipingere tasca e patta (u0, u1, v0, v1)
    "pocket_uv": (0.81, 0.99, 0.12, 0.40),
    "flap_uv": (0.81, 0.99, 0.43, 0.53),
}


def leg_frame(arm, side):
    """Asse della coscia, con le direzioni verso l'esterno e in avanti."""
    a = bone_world(arm, f"thigh_{side}")
    d = (bone_world(arm, f"thigh_{side}", tail=True) - a).normalized()
    out = Vector((1.0 if side == "l" else -1.0, 0, 0))
    out = (out - d * out.dot(d)).normalized()
    fwd = Vector((0, -1.0, 0))
    fwd = (fwd - d * fwd.dot(d) - out * fwd.dot(out)).normalized()
    return a, d, out, fwd


def jeans_vertices(me):
    uv = me.uv_layers.active.data
    return {l.vertex_index for l in me.loops if uv[l.index].uv[1] < JEANS_UV["v_max"]}


def cargo_shape(suit, arm):
    """Gambe da cargo oversize: sotto il cavallo ogni gamba diventa un tubo dritto, largo quanto la
    coscia in alto più l'agio, appena svasato verso l'orlo; fianchi e sedere un po' più morbidi."""
    me = suit.data
    jeans = jeans_vertices(me)
    mw = suit.matrix_world
    inv = mw.inverted()
    pts = {i: mw @ me.vertices[i].co for i in jeans}
    o = CARGO
    crotch_z = min(p.z for p in pts.values() if abs(p.x) < 0.02)
    hem_z = min(p.z for p in pts.values())
    top_z = max(p.z for p in pts.values())
    pelvis = bone_world(arm, "spine_01")
    frames = {s: leg_frame(arm, s) for s in "lr"}
    bins = 36

    def polar(p, s):
        a, d, out, fwd = frames[s]
        t = (p - a).dot(d)
        r = p - a - d * t
        th = math.atan2(r.dot(fwd), r.dot(out))
        return t, r, th, int((th + math.pi) / (2 * math.pi) * bins) % bins

    top = {s: [0.0] * bins for s in "lr"}
    for p in pts.values():
        if crotch_z - 0.06 < p.z < crotch_z - 0.025:
            s = "l" if p.x > 0 else "r"
            _, r, _, b = polar(p, s)
            top[s][b] = max(top[s][b], r.length)
    for s in "lr":
        for _ in range(3):
            top[s] = [r or max(top[s][(b - 1) % bins], top[s][(b + 1) % bins]) for b, r in enumerate(top[s])]

    for i, p in pts.items():
        # fianchi: un po' d'agio attorno al bacino, nullo alla cintura
        hw = smoothstep(top_z, top_z - 0.06, p.z)
        c = Vector((0, pelvis.y, p.z))
        rv = p - c
        if rv.length > 1e-6:
            p = c + rv * (1 + o["hip_ease"] * hw / rv.length)
        # gambe: tubo dritto sotto il cavallo
        w = smoothstep(crotch_z + 0.02, crotch_z - 0.05, p.z)
        if w > 0:
            s = "l" if p.x > 0 else "r"
            a, d, _, _ = frames[s]
            t, r, th, b = polar(p, s)
            rl = max(r.length, 1e-6)
            outer = (1 + math.cos(th)) / 2
            tn = max(0.0, min(1.0, (crotch_z - p.z) / (crotch_z - hem_z)))
            target = max(rl, top[s][b]) + o["inner_ease"] + (o["ease"] - o["inner_ease"]) * outer + o["flare"] * tn
            p = a + d * t + r * ((rl + w * (target - rl)) / rl)
        me.vertices[i].co = inv @ p
    me.update()

    # Le gambe larghe pendono dalla coscia: quando il ginocchio si piega l'orlo non segue il polpaccio
    vg = suit.vertex_groups
    for s in "lr":
        thigh = vg[f"thigh_{s}"]
        for bone in (f"calf_{s}", f"foot_{s}"):
            g = vg[bone]
            for i in jeans:
                try:
                    w = g.weight(i)
                except RuntimeError:
                    continue
                moved = w * o["hang_from_thigh"]
                g.add([i], w - moved, "REPLACE")
                try:
                    base = thigh.weight(i)
                except RuntimeError:
                    base = 0.0
                thigh.add([i], base + moved, "REPLACE")


def cargo_pockets(suit, arm):
    """Tasche a soffietto con patta sul lato esterno delle cosce: due griglie sulla superficie dei
    pantaloncini, gonfie al centro e rientranti ai bordi, con i pesi delle ossa presi dalla stoffa
    sotto. La patta ha un bordo inferiore spesso, così si legge anche in mimetica."""
    from mathutils.bvhtree import BVHTree
    from mathutils.kdtree import KDTree
    me = suit.data
    mw = suit.matrix_world
    inv = mw.inverted()
    rot = mw.to_3x3()
    jeans = jeans_vertices(me)
    world = [mw @ v.co for v in me.vertices]
    polys = [list(f.vertices) for f in me.polygons if all(i in jeans for i in f.vertices)]
    bvh = BVHTree.FromPolygons(world, polys)
    kd = KDTree(len(jeans))
    for i in jeans:
        kd.insert(world[i], i)
    kd.balance()
    hem_z = min(world[i].z for i in jeans)
    o = CARGO

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    deform = bm.verts.layers.deform.verify()
    uvl = bm.loops.layers.uv.active

    def add_grid(rows, uvs, normals):
        """rows: righe di punti (mondo); uvs: stesse dimensioni; normals: verso l'esterno."""
        verts = []
        for row, uvrow in zip(rows, uvs):
            vr = []
            for p in row:
                v = bm.verts.new(inv @ p)
                _, j, _ = kd.find(p)
                for g in me.vertices[j].groups:
                    v[deform][g.group] = g.weight
                vr.append(v)
            verts.append(vr)
        for r in range(len(rows) - 1):
            for c in range(len(rows[0]) - 1):
                quad = [verts[r][c], verts[r][c + 1], verts[r + 1][c + 1], verts[r + 1][c]]
                f = bm.faces.new(quad)
                f.smooth = True
                for loop, (rr, cc) in zip(f.loops, ((r, c), (r, c + 1), (r + 1, c + 1), (r + 1, c))):
                    loop[uvl].uv = uvs[rr][cc]
                f.normal_update()
                if (rot @ f.normal).dot(normals[r][c]) < 0:
                    f.normal_flip()  # le UV seguono i loop

    for side in "lr":
        a, d, out, fwd = leg_frame(arm, side)
        t_hem = (hem_z - a.z) / d.z
        t1 = t_hem - o["pocket_above_hem"]
        t0 = t1 - o["pocket_height"]
        thc = math.radians(o["pocket_forward"])

        def surface(th, t):
            origin = a + d * t
            dirv = out * math.cos(th) + fwd * math.sin(th)
            hit = bvh.ray_cast(origin, dirv, 0.4)[0]
            base = hit if hit is not None else origin + dirv * 0.1
            return base, (base - origin).normalized()
        r0 = (surface(thc, (t0 + t1) / 2)[0] - (a + d * (t0 + t1) / 2)).length
        half = o["pocket_width"] / 2 / r0

        def pocket_depth(s, h):
            bulge = (1 - abs(s) ** 6) * (1 - abs(h) ** 6)
            return -0.002 + (o["pocket_depth"] + 0.002) * bulge

        # tasca
        nx, ny = 9, 11
        u0, u1, v0, v1 = o["pocket_uv"]
        rows, uvs, nrm = [], [], []
        for j in range(ny):
            h = -1 + 2 * j / (ny - 1)
            row, uvrow, nrow = [], [], []
            for i in range(nx):
                s = -1 + 2 * i / (nx - 1)
                base, n = surface(thc + s * half, t0 + (h + 1) / 2 * (t1 - t0))
                row.append(base + n * pocket_depth(s, h))
                uvrow.append((u0 + (s + 1) / 2 * (u1 - u0), v1 - (h + 1) / 2 * (v1 - v0)))
                nrow.append(n)
            rows.append(row)
            uvs.append(uvrow)
            nrm.append(nrow)
        add_grid(rows, uvs, nrm)

        # patta: copre la parte alta della tasca, un po' più larga, con il bordo inferiore rivoltato
        fh = o["flap_height"] / o["pocket_height"] * 2
        u0, u1, v0, v1 = o["flap_uv"]
        rows, uvs, nrm = [], [], []
        nfy = 5
        for j in range(nfy + 1):
            h = -1.02 + (fh + 0.02) * min(j, nfy - 1) / (nfy - 1)
            row, uvrow, nrow = [], [], []
            for i in range(nx):
                s = (-1 + 2 * i / (nx - 1)) * 1.04
                base, n = surface(thc + s * half, t0 + (h + 1) / 2 * (t1 - t0))
                lift = pocket_depth(max(-1, min(1, s)), max(-1, h)) + 0.004
                if j == nfy:  # bordo: rientra verso la tasca
                    lift -= 0.005
                row.append(base + n * lift)
                vv = j / nfy
                uvrow.append((u0 + (s / 1.04 + 1) / 2 * (u1 - u0), v1 - vv * (v1 - v0)))
                nrow.append(n)
            rows.append(row)
            uvs.append(uvrow)
            nrm.append(nrow)
        add_grid(rows, uvs, nrm)

    bm.to_mesh(me)
    bm.free()
    me.update()


def clothes(arm, body):
    """Maglietta nera oversize a maniche corte e jeans trasformati in cargo mimetici oversize al ginocchio."""
    suit = obj("male_casualsuit04")
    normal = scaled(material_image(suit, "normal"))
    image = clothes_texture(suit)
    knee = min(bone_world(arm, "calf_l").z, bone_world(arm, "calf_r").z)
    cut = knee - SHORTS_BELOW_KNEE

    bm = bmesh.new()
    bm.from_mesh(suit.data)
    bm.transform(suit.matrix_world)
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, cut), plane_no=(0, 0, 1), clear_inner=True)
    bm.transform(suit.matrix_world.inverted())
    bm.to_mesh(suit.data)
    bm.free()

    cargo_shape(suit, arm)
    oversize(suit, arm, body)
    cargo_pockets(suit, arm)
    suit.data.materials.clear()
    suit.data.materials.append(simple_material("clothes", image=image, normal=normal, roughness=0.9))

    # Il corpo sotto i jeans era nascosto: ora le gambe sotto i pantaloncini si vedono
    hidden = body.vertex_groups["Delete.male_casualsuit04"]
    below = [i for i, v in enumerate(vertices_world(body)) if v.z < cut + 0.10]  # dentro le gambe larghe
    hidden.remove(below)
    # Le maniche larghe lasciano vedere il braccio: si nasconde solo il busto
    arm_x = bone_world(arm, "upperarm_l").x - 0.015
    hidden.remove([i for i, v in enumerate(vertices_world(body)) if abs(v.x) > arm_x])

    shoes = obj("shoes03")
    img = scaled(material_image(shoes))
    shoes.data.materials.clear()
    shoes.data.materials.append(simple_material("shoes", image=img, roughness=0.7))


def face_parts():
    """Occhi e sopracciglia: stesse texture, rimpicciolite, in materiali semplici."""
    eyes = obj("low-poly")
    img = scaled(material_image(eyes, ""), 256)
    eyes.data.materials.clear()
    eyes.data.materials.append(simple_material("eyes", image=img, roughness=0.3))
    brows = obj("eyebrow009")
    arr = image_array(scaled(material_image(brows, ""), 512)).copy()
    arr[:, :, :3] = np.array(COLORS["eyebrows"])  # sopracciglia scure e folte
    arr[:, :, 3] = np.clip(arr[:, :, 3] * 1.8, 0, 1)
    img = new_image("angelo_eyebrows", arr)
    brows.data.materials.clear()
    brows.data.materials.append(simple_material("eyebrows", color=None, image=img, roughness=0.9, alpha=True))


# Casco BTWIN MF500 (foto del prodotto su decathlon.it): calotta rigida nera opaca, bordo basso sulla
# fronte, ad arco sopra le orecchie, più basso dietro a coprire la nuca; imbottitura blu scuro;
# prese d'aria rettangolari; cinturini a Y davanti e dietro l'orecchio, chiusi sotto il mento.
HELMET = {
    # Calotta misurata sulle foto (viso-avanti/lato/dietro.jpeg) con un adattamento del contorno in
    # prospettiva. Coordinate rispetto al punto fra i centri degli occhi: y verso la nuca, z in alto,
    # metri. Pianta e profilo sono superellissi con lo stesso esponente.
    "center": (0.098, 0.045),  # y, z
    "radius": {"x": 0.119, "front": 0.150, "back": 0.138, "top": 0.125},
    "power": 2.13,
    "taper": 0.04,  # sotto l'equatore la calotta rientra appena
    "shell": 0.018,  # spessore visibile sul bordo
    # bordo inferiore (azimut in gradi da davanti, z): visiera sulla fronte, scende al rivetto
    # davanti all'orecchio, risale ad arco sopra l'orecchio, poi scende dietro fino alla nuca
    "rim": [(0, 0.021), (40, 0.022), (55, 0.018), (65, 0.015), (70, 0.006), (74, -0.004),
            (79, -0.008), (84, 0.002), (90, 0.008), (98, 0.011), (104, 0.011), (108, 0.005),
            (111, -0.006), (115, -0.026), (128, -0.038), (145, -0.043), (165, -0.045), (180, -0.042)],
    # prese d'aria, ripetute sui due lati: (azimut, z, larghezza in gradi, altezza, con cornice)
    "vents": [(23, 0.056, 15, 0.016, True), (45, 0.135, 11, 0.016, False), (90, 0.146, 10, 0.016, False),
              (142, 0.115, 15, 0.014, False), (157, 0.032, 17, 0.017, True), (159, -0.010, 16, 0.013, True)],
    "rivets": [(80, 0.013, 0.0085), (119, -0.005, 0.006)],  # (azimut, z, raggio) attacchi dei cinturini
    # adesivo sul lato destro, dietro (azimut, z, larghezza in gradi, altezza, rotazione in gradi)
    "sticker": (-123, 0.05, 15, 0.085, -8),
    "strap_width": 0.016,
}
COLORS.update({
    "helmet": (0.018, 0.018, 0.02),
    "helmet_liner": (0.012, 0.012, 0.014),  # imbottitura scura
    "helmet_vent": (0.004, 0.004, 0.005),
    "helmet_frame": (0.026, 0.026, 0.029),  # cornice incassata attorno alle prese d'aria
    "rivet": (0.008, 0.008, 0.009),
    "strap": (0.025, 0.03, 0.06),
    "sticker_white": (0.85, 0.82, 0.74),
    "sticker_orange": (0.95, 0.45, 0.06),
    "sticker_red": (0.65, 0.07, 0.04),
})


def ribbon(name, points, outward, width, mat):
    """Nastro piatto lungo una polilinea (cinturini): largo `width`, girato verso `outward(p)`."""
    bm = bmesh.new()
    rows = []
    for i, p in enumerate(points):
        a, b = points[max(i - 1, 0)], points[min(i + 1, len(points) - 1)]
        side = (b - a).cross(outward(p)).normalized() * (width / 2)
        rows.append((bm.verts.new(p - side), bm.verts.new(p + side)))
    for (a0, a1), (b0, b1) in zip(rows, rows[1:]):
        bm.faces.new((a0, a1, b1, b0))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(o)
    sol = o.modifiers.new("spessore", "SOLIDIFY")
    sol.thickness = 0.002
    sol.offset = 0
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=sol.name)
    o.data.materials.append(mat)
    return o


def helmet_point(theta, z):
    """Punto della calotta all'azimut `theta` (radianti, 0 davanti, positivo a sinistra) e quota z."""
    hc = HELMET
    cy, cz = hc["center"]
    r, p = hc["radius"], hc["power"]
    if z >= cz:
        s = max(0.0, 1 - abs((z - cz) / r["top"]) ** p) ** (1 / p)
    else:
        s = 1 - hc["taper"] * ((cz - z) / 0.1) ** 2
    c, sn = math.cos(theta), math.sin(theta)
    ex = 2 / p
    x = r["x"] * s * math.copysign(abs(sn) ** ex, sn)
    y = cy - (r["front"] if c > 0 else r["back"]) * s * math.copysign(abs(c) ** ex, c)
    return Vector((x, y, z))


def helmet_normal(theta, z):
    e = 1e-4
    a = helmet_point(theta + e, z) - helmet_point(theta - e, z)
    b = helmet_point(theta, z + e) - helmet_point(theta, z - e)
    n = a.cross(b).normalized()
    out = helmet_point(theta, z) - Vector((0, HELMET["center"][0], z))
    return n if n.dot(out) >= 0 else -n


def helmet_rim(theta):
    a = abs(math.degrees(theta))
    a = a if a <= 180 else 360 - a
    pts = HELMET["rim"]
    for (a0, z0), (a1, z1) in zip(pts, pts[1:]):
        if a <= a1:
            return z0 + (z1 - z0) * (a - a0) / (a1 - a0)
    return pts[-1][1]


def helmet(arm, body, lm):
    """Casco MF500 dalle foto: calotta a superellisse, bordo con l'arco sopra l'orecchio, prese
    d'aria, rivetti, rotella dietro, adesivo e cinturini come nel casco vero."""
    hc = HELMET
    cy, cz = hc["center"]
    r = hc["radius"]
    eyes = vertices_world(obj("low-poly"))
    origin = sum(eyes, Vector()) / len(eyes)  # fra i centri degli occhi

    def at(theta, z, lift=0.0):
        return origin + helmet_point(theta, z) + helmet_normal(theta, z) * lift

    # Calotta: meridiani dalla cima al bordo, fitti in alto dove la curva è stretta
    seg, rings = 64, 18
    bm = bmesh.new()
    top = bm.verts.new(origin + Vector((0, cy, cz + r["top"])))
    grid = []
    for j in range(1, rings + 1):
        row = []
        for i in range(seg):
            th = 2 * math.pi * i / seg
            upper = r["top"] * math.pi / 2
            u = j / rings * (upper + cz - helmet_rim(th))
            z = cz + r["top"] * math.cos(u / r["top"]) if u < upper else cz - (u - upper)
            row.append(bm.verts.new(origin + helmet_point(th, z)))
        grid.append(row)
    for i in range(seg):
        bm.faces.new((top, grid[0][(i + 1) % seg], grid[0][i]))
    for j in range(rings - 1):
        for i in range(seg):
            bm.faces.new((grid[j][i], grid[j][(i + 1) % seg], grid[j + 1][(i + 1) % seg], grid[j + 1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("helmet")
    bm.to_mesh(mesh)
    bm.free()
    h = bpy.data.objects.new("helmet", mesh)
    bpy.context.collection.objects.link(h)
    for name in ("helmet", "helmet_liner"):
        h.data.materials.append(simple_material(name, color=COLORS[name], roughness=0.55 if name == "helmet" else 0.9))
    sol = h.modifiers.new("spessore", "SOLIDIFY")
    sol.thickness = hc["shell"]
    sol.offset = -1  # verso l'interno
    sol.use_even_offset = True
    sol.material_offset = 1  # interno e bordo: imbottitura
    sol.material_offset_rim = 1
    bpy.context.view_layer.objects.active = h
    bpy.ops.object.modifier_apply(modifier=sol.name)
    for p in h.data.polygons:
        p.use_smooth = True
    rigid_skin(h, arm, "head")

    # Dettagli applicati sulla calotta: prese d'aria, cornici, rivetti, rotella, adesivo
    names = ("helmet_vent", "helmet_frame", "rivet", "sticker_white", "sticker_orange", "sticker_red")
    bm = bmesh.new()

    def patch(theta0, z0, width_deg, height, mat, lift, rot=0.0, power=4.0, n=20):
        """Toppa (rettangolo arrotondato o ellisse) aderente alla calotta."""
        ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        ring = []
        for k in range(n):
            a = 2 * math.pi * k / n
            u = math.copysign(abs(math.cos(a)) ** (2 / power), math.cos(a))
            v = math.copysign(abs(math.sin(a)) ** (2 / power), math.sin(a))
            u, v = u * ca - v * sa, u * sa + v * ca
            ring.append(bm.verts.new(at(theta0 + math.radians(u * width_deg / 2), z0 + v * height / 2, lift)))
        center = bm.verts.new(at(theta0, z0, lift))
        for k in range(n):
            f = bm.faces.new((center, ring[k], ring[(k + 1) % n]))
            f.material_index = names.index(mat)
            f.smooth = True

    for az, z, width, height, framed in hc["vents"]:
        for sx in (1, -1):
            th = math.radians(az) * sx
            if framed:
                patch(th, z, width * 1.35, height * 1.9, "helmet_frame", 0.0012)
            patch(th, z, width, height, "helmet_vent", 0.002)
    az, z, width, height, rot = hc["sticker"]
    th = math.radians(az)
    patch(th, z, width, height, "sticker_white", 0.0012, rot, power=2, n=28)
    patch(th + math.radians(width * 0.08), z, width * 0.62, height * 0.84, "sticker_orange", 0.002, rot, power=2, n=28)
    patch(th - math.radians(width * 0.2), z + height * 0.04, width * 0.36, height * 0.78, "sticker_red", 0.0026, rot, power=2, n=24)

    def disc(theta, z, radius, depth, inset=0.0, segments=14):
        p = at(theta, z) - helmet_normal(theta, z) * inset
        rot_m = helmet_normal(theta, z).to_track_quat("Z", "Y").to_matrix().to_4x4()
        m = Matrix.Translation(p) @ rot_m @ Matrix.Diagonal((radius, radius, depth, 1))
        res = bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=6, radius=1.0, matrix=m)
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = names.index("rivet")
            f.smooth = True

    rivets = {}
    for az, z, radius in hc["rivets"]:
        for sx in (1, -1):
            disc(math.radians(az) * sx, z, radius, radius * 0.45)
            rivets[(az, sx)] = at(math.radians(az) * sx, z, 0.003)
    # rotella di regolazione sotto il bordo, dietro al centro
    disc(math.pi, helmet_rim(math.pi) + 0.004, 0.013, 0.008, inset=0.014)
    mesh = bpy.data.meshes.new("helmet_details")
    bm.to_mesh(mesh)
    bm.free()
    details = bpy.data.objects.new("helmet_details", mesh)
    bpy.context.collection.objects.link(details)
    for name in names:
        details.data.materials.append(simple_material(name, color=COLORS[name], roughness=0.3 if name == "rivet" else 0.7))
    rigid_skin(details, arm, "head")

    # Cinturini: dal rivetto davanti all'orecchio e da quello dietro scendono al passante sotto
    # l'orecchio, poi il sottogola passa sotto il mento con la fibbia sul lato destro
    from mathutils.bvhtree import BVHTree
    vs = vertices_world(body)
    tree = BVHTree.FromPolygons(vs, [p.vertices for p in body.data.polygons])
    ear_x = max(abs(v.x) for v in (vs[i] for i in group_vertices(body, "ears")))
    near_chin = [v for v in vs if abs(v.x) < 0.02 and lm["lip_bottom"] - 0.09 < v.z < lm["lip_bottom"] and v.y < lm["head_front"] + 0.06]
    chin = min(near_chin, key=lambda v: v.z)
    strap_mat = simple_material("strap", color=COLORS["strap"], roughness=0.8)
    rivet_mat = details.data.materials[names.index("rivet")]

    def outside(p, gap=0.005):
        loc, normal, _, _ = tree.find_nearest(p)
        if loc is not None and (p - loc).dot(normal) < gap:
            return loc + normal * gap
        return p

    def path(points, step=0.008):
        out = []
        for a, b in zip(points, points[1:]):
            n = max(1, int((b - a).length / step))
            out += [a.lerp(b, k / n) for k in range(n)]
        out.append(points[-1])
        for _ in range(3):  # fuori dalla pelle, poi lisciato
            out = [outside(p) for p in out]
            out = [out[0]] + [(out[k - 1] + out[k] * 2 + out[k + 1]) / 4 for k in range(1, len(out) - 1)] + [out[-1]]
        return [outside(p) for p in out]

    def box(name, center, size, mat):
        bpy.ops.mesh.primitive_cube_add(size=1, location=center)
        b = bpy.context.active_object
        b.name = name
        b.scale = size
        bpy.ops.object.transform_apply(scale=True)
        b.data.materials.append(mat)
        rigid_skin(b, arm, "head")

    head_axis = origin + Vector((0, cy, 0))
    for sx in (1, -1):
        junction = outside(Vector((sx * (ear_x - 0.004), lm["ear_y"] - 0.028, lm["ear_bottom"] - 0.035)), 0.008)
        under_jaw = Vector((sx * 0.045, chin.y + 0.04, chin.z - 0.004))
        below_chin = Vector((0.0, chin.y + 0.03, chin.z - 0.012))
        front = path([rivets[(hc["rivets"][0][0], sx)], junction])
        back = path([rivets[(hc["rivets"][1][0], sx)], junction])
        chin_strap = path([junction, under_jaw, below_chin])

        def away(p):
            return (p - Vector((head_axis.x, head_axis.y, p.z))).normalized()
        for k, pts in enumerate((front, back, chin_strap)):
            s = ribbon(f"helmet_strap_{'lr'[sx < 0]}{k}", pts, away, hc["strap_width"], strap_mat)
            rigid_skin(s, arm, "head")
        box(f"helmet_slider_{'lr'[sx < 0]}", junction, (0.008, 0.022, 0.014), rivet_mat)
    box("helmet_buckle", Vector((-0.022, chin.y + 0.035, chin.z - 0.013)), (0.03, 0.02, 0.008), rivet_mat)
    print(f"[avatar] casco: {len(h.data.polygons)} facce di calotta, {len(details.data.polygons)} di dettagli")
    return h


PADS = {
    # Protezioni sul modello delle ENNUI Street: tela nera tipo denim imbottita, guscio rigido
    # piatto in plastica con rivetti, strap elastico in alto con l'etichetta (senza logo).
    # t: distanza lungo l'arto dall'articolazione (negativa verso il tronco), in metri
    "knee": {
        "t": (-0.115, 0.12), "rows": 11, "around": 20, "pad": 0.009,
        "cap": {"tc": 0.015, "w": 0.056, "h": 0.073, "taper": 0.08, "lift": 0.012, "flat": 1.7,
                "dome": 0.30, "thick": 0.008, "rivets": [(0.72, 0.8), (0.93, 0.02), (0.7, -0.8)]},
        "straps": [(-0.112, -0.074, True)],
    },
    "elbow": {
        "t": (-0.085, 0.085), "rows": 9, "around": 16, "pad": 0.007,
        "cap": {"tc": 0.0, "w": 0.042, "h": 0.054, "taper": 0.06, "lift": 0.010, "flat": 1.7,
                "dome": 0.22, "thick": 0.007, "rivets": [(0.7, 0.76), (0.7, -0.76)]},
        "straps": [(-0.083, -0.056, True)],
    },
    "wrist": {
        # polsiera: tela attorno a polso e palmo, stecche rigide su dorso e palmo, tre strap a velcro
        "t": (-0.095, 0.05), "rows": 8, "around": 16, "pad": 0.002,
        "splint": {"w": 0.017, "t": (-0.085, 0.04), "height": 0.0045},
        "straps": [(-0.075, -0.05, False), (-0.022, 0.006, True), (0.022, 0.045, False)],
    },
}


def twill_texture(size=128):
    """Tela diagonale nera (tipo denim): fili alternati e piccole irregolarità."""
    y, x = np.mgrid[0:size, 0:size]
    yarn = np.where(((x + y) // 2) % 2 == 0, 1.25, 0.8).astype(np.float32)
    rng = np.random.default_rng(5)
    slub = 0.85 + 0.3 * blur(rng.random((size, size)).astype(np.float32), 1, passes=1)
    rgb = np.array(COLORS["pad_fabric"], dtype=np.float32)[None, None, :] * (yarn * slub)[:, :, None]
    return new_image("pad_twill", np.concatenate([rgb, np.ones((size, size, 1), dtype=np.float32)], axis=2))


class Limb:
    """Arto attorno a un'articolazione: asse spezzato (segmento sopra e sotto), con la pelle
    misurata sul corpo lanciando raggi dall'asse."""

    def __init__(self, bvhs, origin, d_up, d_low, front):
        self.bvhs, self.o = bvhs, origin
        self.d1, self.d2 = d_up.normalized(), d_low.normalized()
        self.front = front

    def point(self, t):
        return self.o + (self.d1 if t < 0 else self.d2) * t

    def frame(self, t):
        k = smoothstep(-0.04, 0.04, t)
        d = (self.d1 * (1 - k) + self.d2 * k).normalized()
        f = (self.front - d * self.front.dot(d)).normalized()
        return d, f, d.cross(f)

    def direction(self, th, t):
        _, f, r = self.frame(t)
        return f * math.cos(th) + r * math.sin(th)

    def skin(self, th, t):
        """Distanza della pelle; i quadrilateri del corpo non sono piani e il render li può dividere
        in triangoli in due modi: vale la superficie più esterna."""
        dists = []
        for bvh in self.bvhs:
            hit = bvh.ray_cast(self.point(t), self.direction(th, t), 0.25)[0]
            if hit is not None:
                dists.append((hit - self.point(t)).length)
        return max(dists) if dists else None


class PadMesh:
    """Mesh costruita a griglie, con UV e pesi delle ossa per vertice."""

    def __init__(self):
        self.v, self.w, self.faces = [], [], []

    def grid(self, P, W, mat, ref, UV=None, wrap=False):
        """P, W: righe di punti e pesi; UV: righe con una colonna in più se wrap; ref: (riga, verso
        esterno) per orientare le facce."""
        base = len(self.v)
        ncol = len(P[0])
        for rp, rw in zip(P, W):
            self.v.extend(rp)
            self.w.extend(rw)
        idx = lambda j, i: base + j * ncol + (i % ncol)
        new = []
        for j in range(len(P) - 1):
            for i in range(ncol if wrap else ncol - 1):
                q = (idx(j, i), idx(j, i + 1), idx(j + 1, i + 1), idx(j + 1, i))
                uv = (UV[j][i], UV[j][i + 1], UV[j + 1][i + 1], UV[j + 1][i]) if UV else ((0, 0),) * 4
                new.append([q, mat, uv])
        j, out = ref
        q = new[j * (ncol if wrap else ncol - 1)][0]
        n = (self.v[q[1]] - self.v[q[0]]).cross(self.v[q[3]] - self.v[q[0]])
        if n.dot(out) < 0:
            for f in new:
                f[0], f[2] = f[0][::-1], f[2][::-1]
        self.faces.extend(new)

    def fan(self, center, wc, ring, wring, mat, out):
        c = len(self.v)
        self.v.append(center)
        self.w.append(wc)
        s = len(self.v)
        self.v.extend(ring)
        self.w.extend(wring)
        n = len(ring)
        tris = [[(c, s + i, s + (i + 1) % n), mat, ((0, 0),) * 3] for i in range(n)]
        a, b = self.v[s] - center, self.v[s + 1] - center
        if a.cross(b).dot(out) < 0:
            for f in tris:
                f[0], f[2] = f[0][::-1], f[2][::-1]
        self.faces.extend(tris)
        return s

    def build(self, name, arm, mats):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(p) for p in self.v], [], [f[0] for f in self.faces])
        uv = me.uv_layers.new(name="UVMap")
        for poly, f in zip(me.polygons, self.faces):
            poly.material_index = f[1]
            poly.use_smooth = True
            for k, li in enumerate(poly.loop_indices):
                uv.data[li].uv = f[2][k]
        for m in mats:
            me.materials.append(m)
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        groups = {}
        for i, w in enumerate(self.w):
            for g, x in w.items():
                if g not in groups:
                    groups[g] = o.vertex_groups.new(name=g)
                groups[g].add([i], x, "REPLACE")
        o.parent = arm
        o.modifiers.new("Armature", "ARMATURE").object = arm
        return o


def mix(a, b, k):
    out = {g: a.get(g, 0.0) * (1 - k) + b.get(g, 0.0) * k for g in set(a) | set(b)}
    out = {g: w for g, w in out.items() if w > 1e-3}
    s = sum(out.values()) or 1.0
    return {g: w / s for g, w in out.items()}


def build_pad(name, arm, limb, spec, weights_at, mats):
    """Una protezione: manicotto di tela imbottito, guscio rigido (o stecche), strap ed etichetta."""
    from mathutils.bvhtree import BVHTree
    FABRIC, PLASTIC, ELASTIC, LABEL, METAL = range(5)
    pm = PadMesh()
    n_th, rows = spec["around"], spec["rows"]
    t0, t1 = spec["t"]
    ths = [2 * math.pi * i / n_th for i in range(n_th)]
    ths = [th - 2 * math.pi if th > math.pi else th for th in ths]
    ts = [t0 + (t1 - t0) * j / (rows - 1) for j in range(rows)]

    # pelle: raggi misurati, senza buchi e lisciati attorno e lungo l'arto
    R = []
    for t in ts:
        row = [limb.skin(th, t) for th in ths]
        valid = sorted(r for r in row if r)
        med = valid[len(valid) // 2]
        raw = [min(r, med * 1.6) if r else med for r in row]
        row = raw
        for _ in range(3):
            row = [(row[i - 1] + 2 * row[i] + row[(i + 1) % n_th]) / 4 for i in range(n_th)]
        R.append([max(a, b) for a, b in zip(row, raw)])  # lisciata, ma mai dentro la pelle
    R = [[max(R[j][i], (R[max(j - 1, 0)][i] + 2 * R[j][i] + R[min(j + 1, rows - 1)][i]) / 4) for i in range(n_th)]
         for j in range(rows)]

    # guscio rigido: cilindro più piatto della gamba, curvo anche in lunghezza
    cap = spec.get("cap")
    if cap:
        dc, fc, rc = limb.frame(cap["tc"])
        oc = limb.point(cap["tc"])
        r0 = limb.skin(0.0, cap["tc"])
        big = r0 * cap["flat"]
        capw = weights_at(oc + fc * r0)

        def half_w(y):
            return cap["w"] * (1 + cap["taper"] * y / cap["h"])

        def cap_point(x, y, h):
            c = oc - dc * y + fc * (r0 + cap["lift"] - y * y / (2 * cap["dome"]) - big)
            u = fc * math.cos(x / big) + rc * math.sin(x / big)
            return c + u * (big + h), u

        def outline(phi, s):
            cx, cy = math.cos(phi), math.sin(phi)
            y = s * cap["h"] * math.copysign(abs(cy) ** 0.5, cy)
            return s * half_w(y) * math.copysign(abs(cx) ** 0.5, cx), y

        # sotto il guscio, per capire fin dove gonfiare l'imbottitura
        gx, gy = 14, 14
        under = [[cap_point(half_w(0) * 1.25 * (2 * i / gx - 1), cap["h"] * 1.25 * (2 * j / gy - 1), -0.0015)[0]
                  for i in range(gx + 1)] for j in range(gy + 1)]
        verts = [p for row in under for p in row]
        polys = [(j * (gx + 1) + i, j * (gx + 1) + i + 1, (j + 1) * (gx + 1) + i + 1, (j + 1) * (gx + 1) + i)
                 for j in range(gy) for i in range(gx)]
        under_bvh = BVHTree.FromPolygons(verts, polys)

    def offset(j, i):
        th, t = ths[i], ts[j]
        front = max(0.0, math.cos(th))
        off = 0.005 + spec["pad"] * front ** 1.5
        fp = 0.0
        if cap:
            hit = under_bvh.ray_cast(limb.point(t), limb.direction(th, t), 0.3)[0]
            if hit is not None:
                y = -(hit - oc).dot(dc)
                x = (hit - oc).dot(rc)
                rho = ((abs(x) / half_w(y)) ** 4 + (abs(y) / cap["h"]) ** 4) ** 0.25
                fp = smoothstep(1.2, 0.98, rho)
                target = (hit - limb.point(t)).length - R[j][i]
                off += (max(0.003, target) - off) * fp  # sotto il guscio la tela arriva al guscio
        sp = spec.get("splint")
        if sp:
            for centre in (0.0, math.pi):  # dorso e palmo
                dth = abs((th - centre + math.pi) % (2 * math.pi) - math.pi)
                across = smoothstep(sp["w"] * 1.3, sp["w"] * 0.7, dth * R[j][i])
                along = smoothstep(sp["t"][0], sp["t"][0] + 0.012, t) * smoothstep(sp["t"][1], sp["t"][1] - 0.012, t)
                off += sp["height"] * across * along
        return off, fp

    OFF = [[offset(j, i) for i in range(n_th)] for j in range(rows)]

    def at(j, i, extra=0.0, t=None):
        tt = ts[j] if t is None else t
        u = limb.direction(ths[i], tt)
        return limb.point(tt) + u * (R[j][i] + extra), u

    def uv_of(i, t):
        return (i / n_th * 2 * math.pi * 0.05 / 0.03, t / 0.03)

    # manicotto: dall'orlo interno (sulla pelle) fuori, lungo l'arto, e di nuovo dentro
    P, W, UV = [], [], []
    order = [(0, 0.0012)] + [(j, None) for j in range(rows)] + [(rows - 1, 0.0012)]
    for j, fixed in order:
        prow, wrow = [], []
        for i in range(n_th):
            off, fp = OFF[j][i]
            p, _ = at(j, i, fixed if fixed is not None else off)
            prow.append(p)
            own = weights_at(at(j, i)[0])
            wrow.append(mix(own, capw, fp) if cap else own)
        P.append(prow)
        W.append(wrow)
        UV.append([uv_of(i, ts[j] + (0.004 if fixed is not None else 0)) for i in range(n_th + 1)])
    pm.grid(P, W, FABRIC, (1, at(1, 0)[1]), UV, wrap=True)

    # strap elastici (con etichetta senza scritte sul davanti)
    for ta, tb, label in spec["straps"]:
        ja = min(range(rows), key=lambda j: abs(ts[j] - ta))
        jb = min(range(rows), key=lambda j: abs(ts[j] - tb))
        P, W = [], []
        for t, lift, j in ((ta, 0.0, ja), (ta, 0.0028, ja), (tb, 0.0028, jb), (tb, 0.0, jb)):
            jj = j
            prow, wrow = [], []
            for i in range(n_th):
                p, _ = at(jj, i, OFF[jj][i][0] + lift, t)
                prow.append(p)
                wrow.append(weights_at(at(jj, i)[0]))
            P.append(prow)
            W.append(wrow)
        UV = [[uv_of(i, t) for i in range(n_th + 1)] for t in (ta, ta + 0.002, tb - 0.002, tb)]
        pm.grid(P, W, ELASTIC, (1, at(ja, 0)[1]), UV, wrap=True)
        if label:
            lw = 0.028 if cap else 0.02
            P, W = [], []
            for y, lift in ((ta + 0.004, 0.0035), (ta + 0.005, 0.0052), (tb - 0.005, 0.0052), (tb - 0.004, 0.0035)):
                jj = min(range(rows), key=lambda j: abs(ts[j] - y))
                prow, wrow = [], []
                for k, x in enumerate((-lw, -lw + 0.001, lw - 0.001, lw)):
                    th = x / R[jj][0]
                    u = limb.direction(th, y)
                    edge = 0 if k in (0, 3) else 1
                    prow.append(limb.point(y) + u * (R[jj][0] + OFF[jj][0][0] + (lift if edge else 0.0035)))
                    wrow.append(weights_at(limb.point(y) + u * R[jj][0]))
                P.append(prow)
                W.append(wrow)
            pm.grid(P, W, LABEL, (1, limb.direction(0.0, (ta + tb) / 2)))

    if cap:
        # guscio: anelli concentrici, piatto in cima, con il bordo arrotondato che scende nella tela
        T = cap["thick"]
        segs = 24
        prof = [(0.45, T), (0.8, T * 0.98), (0.93, T * 0.88), (0.985, T * 0.6), (1.0, T * 0.25), (0.99, -0.003)]
        P, W = [], []
        for s, h in prof:
            P.append([cap_point(*outline(2 * math.pi * k / segs, s), h)[0] for k in range(segs)])
            W.append([capw] * segs)
        pm.grid(P, W, PLASTIC, (1, fc), wrap=True)
        pm.fan(cap_point(0.0, 0.0, T)[0], capw, P[0], [capw] * segs, PLASTIC, fc)
        # rivetti: occhielli metallici con il foro scuro
        for rx, ry in cap["rivets"]:
            for sx in (-1, 1):
                y = ry * cap["h"]
                x = sx * rx * half_w(y)
                c, n = cap_point(x, y, T)
                a = n.orthogonal().normalized()
                b = n.cross(a)
                ring = lambda rad, h: [c + n * h + (a * math.cos(2 * math.pi * k / 6) + b * math.sin(2 * math.pi * k / 6)) * rad for k in range(6)]
                P = [ring(0.0058, -0.0006), ring(0.0058, 0.0012), ring(0.0034, 0.0014), ring(0.003, -0.0004)]
                pm.grid(P, [[capw] * 6] * 4, METAL, (1, n), wrap=True)
                pm.fan(c + n * -0.0004, capw, ring(0.003, -0.0004), [capw] * 6, PLASTIC, n)

    o = pm.build(name, arm, mats)
    return o, ((oc + fc * (r0 + cap["lift"]), capw) if cap else None)


def body_bvhs(body):
    """La pelle per i raggi: i quadrilateri del corpo non sono piani e il render li può dividere in
    triangoli in due modi, quindi due alberi, uno per divisione."""
    from mathutils.bvhtree import BVHTree
    world = vertices_world(body)
    tris_a, tris_b = [], []
    for p in body.data.polygons:
        v = list(p.vertices)
        if len(v) == 4:
            tris_a += [(v[0], v[1], v[2]), (v[0], v[2], v[3])]
            tris_b += [(v[0], v[1], v[3]), (v[1], v[2], v[3])]
        else:
            tris_a.append(tuple(v))
            tris_b.append(tuple(v))
    return (BVHTree.FromPolygons(world, tris_a), BVHTree.FromPolygons(world, tris_b))


def shorts_over_pad(arm, centre, capw):
    """L'orlo dei cargo ricade sopra la ginocchiera: davanti al ginocchio la stoffa si muove come
    il guscio, così quando il ginocchio si piega il guscio resta sotto i pantaloncini."""
    suit = obj("male_casualsuit04")
    me = suit.data
    mw = suit.matrix_world
    names = {g.index: g.name for g in suit.vertex_groups}
    for i in jeans_vertices(me):
        p = mw @ me.vertices[i].co
        k = smoothstep(0.14, 0.07, (p - centre).length) * smoothstep(0.03, -0.02, p.y - centre.y)
        if k <= 0:
            continue
        own = {names[g.group]: g.weight for g in me.vertices[i].groups}
        for name, w in mix(own, capw, k).items():
            g = suit.vertex_groups.get(name) or suit.vertex_groups.new(name=name)
            g.add([i], w, "REPLACE")
        for name in set(own) - set(mix(own, capw, k)):
            suit.vertex_groups[name].remove([i])


def pads(arm, body):
    """Ginocchiere, gomitiere e polsiere (PADS), pesate sulle ossa come la pelle che coprono."""
    from mathutils.kdtree import KDTree
    world = vertices_world(body)
    bvh = body_bvhs(body)
    kd = KDTree(len(world))
    for i, p in enumerate(world):
        kd.insert(p, i)
    kd.balance()
    bones = {b.name for b in arm.data.bones}
    names = {g.index: g.name for g in body.vertex_groups}

    def weights_at(p):
        _, j, _ = kd.find(p)
        w = {names[g.group]: g.weight for g in body.data.vertices[j].groups if names[g.group] in bones and g.weight > 1e-3}
        return mix(w, w, 0.0)

    fabric = simple_material("pad_fabric", image=twill_texture(), roughness=0.92)
    plastic = simple_material("pad_cap", color=COLORS["pad_cap"], roughness=0.42)
    elastic = simple_material("pad_strap", color=COLORS["pad_strap"], roughness=0.85)
    label = simple_material("pad_label", color=COLORS["pad_label"], roughness=0.7)
    metal = simple_material("pad_rivet", color=COLORS["pad_rivet"], roughness=0.35)
    next(n for n in metal.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Metallic"].default_value = 0.9
    mats = [fabric, plastic, elastic, label, metal]

    parts = []
    for side, x in (("l", 1.0), ("r", -1.0)):
        knee = Limb(bvh, bone_world(arm, f"calf_{side}"),
                    bone_world(arm, f"calf_{side}") - bone_world(arm, f"thigh_{side}"),
                    bone_world(arm, f"calf_{side}", tail=True) - bone_world(arm, f"calf_{side}"), Vector((0, -1, 0)))
        pad, (centre, capw) = build_pad(f"knee_pad_{side}", arm, knee, PADS["knee"], weights_at, mats)
        parts.append(pad)
        shorts_over_pad(arm, centre, capw)

        up = bone_world(arm, f"lowerarm_{side}") - bone_world(arm, f"upperarm_{side}")
        low = bone_world(arm, f"lowerarm_{side}", tail=True) - bone_world(arm, f"lowerarm_{side}")
        tip = up.normalized() - low.normalized()  # la punta del gomito
        elbow = Limb(bvh, bone_world(arm, f"lowerarm_{side}"), up, low, tip)
        parts.append(build_pad(f"elbow_pad_{side}", arm, elbow, PADS["elbow"], weights_at, mats)[0])

        wrist_p = bone_world(arm, f"hand_{side}")
        hand = bone_world(arm, f"middle_01_{side}") - wrist_p
        across = bone_world(arm, f"thumb_01_{side}") - bone_world(arm, f"pinky_01_{side}")
        back = -hand.cross(across) * x  # dorso della mano
        wrist = Limb(bvh, wrist_p, low, hand, back)
        parts.append(build_pad(f"wrist_guard_{side}", arm, wrist, PADS["wrist"], weights_at, mats)[0])
    return parts


SKATE = {
    # Pattini aggressive sul modello delle foto cult*.jpg (scarpetta rigida nera, soul plate,
    # telaio piatto con H-block, 4 ruote grigie), senza loghi né scritte. Misure in metri; s va
    # dal tallone (0) alla punta (length), z dalla pianta del piede.
    "length": 0.285,
    "heel_gap": 0.008,  # il guscio sporge dietro la scarpa di MakeHuman
    "shell_bottom": -0.012,
    "shell_top": 0.165,  # il guscio sale fino allo strap attorno alla caviglia
    "soul": (-0.034, 0.012),  # piastra: fondo, quanto sale sul tallone
    "frame": {"top": -0.034, "bottom": -0.062, "half_width": 0.017, "half_length": 0.106, "centre": 0.47},
    "wheel": {"radius": 0.028, "half_width": 0.012, "axles": (-0.098, -0.038, 0.038, 0.098), "below": 0.014},
    "strap": (0.132, 0.158),
    "liner": 0.03,  # quanto il collo imbottito esce sopra la cuffia
}


def build_skate(side, arm, limb, mats):
    SHELL, SOUL, FRAME, WHEEL, HUB, STRAP, LINER, LACE = range(8)
    o = SKATE
    pm = PadMesh()
    foot = {f"foot_{side}": 1.0}
    calf = {f"calf_{side}": 1.0}
    head = bone_world(arm, f"foot_{side}")
    ball = bone_world(arm, f"ball_{side}", tail=True)
    U = Vector((0, 0, 1))
    F = Vector((ball.x - head.x, ball.y - head.y, 0)).normalized()
    out = U.cross(F) * (1 if side == "l" else -1)  # verso l'esterno del piede
    shoe = [obj("shoes03").matrix_world @ v.co for v in obj("shoes03").data.vertices]
    shoe = [p for p in shoe if (p.x > 0) == (side == "l")]
    back = max((p - head).dot(-F) for p in shoe) + o["heel_gap"]
    mid = sum(p.x for p in shoe) / len(shoe)
    origin = Vector((mid, 0, 0)) + Vector((0, head.y, 0)) - F * back
    origin.z = 0.0
    L = o["length"]

    def P(s, lat, z):
        return origin + F * s + out * lat + U * z

    # --- scarpetta: sezioni a superellisse lungo il piede, chiuse in tallone e punta
    def rounding(s, start, end):
        """Fattore per chiudere un'estremità come un quarto di ellisse: 1 lontano, ~0 all'estremità."""
        x = min(1.0, max(0.0, (s - start) / (end - start)))
        return 0.06 + 0.94 * math.sqrt(max(0.0, 1 - x * x))

    def width(s, grow=0.0):
        w = 0.088 + 0.02 * smoothstep(0.02, 0.19, s) + grow
        return w * rounding(s, L - 0.055, L + grow / 2) * rounding(s, 0.04, -grow / 2)

    def top(s):
        z = o["shell_top"] - 0.095 * smoothstep(0.1, 0.22, s) - 0.016 * smoothstep(0.22, L, s)
        zb = o["shell_bottom"]
        return zb + (z - zb) * (0.25 + 0.75 * rounding(s, L - 0.045, L))

    def section(s, w, zb, zt, n, k, m):
        a = 2 * math.pi * k / m
        c, sn = math.cos(a), math.sin(a)
        lat = w / 2 * math.copysign(abs(c) ** (2 / n), c)
        z = (zb + zt) / 2 + (zt - zb) / 2 * math.copysign(abs(sn) ** (2 / n), sn)
        return P(s, lat, z)

    def bend(p):
        """Pesi: in basso il piede, la parte alta attorno alla caviglia segue lo stinco (come la
        cuffia snodata dei pattini veri)."""
        z = (p - origin).dot(U)
        s = (p - origin).dot(F)
        return mix(foot, calf, smoothstep(0.08, 0.15, z) * smoothstep(0.2, 0.13, s))

    def loft(stations, w_of, zb_of, zt_of, n, m, mat):
        rows = [[section(s, w_of(s), zb_of(s), zt_of(s), n, k, m) for k in range(m)] for s in stations]
        pm.grid(rows, [[bend(p) for p in r] for r in rows], mat, (len(rows) // 2, out), wrap=True)
        for s, ring, d in ((stations[0], rows[0], -F), (stations[-1], rows[-1], F)):
            c = sum(ring, Vector()) / m
            pm.fan(c, bend(c), ring, [bend(p) for p in ring], mat, d)

    st = [L * j / 19 for j in range(20)]
    loft(st, width, lambda s: o["shell_bottom"], top, 3.0, 16, SHELL)

    def shell_top(s, lat):
        """Quota del guscio sopra un punto (s, lat): serve per lacci e occhielli."""
        w, zb, zt = width(s), o["shell_bottom"], top(s)
        u = min(0.999, abs(lat) / (w / 2))
        return (zb + zt) / 2 + (zt - zb) / 2 * (1 - u ** 3) ** (1 / 3)

    # --- soul plate: più larga e squadrata, sale sul tallone
    sb, heel_up = o["soul"]
    st_soul = [-0.006 + (L + 0.012) * j / 19 for j in range(20)]
    loft(st_soul, lambda s: width(s, 0.012), lambda s: sb,
         lambda s: -0.004 + heel_up * smoothstep(0.15, 0.03, s), 6.0, 12, SOUL)

    # --- telaio: profilo laterale estruso, con l'H-block in mezzo e le estremità arrotondate
    fr = o["frame"]
    c0 = L * fr["centre"]
    hl, hw = fr["half_length"], fr["half_width"]
    prof = [(-hl, fr["top"]), (hl, fr["top"])]
    for k in range(5):  # punta arrotondata
        a = math.pi / 2 * k / 4
        prof.append((hl - 0.016 * (1 - math.cos(a)), fr["top"] - (fr["top"] - fr["bottom"]) * math.sin(a)))
    prof += [(0.014, fr["bottom"]), (0.009, fr["bottom"] + 0.008), (-0.009, fr["bottom"] + 0.008), (-0.014, fr["bottom"])]  # H-block
    for k in range(4, -1, -1):
        a = math.pi / 2 * k / 4
        prof.append((-hl + 0.016 * (1 - math.cos(a)), fr["top"] - (fr["top"] - fr["bottom"]) * math.sin(a)))
    clean = []
    for p in prof:
        if not clean or (Vector(p) - Vector(clean[-1])).length > 1e-4:
            clean.append(p)
    if (Vector(clean[0]) - Vector(clean[-1])).length < 1e-4:
        clean.pop()
    prof = clean  # contorno chiuso: dorso, punta, fondo con l'H-block, tallone
    sides = [[P(c0 + s, lat, z) for s, z in prof] for lat in (hw, -hw)]
    pm.grid(sides, [[foot] * len(prof)] * 2, FRAME, (0, U), wrap=True)
    for lat, ring in ((hw, sides[0]), (-hw, sides[1])):
        pm.fan(sum(ring, Vector()) / len(ring), foot, ring, [foot] * len(ring), FRAME, out * lat)

    # --- ruote: profilo arrotondato al tornio, mozzo scuro, viti dell'asse ai lati
    wh = o["wheel"]
    zc = fr["bottom"] - wh["below"] + wh["radius"]
    segs = 12
    tire = [(0.013, -1.0), (0.021, -1.0), (0.026, -0.75), (0.028, 0.0), (0.026, 0.75), (0.021, 1.0), (0.013, 1.0)]
    for ax in wh["axles"]:
        c = P(c0 + ax, 0.0, zc)

        def rim(r, lat):
            return [c + out * lat + (F * math.cos(2 * math.pi * k / segs) + U * math.sin(2 * math.pi * k / segs)) * r for k in range(segs)]
        rows = [rim(r * wh["radius"] / 0.028, l * wh["half_width"]) for r, l in tire]
        pm.grid(rows, [[foot] * segs] * len(rows), WHEEL, (3, F), wrap=True)
        for l, d in ((1, out), (-1, -out)):
            ring = rim(0.013 * wh["radius"] / 0.028, l * wh["half_width"])
            pm.fan(c + out * l * wh["half_width"] * 0.7, foot, ring, [foot] * segs, HUB, d)
        for l, d in ((1, out), (-1, -out)):  # vite dell'asse sul fianco del telaio
            bolt = [c + out * l * (hw + 0.0015) + (F * math.cos(2 * math.pi * k / 8) + U * math.sin(2 * math.pi * k / 8)) * 0.0065 for k in range(8)]
            pm.fan(c + out * l * (hw + 0.003), foot, bolt, [foot] * 8, HUB, d)

    # --- lacci: occhielli a coppie sul collo del piede e lacci incrociati
    eyelets = [0.125 + 0.024 * i for i in range(5)]
    for i in range(len(eyelets) - 1):
        for a_lat, b_lat in ((0.021, -0.021), (-0.021, 0.021)):
            s0, s1 = eyelets[i], eyelets[i + 1]
            pts = []
            for k in range(4):
                f = k / 3
                s, lat = s0 + (s1 - s0) * f, a_lat + (b_lat - a_lat) * f
                pts.append(P(s, lat, shell_top(s, lat) + 0.004 + 0.002 * math.sin(math.pi * f)))
            side_v = (pts[-1] - pts[0]).cross(U).normalized() * 0.0045
            pm.grid([[p - side_v for p in pts], [p + side_v for p in pts]], [[foot] * 4] * 2, LACE, (0, U))
    # fiocco: due anse e due capi
    knot = P(eyelets[0] - 0.008, 0.0, shell_top(eyelets[0] - 0.008, 0.0) + 0.004)
    for lat, ds, dz in ((0.03, -0.01, -0.02), (-0.035, 0.03, -0.035), (0.04, 0.035, -0.03)):
        end = knot + out * lat + F * ds + U * dz
        pts = [knot.lerp(end, f) + U * 0.006 * math.sin(math.pi * f) for f in (0, 0.33, 0.66, 1)]
        side_v = (pts[-1] - pts[0]).cross(U).normalized() * 0.004
        pm.grid([[p - side_v for p in pts], [p + side_v for p in pts]], [[foot] * 4] * 2, LACE, (0, U))

    # --- perno della cuffia: cupola lucida sui due lati della caviglia
    for l in (1, -1):
        s = 0.075
        lat = l * (width(s) / 2 + 0.001)
        c = P(s, lat, 0.082)
        n = out * l
        rings = [[c + n * h + (F * math.cos(2 * math.pi * k / 10) + U * math.sin(2 * math.pi * k / 10)) * r for k in range(10)]
                 for r, h in ((0.016, -0.002), (0.016, 0.002), (0.011, 0.003), (0.0115, 0.005), (0.007, 0.008))]
        pm.grid(rings, [[foot] * 10] * len(rings), SHELL, (1, n), wrap=True)
        pm.fan(c + n * 0.0095, foot, rings[-1], [foot] * 10, SHELL, n)

    # --- collo imbottito che esce dal guscio attorno alla gamba, con la linguetta dietro
    n_th = 20
    ths = [2 * math.pi * i / n_th - math.pi for i in range(n_th)]
    z_top = o["shell_top"]
    t_top = -(z_top - limb.point(0.0).z)  # lungo lo stinco, dalla caviglia
    Rl = [max(limb.skin(th, t) or 0.045 for t in (t_top, t_top - 0.02)) for th in ths]
    Rl = [max(r, 0.8 * max(Rl)) for r in Rl]

    def ring_at(t, extra):
        return [limb.point(t) + limb.direction(th, t) * (Rl[i] + extra) for i, th in enumerate(ths)]
    lt = [t_top + 0.02, t_top - o["liner"] * 0.5, t_top - o["liner"]]
    rows = [ring_at(lt[0], 0.016), ring_at(lt[1], 0.015), ring_at(lt[2], 0.012), ring_at(lt[2], 0.003)]
    pm.grid(rows, [[calf] * n_th] * len(rows), LINER, (1, limb.direction(0.0, lt[1])), wrap=True)
    d = limb.direction(math.pi, lt[2])
    side_v = limb.direction(math.pi / 2, lt[2]) * 0.009
    up = (limb.point(lt[2]) - limb.point(lt[0])).normalized()
    base = limb.point(lt[2]) + d * (Rl[0] + 0.012)
    tab = [base - up * 0.01, base + up * 0.012, base + up * 0.028 + d * 0.004]
    pm.grid([[p - side_v for p in tab], [p + side_v for p in tab]], [[calf] * 3] * 2, STRAP, (0, d))

    # --- strap dentellato attorno al guscio, alla caviglia, con la fibbia a cricchetto fuori
    sz0, sz1 = o["strap"]
    m = 40
    s_mid = 0.075

    def shell_ring(z, extra, ribs=False):
        """Anello orizzontale appena fuori dal guscio alla quota z: dietro il tallone, davanti dove
        il guscio scende sotto z."""
        s_front = next(s for s in [0.08 + 0.002 * k for k in range(80)] if top(s) < z + 0.004)
        c_s, half_s = s_front / 2, s_front / 2
        res = []
        for k in range(m):
            a = 2 * math.pi * k / m
            ca, sa = math.cos(a), math.sin(a)
            s = c_s + half_s * math.copysign(abs(ca) ** 0.6, ca)
            lat = (width(s_mid) / 2) * math.copysign(abs(sa) ** 0.6, sa)
            rib = 0.0012 * (k % 2) if ribs else 0.0
            radial = (out * lat + F * (s - c_s)).normalized()
            res.append(P(s, lat, z) + radial * (extra + rib))
        return res
    rows = [shell_ring(sz0, 0.0), shell_ring(sz0, 0.004, True), shell_ring(sz1, 0.004, True), shell_ring(sz1, 0.0)]
    pm.grid(rows, [[bend(p) for p in r] for r in rows], STRAP, (1, F), wrap=True)
    zc = (sz0 + sz1) / 2
    c_b = P(s_mid, width(s_mid) / 2 + 0.006, zc)
    wb = bend(c_b)
    along = F

    def box(c, size, mat):
        hx, hy, hz = size
        corners = [c + along * x * hx + U * y * hy + out * z * hz for z in (0, 1) for y in (-1, 1) for x in (-1, 1)]
        idx = lambda x, y, z: corners[z * 4 + y * 2 + x]
        pm.grid([[idx(0, 0, 1), idx(1, 0, 1)], [idx(0, 1, 1), idx(1, 1, 1)]], [[wb] * 2] * 2, mat, (0, out))
        for a_, b_, d_ in (((0, 0), (1, 0), -U), ((0, 1), (1, 1), U)):
            pm.grid([[idx(a_[0], a_[1], 0), idx(b_[0], b_[1], 0)], [idx(a_[0], a_[1], 1), idx(b_[0], b_[1], 1)]], [[wb] * 2] * 2, mat, (0, d_))
        for x, d_ in ((0, -along), (1, along)):
            pm.grid([[idx(x, 0, 0), idx(x, 1, 0)], [idx(x, 0, 1), idx(x, 1, 1)]], [[wb] * 2] * 2, mat, (0, d_))
    box(c_b, (0.03, 0.017, 0.012), STRAP)
    box(c_b + out * 0.012 - F * 0.006, (0.018, 0.011, 0.004), SHELL)

    return pm.build(f"skate_{side}", arm, mats)


def skates(arm, bvhs):
    """Pattini al posto delle scarpe di MakeHuman (che servivano a misurare il piede)."""
    shell = simple_material("skate_shell", color=COLORS["skate_shell"], roughness=0.5)
    soul = simple_material("skate_soul", color=COLORS["skate_soul"], roughness=0.6)
    frame = simple_material("skate_frame", color=COLORS["skate_frame"], roughness=0.45)
    wheel = simple_material("skate_wheel", color=COLORS["skate_wheel"], roughness=0.4)
    hub = simple_material("skate_hub", color=COLORS["skate_hub"], roughness=0.5)
    strap = simple_material("skate_strap", color=COLORS["skate_strap"], roughness=0.6)
    liner = bpy.data.materials["pad_fabric"]
    lace = simple_material("skate_lace", color=COLORS["skate_lace"], roughness=0.9)
    mats = [shell, soul, frame, wheel, hub, strap, liner, lace]
    parts = []
    for side in "lr":
        ankle = bone_world(arm, f"calf_{side}", tail=True)
        d = (bone_world(arm, f"calf_{side}", tail=True) - bone_world(arm, f"calf_{side}")).normalized()
        limb = Limb(bvhs, ankle, d, d, Vector((0, -1, 0)))
        parts.append(build_skate(side, arm, limb, mats))
    bpy.data.objects.remove(obj("shoes03"), do_unlink=True)
    return parts


# --- animazioni (ADR 0011) ----------------------------------------------------------------------
#
# Ogni posa è scritta con pochi numeri, nel riferimento del corpo: x verso sinistra, y in avanti,
# z in su (metri e gradi). Per i due lati (piedi, ginocchia, braccia) i numeri sono "verso
# fuori": x = distanza dal centro, yaw = punta in fuori, roll = sullo spigolo interno.
# Le ruote toccano terra a z = 0 (lift le alza). Il piede sinistro è quello avanti.
#
#   drop     quanto il bacino scende rispetto alle gambe dritte sui pattini
#   hips     (x, y) spostamento del bacino; hips_rot (pitch avanti, yaw a sinistra, roll a destra)
#   spine    (pitch avanti, yaw a sinistra, roll) distribuiti sulle tre vertebre; head come spine
#   feet     lato: (x fuori, y avanti, yaw fuori, roll interno, lift)
#   knees    lato: rotazione del ginocchio verso fuori (gradi)
#   arms     lato: (direzione del braccio, direzione dell'avambraccio), come (fuori, avanti, su)
#   fists    lato: quanto la mano è chiusa a pugno (0 aperta, 1 pugno)

FPS = 30

STANCE = dict(
    drop=0.09, hips=(0.0, -0.03), hips_rot=(0, 0, 0), spine=(8, 0, 0), head=(-5, 0, 0),
    feet={"l": (0.15, 0.04, 4, 0, 0), "r": (0.15, -0.04, 4, 0, 0)},
    knees={"l": 4, "r": 4},
    arms={"l": ((0.3, -0.03, -1), (0.27, 0.06, -1)), "r": ((0.3, -0.03, -1), (0.27, 0.06, -1))},
    fists={"l": 0, "r": 0},
)


def pose(base=STANCE, **changes):
    """Una posa: quella di base con alcune voci cambiate (per i lati si cambia il lato intero)."""
    p = {k: (dict(v) if isinstance(v, dict) else v) for k, v in base.items()}
    for k, v in changes.items():
        if isinstance(v, dict):
            p[k].update(v)
        else:
            p[k] = v
    return p


def mirror(p, keep=()):
    """La stessa posa sull'altro lato (scambia sinistra e destra); keep: voci da non specchiare."""
    q = pose(p)
    for k in ("feet", "knees", "arms", "fists"):
        q[k] = {"l": p[k]["r"], "r": p[k]["l"]}
    q["hips"] = (-p["hips"][0], p["hips"][1])
    q["hips_rot"] = (p["hips_rot"][0], -p["hips_rot"][1], -p["hips_rot"][2])
    for k in ("spine", "head"):
        if k not in keep:
            q[k] = (p[k][0], -p[k][1], -p[k][2])
    return q


def swing(angle):
    """Braccio piegato a 90 gradi che oscilla: angle è quanto il braccio va avanti (gradi,
    negativo indietro); l'avambraccio resta ad angolo retto, rivolto in avanti."""
    a = math.radians(angle)
    return ((0.15, math.sin(a), -math.cos(a)), (0.08, math.cos(a), math.sin(a)))


def push_poses():
    """Spinta in avanti: il peso su un pattino che scorre dritto, l'altro spinge in fuori e
    indietro sullo spigolo interno, si alza e torna sotto il corpo. Metà ciclo con il sinistro.
    Busto sempre un po' in avanti, pugni chiusi, braccia piegate a 90 gradi che oscillano al
    contrario delle gambe: quando il sinistro spinge indietro il braccio destro va avanti."""
    lean = dict(spine=(15, 0, 0), head=(-10, 0, 0), fists={"l": 1, "r": 1})
    glide_r = pose(drop=0.12, hips=(-0.06, 0.0), hips_rot=(0, -4, 0), **lean,
                   feet={"l": (0.15, 0.02, 6, 0, 0), "r": (0.12, 0.0, 4, 0, 0)},
                   arms={"l": swing(0), "r": swing(0)})
    out_l = pose(glide_r, drop=0.17, hips=(-0.1, 0.02), hips_rot=(0, -8, 0),
                 feet={"l": (0.42, -0.24, 40, 18, 0), "r": (0.09, 0.02, 3, 0, 0)},
                 knees={"l": 10, "r": 2},
                 arms={"l": swing(-40), "r": swing(40)})
    back_l = pose(glide_r, drop=0.13, hips=(-0.04, 0.0),
                  feet={"l": (0.22, -0.06, 14, 0, 0.06), "r": (0.11, 0.01, 3, 0, 0)},
                  arms={"l": swing(-18), "r": swing(18)})
    half = [(0.0, glide_r), (0.3, out_l), (0.5, back_l)]
    cycle = 1.4
    keys = half + [(t + cycle / 2, mirror(p)) for t, p in half] + [(cycle, glide_r)]
    return keys


def push_fakie_poses():
    """Spinta all'indietro a "C": i piedi restano a terra; a turno un tallone spinge in fuori
    con la punta in dentro, poi torna. Il busto e la testa guardano dietro, oltre la spalla
    sinistra."""
    look = dict(spine=(10, 20, 0), head=(-5, 45, 0))
    mid = pose(drop=0.12, hips=(0.0, 0.02), **look,
               feet={"l": (0.15, 0.02, 2, 0, 0), "r": (0.15, -0.02, 2, 0, 0)},
               arms={"l": ((0.4, 0.05, -1), (0.35, 0.4, -1)), "r": ((0.4, 0.15, -1), (0.3, 0.5, -1))})
    cut_l = pose(mid, drop=0.14, hips=(-0.05, 0.02),
                 feet={"l": (0.30, 0.14, -22, 12, 0), "r": (0.13, -0.01, 2, 0, 0)},
                 knees={"l": -6, "r": 4})
    half = [(0.0, mid), (0.35, cut_l)]
    cycle = 1.4
    keys = half + [(t + cycle / 2, mirror(p, keep=("spine", "head"))) for t, p in half] + [(cycle, mid)]
    return keys


def brake_pose():
    """Frenata a T in avanti: il sinistro davanti porta il peso, il destro è trascinato dietro
    di traverso, a T contro il tallone del sinistro."""
    return pose(drop=0.15, hips=(0.0, -0.02), hips_rot=(0, -40, 0), spine=(15, 28, 0), head=(-8, 10, 0),
                feet={"l": (0.02, 0.14, 2, 0, 0), "r": (0.07, -0.07, 90, 4, 0)},
                knees={"l": 6, "r": 0},
                arms={"l": ((0.45, 0.25, -1), (0.3, 0.7, -0.5)), "r": ((0.5, -0.15, -1), (0.35, 0.2, -1))})


def brake_fakie_pose():
    """Frenata a T all'indietro: il peso sul destro, che va avanti nella marcia (dietro al
    corpo); il sinistro è trascinato di traverso davanti al corpo, a T contro la punta del
    destro. Si guarda dietro, oltre la spalla sinistra."""
    return pose(drop=0.15, hips=(0.0, 0.02), hips_rot=(0, 40, 0), spine=(12, 10, 0), head=(-5, 50, 0),
                feet={"l": (0.07, 0.07, 90, 4, 0), "r": (0.02, -0.14, 2, 0, 0)},
                knees={"l": 0, "r": 6},
                arms={"l": ((0.5, 0.2, -1), (0.35, 0.5, -1)), "r": ((0.45, -0.1, -1), (0.3, 0.3, -1))})


ACTIONS = {
    # nome: (pose con il tempo in secondi, ciclo)
    "stance": ([(0.0, STANCE), (1.5, pose(drop=0.1, spine=(9.5, 0, 0), head=(-6, 0, 0))), (3.0, STANCE)], True),
    "push": (push_poses(), True),
    "push_fakie": (push_fakie_poses(), True),
    "brake": ([(0.0, brake_pose()), (1.0, brake_pose())], True),
    "brake_fakie": ([(0.0, brake_fakie_pose()), (1.0, brake_fakie_pose())], True),
}


# Le ossa che le pose muovono: solo queste finiscono nelle azioni, così il file resta leggero
# (mani e clavicole restano ferme). Le dita sono in tutte le azioni, anche dove la mano è aperta:
# nel gioco un'azione con peso zero non tocca le ossa, e il pugno resterebbe chiuso.
FINGERS = ("index", "middle", "ring", "pinky", "thumb")
ANIMATED = ["pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head"] + [
    f"{b}_{s}" for s in "lr" for b in ("upperarm", "lowerarm", "thigh", "calf", "foot")] + [
    f"{f}_0{k}_{s}" for s in "lr" for f in FINGERS for k in (1, 2, 3)]


class Poser:
    """Mette lo scheletro in una posa: bacino e busto ruotati, gambe con un IK a due ossa che
    porta i pattini nel punto voluto, braccia puntate."""

    def __init__(self, arm):
        self.arm = arm
        self.pb = arm.pose.bones
        for b in self.pb:
            b.rotation_mode = "QUATERNION"
        self.clear()
        self.rest = {b.name: b.matrix.copy() for b in self.pb}
        self.contact = {}
        for s in "lr":
            sk = obj(f"skate_{s}")
            pts = [sk.matrix_world @ v.co for v in sk.data.vertices]
            zmin = min(p.z for p in pts)
            low = [p for p in pts if p.z < zmin + 0.003]
            c = sum(low, Vector()) / len(low)
            self.contact[s] = Vector((c.x, c.y, zmin))
        self.ground = -self.contact["l"].z  # di quanto sale tutto perché le ruote stiano a z = 0
        head = lambda n: self.rest[n].translation
        # il palmo a riposo guarda verso la coscia; si salva l'asse del pugno nel riferimento della mano
        self.palm = {}
        for s in "lr":
            knuckles = head(f"pinky_01_{s}") - head(f"index_01_{s}")
            d = self.rest[f"middle_01_{s}"].to_3x3() @ Vector((0, 1, 0))
            palm = knuckles.cross(d).normalized()
            if palm.x * (1 if s == "l" else -1) > 0:
                palm = -palm
            # asse di piegatura delle dita: la linea delle nocche, girata in modo che le dita
            # vadano verso il palmo; uno solo per tutte le dita, così si chiudono insieme
            axis = palm.cross(d.normalized()).normalized()
            to_hand = self.rest[f"hand_{s}"].to_3x3().inverted()
            self.palm[s] = (to_hand @ axis, to_hand @ palm)
        self.thigh = (head("calf_l") - head("thigh_l")).length
        self.calf = (head("foot_l") - head("calf_l")).length
        self.straight = head("thigh_l").z - head("foot_l").z

    def clear(self):
        for b in self.pb:
            b.location = (0, 0, 0)
            b.rotation_quaternion = (1, 0, 0, 0)
            b.scale = (1, 1, 1)
        bpy.context.view_layer.update()

    def turn(self, name, rot, pivot=None):
        """Ruota un osso (e i suoi figli) nel mondo attorno alla sua testa."""
        b = self.pb[name]
        m = b.matrix.copy()
        c = m.translation if pivot is None else pivot
        b.matrix = Matrix.Translation(c) @ rot.to_4x4() @ Matrix.Translation(-c) @ m
        bpy.context.view_layer.update()

    def aim(self, name, direction):
        b = self.pb[name]
        m = b.matrix.copy()
        cur = (m.to_3x3() @ Vector((0, 1, 0))).normalized()
        q = cur.rotation_difference(Vector(direction).normalized())
        b.matrix = Matrix.Translation(m.translation) @ q.to_matrix().to_4x4() @ m.to_3x3().to_4x4()
        bpy.context.view_layer.update()

    @staticmethod
    def euler(pitch, yaw, roll):
        r = math.radians
        # avanti è -Y: pitch avanti = rotazione attorno a +X; yaw a sinistra = attorno a +Z
        return (Matrix.Rotation(r(yaw), 3, "Z") @ Matrix.Rotation(r(pitch), 3, "X") @ Matrix.Rotation(r(roll), 3, "Y"))

    def foot_matrix(self, s, spec):
        x, y, yaw, roll, lift = spec
        side = 1 if s == "l" else -1
        r = math.radians
        rot = (Matrix.Rotation(r(side * yaw), 3, "Z") @ Matrix.Rotation(r(-side * roll), 3, "Y")).to_4x4()
        target = Vector((side * x, -y, lift))
        c0 = self.contact[s]
        return Matrix.Translation(target) @ rot @ Matrix.Translation(-c0) @ self.rest[f"foot_{s}"]

    def apply(self, p):
        self.clear()
        hx, hy = p["hips"]
        pel = self.pb["pelvis"]
        m = pel.matrix.copy()
        m.translation += Vector((hx, -hy, self.ground - p["drop"]))
        pel.matrix = m
        bpy.context.view_layer.update()
        self.turn("pelvis", self.euler(*p["hips_rot"]))
        for i, w in enumerate((0.3, 0.35, 0.35)):
            self.turn(f"spine_0{i + 1}", self.euler(*(w * v for v in p["spine"])))
        for n, w in (("neck_01", 0.4), ("head", 0.6)):
            self.turn(n, self.euler(*(w * v for v in p["head"])))
        yaw = math.radians(p["hips_rot"][1] + p["spine"][1])
        body = Matrix.Rotation(yaw, 3, "Z")
        for s in "lr":
            side = 1 if s == "l" else -1
            for bone, d in zip(("upperarm", "lowerarm"), p["arms"][s]):
                self.aim(f"{bone}_{s}", body @ Vector((side * d[0], -d[1], d[2])))
        for s in "lr":
            self.fist(s, p["fists"][s])
        for s in "lr":
            self.leg(s, p["feet"][s], p["knees"][s])

    # piegatura delle falangi nel pugno (gradi): nocca, falange media, punta
    CURL = {"index": (88, 105, 70), "middle": (92, 105, 70), "ring": (95, 105, 70), "pinky": (98, 105, 70),
            "thumb": (35, 30, 35)}

    def fist(self, s, amount):
        """Chiude la mano: ogni dito si piega verso il palmo attorno alla linea delle nocche."""
        if amount <= 0:
            return
        m = lambda n: self.pb[n].matrix
        hand = m(f"hand_{s}").to_3x3()
        axis = (hand @ self.palm[s][0]).normalized()
        for finger, angles in self.CURL.items():
            for k, ang in enumerate(angles, start=1):
                name = f"{finger}_0{k}_{s}"
                if finger == "thumb":
                    # il pollice si chiude sopra le dita, verso il palmo
                    td = (m(name).to_3x3() @ Vector((0, 1, 0))).normalized()
                    axis = (-td.cross(hand @ self.palm[s][1])).normalized()
                self.turn(name, Matrix.Rotation(math.radians(ang * amount), 3, axis))

    def leg(self, s, spec, knee_out):
        side = 1 if s == "l" else -1
        fm = self.foot_matrix(s, spec)
        hip = self.pb[f"thigh_{s}"].matrix.translation.copy()
        ankle = fm.translation.copy()
        a, b = self.thigh, self.calf
        d_vec = ankle - hip
        d = d_vec.length
        if d > a + b - 1e-4:
            print(f"[anim] gamba {s} troppo corta di {(d - a - b) * 100:.1f} cm")
            d = a + b - 1e-4
        u = d_vec.normalized()
        toe = (fm.to_3x3() @ Vector((0, 1, 0)))  # l'asse del piede va verso la punta
        toe.z = 0
        pole = Matrix.Rotation(math.radians(side * knee_out), 3, u) @ toe.normalized()
        pole = (pole - u * pole.dot(u)).normalized()
        along = (a * a - b * b + d * d) / (2 * d)
        h = math.sqrt(max(a * a - along * along, 0.0))
        knee = hip + u * along + pole * h
        self.aim(f"thigh_{s}", knee - hip)
        self.aim(f"calf_{s}", ankle - self.pb[f"calf_{s}"].matrix.translation)
        self.pb[f"foot_{s}"].matrix = fm
        bpy.context.view_layer.update()


def make_actions(arm):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    poser = Poser(arm)
    arm.animation_data_create()
    for name, (keys, cyclic) in ACTIONS.items():
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
        arm.animation_data.action = action
        last = {}
        for t, p in keys:
            poser.apply(p)
            frame = 1 + round(t * FPS)
            for b in (poser.pb[n] for n in ANIMATED):
                q = b.rotation_quaternion.copy()
                if b.name in last and last[b.name].dot(q) < 0:
                    b.rotation_quaternion = -q
                last[b.name] = b.rotation_quaternion.copy()
                b.keyframe_insert("location", frame=frame)
                b.keyframe_insert("rotation_quaternion", frame=frame)
        print(f"[anim] {name}: {len(keys)} pose, {keys[-1][0]:.2f} s")
    arm.animation_data.action = bpy.data.actions["stance"]
    poser.clear()
    bpy.ops.object.mode_set(mode="OBJECT")


# --- esportazione -------------------------------------------------------------------------------

def report(label):
    dg = bpy.context.evaluated_depsgraph_get()
    total = 0
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        e = o.evaluated_get(dg)
        m = e.to_mesh()
        m.calc_loop_triangles()
        total += len(m.loop_triangles)
        print(f"[{label}] {o.name}: {len(m.loop_triangles)} triangoli")
        e.to_mesh_clear()
    print(f"[{label}] totale {total} triangoli")


def main():
    arm = build_human()
    body = obj("male1591")
    lm = head_landmarks(body)
    skin_with_beard(body)
    clothes(arm, body)
    face_parts()
    helmet(arm, body, lm)
    pads(arm, body)
    skates(arm, body_bvhs(body))

    # La mesh di base di MPFB è tutta nascosta dietro il proxy: non serve nel gioco
    bpy.data.objects.remove(obj("angelo.body"), do_unlink=True)
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.name = o.name.replace("angelo.angelo.", "").replace("angelo.", "").replace("male1591", "body")
    arm.name = "angelo"

    make_actions(arm)
    export(arm)


def export(arm):
    report("avatar")

    folder = out_dir()
    os.makedirs(os.path.join(folder, "export"), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, "angelo.blend"))
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(folder, "export", "angelo.glb"),
        export_format="GLB",
        export_apply=True,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_optimize_animation_size=True,
        export_optimize_animation_keep_anim_armature=False,  # niente canali fermi (dita, mani)
        export_yup=True,
    )
    print("[export] scritto", os.path.join(folder, "export", "angelo.glb"))


if "--animazioni" in sys.argv:
    # Solo le animazioni, sul file .blend già generato: molto più veloce del personaggio intero
    arm = bpy.data.objects["angelo"]
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)
    make_actions(arm)
    export(arm)
else:
    main()
