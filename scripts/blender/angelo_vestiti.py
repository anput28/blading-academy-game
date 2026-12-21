"""Vestiti di Angelo: felpa e jeans (ADR 0013, tappa 2).

Ogni capo nasce dalla superficie del corpo e viene gonfiato fino al volume della persona vestita
ricostruito dalle 8 foto (scafo_visivo.py). Il calcolo avviene nella posa delle foto (braccia lungo
i fianchi, corpo alzato dei pattini); lo scostamento trovato per ogni punto si applica poi lungo
la normale nella posa di riposo, così il capo segue lo scheletro comune come il corpo.

Per ogni punto del capo si cammina lungo la normale finché si esce dal volume delle foto. Ci si
ferma prima se si entra nella zona di un'altra parte del corpo che sta di fronte (il braccio per
il fianco della felpa, l'altra gamba per l'interno coscia dei jeans): lì il tessuto fa da ponte.
Gli scostamenti si lisciano sulla superficie e hanno uno spessore minimo.

    blender -b assets-src/characters/angelo/angelo.blend --python scripts/blender/angelo_vestiti.py -- \\
        <cartella lavoro> [<file .blend in uscita>]

La cartella lavoro contiene scafo.npz (scafo_visivo.py). Senza file in uscita si sovrascrive il .blend.
"""

import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, kdtree
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vestiti_misure as vm  # noqa: E402
import viste_riferimento as vr  # noqa: E402

# Quote nella posa delle foto (metri dal suolo, con i pattini), lette sulle foto con camere_foto.py
FELPA_ORLO = 0.995  # fondo del bordo a costine
FELPA_COLLO = ((-0.09, 1.525), (0.07, 1.565))  # (y, z): scollo davanti più basso che dietro
FELPA_POLSO = 0.0  # la manica finisce al polso (sotto il polsiere)
JEANS_VITA = 1.03  # nascosta sotto la felpa
JEANS_ORLO = 0.17
JEANS_CAVALLO = 0.86  # altezza del cavallo del corpo
JEANS_RAGGIO = 0.08  # mezza larghezza
JEANS_PROFONDITA = 0.09  # mezza larghezza minima della gamba (foto: 15-16 cm di larghezza, 17-18 di profondità)

MARGINE = 0.006  # di quanto lo scafo è più largo della persona (sagome allargate di 6 pixel)
PASSO = 0.002
MASSIMO = 0.16
LISCIATURA = 60
DRAPPEGGIO = 400  # passate di lisciatura della forma (Taubin: liscia senza restringere)
PRESSIONE = 0.0004  # metri per passata: quanto la membrana si gonfia verso il volume delle foto
SUDDIVISIONI = 2  # tagli per lato prima di modellare: lati di circa 7 mm, abbastanza per cuciture e pieghe
SPESSORE_MINIMO = {"felpa": 0.008, "jeans": 0.006}
SPESSORE_TESSUTO = {"felpa": 0.003, "jeans": 0.0018}


# ---------------------------------------------------------------- volume delle foto

class Hull:
    def __init__(self, path):
        data = np.load(path)
        self.d = data["distanza"]
        self.o = np.array(data["origine"])
        self.p = float(data["passo"])

    def distance(self, pts):
        """Distanza con segno dalla superficie del volume (positiva fuori), interpolata."""
        g = (pts - self.o) / self.p
        i = np.clip(np.floor(g).astype(int), 0, np.array(self.d.shape) - 2)
        f = np.clip(g - i, 0, 1)
        out = np.zeros(len(pts))
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = ((f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1])
                         * (f[:, 2] if dz else 1 - f[:, 2]))
                    out += w * self.d[i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz]
        return out


# ---------------------------------------------------------------- corpo nella posa delle foto

def posed_body(body):
    """Coordinate e normali del corpo nella posa delle foto, con tutti i vertici (anche quelli di aiuto)."""
    masks = [m for m in body.modifiers if m.type == "MASK"]
    for m in masks:
        m.show_viewport = False
    bpy.context.view_layer.update()
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = ev.to_mesh()
    mw = body.matrix_world
    co = np.array([(mw @ v.co)[:] for v in mesh.vertices])
    rot = mw.to_3x3()
    no = np.array([(rot @ v.normal).normalized()[:] for v in mesh.vertices])
    ev.to_mesh_clear()
    for m in masks:
        m.show_viewport = True
    return co, no


def reset_pose(rig):
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    rig.location.z -= vr.PATTINI
    bpy.context.view_layer.update()


# ---------------------------------------------------------------- regione del capo

def garment_bmesh(body, keep, posed_co, posed_no, fields):
    """Bmesh del corpo (posa di riposo) con i soli vertici keep; ogni vertice porta con sé la posizione e
    la normale nella posa delle foto. Poi si taglia lungo le curve di livello zero dei campi
    (funzioni delle coordinate nella posa delle foto): bordi netti che non seguono i lati delle facce."""
    bm = bmesh.new()
    bm.from_mesh(body.data)
    # le forme del corpo (shape key di MPFB) non devono passare al capo: sovrascriverebbero le coordinate
    for key in list(bm.verts.layers.shape):
        bm.verts.layers.shape.remove(key)
    bm.verts.ensure_lookup_table()
    layers = [bm.verts.layers.float.new(n) for n in ("px", "py", "pz", "nx", "ny", "nz")]
    for v in bm.verts:
        for k, lay in enumerate(layers):
            v[lay] = float(posed_co[v.index, k]) if k < 3 else float(posed_no[v.index, k - 3])
    faces = [f for f in bm.faces if all(keep[v.index] for v in f.verts)]
    keep_set = set(faces)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in keep_set], context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=SUDDIVISIONI, use_grid_fill=True)
    for k, field in enumerate(fields):
        lay = bm.verts.layers.float.new(f"taglio{k}")
        for v in bm.verts:
            v[lay] = float(field(np.array([v[layers[0]], v[layers[1]], v[layers[2]]])))
        cut(bm, lay)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    bm.normal_update()
    return bm, layers


def cut(bm, layer):
    """Tiene la parte con campo positivo; i nuovi vertici sul bordo ereditano pesi e strati interpolati."""
    for e in list(bm.edges):
        a, b = e.verts
        wa, wb = a[layer], b[layer]
        if wa * wb < 0:
            _, nv = bmesh.utils.edge_split(e, a, wa / (wa - wb))
            nv[layer] = 0.0
    for f in list(bm.faces):
        on = [v for v in f.verts if abs(v[layer]) < 1e-9]
        if len(on) == 2 and not any(e.other_vert(on[0]) is on[1] for e in on[0].link_edges):
            bmesh.ops.connect_verts(bm, verts=on)
    drop = [f for f in bm.faces if all(v[layer] <= 1e-9 for v in f.verts)]
    bmesh.ops.delete(bm, geom=drop, context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")


# ---------------------------------------------------------------- scostamento dal corpo

def offsets(bm, layers, hull, body_co, body_no, body_group, groups):
    """Distanza dal corpo alla superficie del volume delle foto, lungo la normale, per ogni vertice del capo.
    body_group: gruppo (parte del corpo) di ogni vertice del corpo; groups: gruppo di ogni vertice del capo."""
    tree = kdtree.KDTree(len(body_co))
    for i, p in enumerate(body_co):
        tree.insert(p, i)
    tree.balance()
    pts = np.array([[v[lay] for lay in layers[:3]] for v in bm.verts])
    nor = np.array([[v[lay] for lay in layers[3:]] for v in bm.verts])
    nor /= np.linalg.norm(nor, axis=1, keepdims=True)
    off = np.full(len(pts), MASSIMO)
    active = np.ones(len(pts), bool)
    for t in np.arange(0.0, MASSIMO, PASSO):
        idx = np.where(active)[0]
        if not len(idx):
            break
        q = pts[idx] + nor[idx] * t
        outside = hull.distance(q) > 0
        for k, i in enumerate(idx):
            if outside[k]:
                off[i], active[i] = t, False
            elif t > 0.008:
                _, j, _ = tree.find(q[k])
                if body_group[j] != groups[i] and float(body_no[j] @ nor[i]) < -0.3:
                    off[i], active[i] = t, False
    return np.maximum(off - MARGINE, 0.0)


def smooth(bm, values, iterations):
    edges = np.array([[e.verts[0].index, e.verts[1].index] for e in bm.edges])
    deg = np.zeros(len(values))
    np.add.at(deg, edges[:, 0], 1)
    np.add.at(deg, edges[:, 1], 1)
    for _ in range(iterations):
        acc = np.zeros_like(values)
        np.add.at(acc, edges[:, 0], values[edges[:, 1]])
        np.add.at(acc, edges[:, 1], values[edges[:, 0]])
        values = 0.5 * values + 0.5 * acc / np.maximum(deg, 1)
    return values


def taubin(bm, pos, iterations, lam=0.5, mu=-0.53):
    """Lisciatura che non restringe. I vertici del bordo si lisciano solo lungo il bordo."""
    edges = np.array([[e.verts[0].index, e.verts[1].index] for e in bm.edges])
    on_border = np.array([v.is_boundary for v in bm.verts])
    border_edge = np.array([e.is_boundary for e in bm.edges])
    use = ~on_border[edges[:, 0]] | border_edge
    use_r = ~on_border[edges[:, 1]] | border_edge
    pos = pos.copy()
    for k in range(2 * iterations):
        acc = np.zeros_like(pos)
        deg = np.zeros(len(pos))
        np.add.at(acc, edges[use, 0], pos[edges[use, 1]])
        np.add.at(deg, edges[use, 0], 1)
        np.add.at(acc, edges[use_r, 1], pos[edges[use_r, 0]])
        np.add.at(deg, edges[use_r, 1], 1)
        delta = acc / np.maximum(deg, 1)[:, None] - pos
        pos += (lam if k % 2 == 0 else mu) * delta * (deg > 0)[:, None]
    return pos


def drape(bm, pts, nor, off, gap, legs=None):
    """Il tessuto come una membrana tesa e gonfiata: la tensione (media con i vicini) lo distende sopra le
    sporgenze del corpo e lo fa passare dritto sugli incavi, la pressione lo spinge verso il volume delle foto.
    Ogni punto resta tra il corpo lisciato (più gap) e la superficie del volume delle foto."""
    edges = np.array([[e.verts[0].index, e.verts[1].index] for e in bm.edges])
    deg = np.zeros(len(pts))
    np.add.at(deg, edges[:, 0], 1)
    np.add.at(deg, edges[:, 1], 1)
    # pavimento: il corpo lisciato forte (via le piccole sporgenze, come il cavallo)
    base = pts.copy()
    for _ in range(80):
        acc = np.zeros_like(base)
        np.add.at(acc, edges[:, 0], base[edges[:, 1]])
        np.add.at(acc, edges[:, 1], base[edges[:, 0]])
        base += 0.5 * (acc / np.maximum(deg, 1)[:, None] - base)
    # normali del corpo lisciato: nei solchi (glutei, cavallo) guardano fuori e non di lato
    nor = surface_normals(bm, base)
    floor = np.maximum(np.einsum("ij,ij->i", base - pts, nor), 0) + gap
    ceil = np.maximum(off, floor)
    border = np.array([v.is_boundary for v in bm.verts])
    x = pts + nor * ceil[:, None]
    for _ in range(DRAPPEGGIO):
        acc = np.zeros_like(x)
        np.add.at(acc, edges[:, 0], x[edges[:, 1]])
        np.add.at(acc, edges[:, 1], x[edges[:, 0]])
        step = 0.5 * (acc / np.maximum(deg, 1)[:, None] - x) + PRESSIONE * nor
        # i bordi (orli, vita, collo) si muovono solo lungo la normale: l'orlo resta alla sua altezza
        step[border] = nor[border] * np.einsum("ij,ij->i", step[border], nor[border])[:, None]
        x += step
        h = np.einsum("ij,ij->i", x - pts, nor)
        x += nor * (np.clip(h, floor, ceil) - h)[:, None]
    return x


def straight_legs(bm, x, body_pts, legs):
    """Sotto il cavallo la gamba dei jeans è un tubo dritto a sezione ellittica (larghezza e profondità
    misurate sulle foto), che in basso si allarga dove la stoffa si ammucchia sul pattino. Vicino al cavallo
    si raccorda alla forma della membrana; poi una breve lisciatura toglie i gradini."""
    out = x.copy()
    for sx, axis in legs.items():
        on = (body_pts[:, 0] * sx) > 0
        d = body_pts[on, :2] - axis
        d /= np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None]
        zz = body_pts[on, 2]
        grow = 1 + 0.18 * (1 - smoothstep(JEANS_ORLO + 0.05, JEANS_ORLO + 0.3, zz))
        rx, ry = JEANS_RAGGIO * grow, JEANS_PROFONDITA * grow
        # punto dell'ellisse nella direzione d
        r = 1 / np.sqrt((d[:, 0] / rx) ** 2 + (d[:, 1] / ry) ** 2)
        # raggio finale: il più grande tra quello della membrana e quello del tubo (niente gradini verso
        # l'interno); il tubo conta pieno sotto il cavallo e sfuma fino all'anca
        w = 1 - smoothstep(JEANS_CAVALLO - 0.06, JEANS_CAVALLO + 0.08, zz)
        rel = x[on, :2] - axis
        r_now = np.linalg.norm(rel, axis=1)
        r_new = np.maximum(r_now, r * w)
        out[on, :2] = axis + rel / np.maximum(r_now, 1e-6)[:, None] * r_new[:, None]
    return taubin(bm, out, 8)


def push_out(pos, bvh, gap):
    """Nessun punto del capo più vicino al corpo di gap (né dentro il corpo)."""
    out = pos.copy()
    for i, p in enumerate(pos):
        loc, normal, _, _ = bvh.find_nearest(Vector(p))
        if loc is None:
            continue
        depth = (Vector(p) - loc).dot(normal)
        if depth < gap:
            out[i] = np.array((loc + normal * gap)[:])
    return out


def surface_normals(bm, pos):
    saved = [v.co.copy() for v in bm.verts]
    for v in bm.verts:
        v.co = pos[v.index]
    bm.normal_update()
    nor = np.array([v.normal[:] for v in bm.verts])
    for v, c in zip(bm.verts, saved):
        v.co = c
    bm.normal_update()
    return nor


def inverse_skin(bm, posed, body, rig):
    """Posizione nella posa di riposo che, deformata dallo scheletro con i pesi del vertice, dà posed."""
    dl = bm.verts.layers.deform.verify()
    names = {g.index: g.name for g in body.vertex_groups}
    skin = {pb.name: pb.matrix @ pb.bone.matrix_local.inverted() for pb in rig.pose.bones}
    to_rig = rig.matrix_world.inverted()
    from_rig = body.matrix_world.inverted() @ rig.matrix_world
    out = np.zeros_like(posed)
    for v in bm.verts:
        m = Matrix(((0, 0, 0, 0),) * 4)
        total = 0.0
        for gi, w in v[dl].items():
            name = names.get(gi)
            if name in skin and w > 0:
                m += skin[name] * w
                total += w
        m = m * (1.0 / total) if total > 0 else Matrix.Identity(4)
        out[v.index] = (from_rig @ m.inverted() @ to_rig @ Vector(posed[v.index]))[:]
    return out


# ---------------------------------------------------------------- oggetto

def garment_object(name, bm, body, rig, thickness):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    for g in body.vertex_groups:
        obj.vertex_groups.new(name=g.name)
    obj.parent = rig
    obj.matrix_parent_inverse = body.matrix_parent_inverse.copy()
    sol = obj.modifiers.new("spessore", "SOLIDIFY")
    sol.thickness = thickness
    sol.offset = -1.0  # il tessuto cresce verso l'interno: la superficie esterna resta quella misurata
    sol.use_even_offset = False  # con l'offset uniforme gli angoli stretti fanno punte
    obj.modifiers.new("scheletro", "ARMATURE").object = rig
    sub = obj.modifiers.new("suddivisione", "SUBSURF")
    sub.levels = sub.render_levels = 1
    mat = bpy.data.materials.get("grigio")
    obj.data.materials.append(mat)
    for poly in mesh.polygons:
        poly.use_smooth = True
    return obj


def build(kind, body, rig, hull, posed_co, posed_no, labels, in_body, bones, body_bvh):
    """Felpa o jeans: regione, tagli, scostamenti, oggetto."""
    z = posed_co[:, 2]
    if kind == "felpa":
        keep = in_body & (z > FELPA_ORLO - 0.06) & ~np.isin(labels, ["gamba_s", "gamba_d"])
        ys, zs = zip(*FELPA_COLLO)
        fields = [lambda p: p[2] - FELPA_ORLO,
                  lambda p: np.interp(p[1], ys, zs) - p[2],
                  lambda p: wrist_field(p, bones)]
        group_of = {"busto": 0, "braccio_s": 1, "braccio_d": 2}
    else:
        keep = in_body & (z < JEANS_VITA + 0.06) & np.isin(labels, ["busto", "gamba_s", "gamba_d"])
        fields = [lambda p: JEANS_VITA - p[2], lambda p: p[2] - JEANS_ORLO]
        group_of = {"busto": 0, "gamba_s": 1, "gamba_d": 2}
    bm, layers = garment_bmesh(body, keep, posed_co, posed_no, fields)

    # gruppo di ogni vertice del corpo e del capo: le altre parti (mani, testa, piedi) valgono 9
    body_group = np.array([group_of.get(lab, 9) for lab in labels])
    sel = in_body
    tree_co, tree_no, tree_group = posed_co[sel], posed_no[sel], body_group[sel]
    pts = np.array([[v[lay] for lay in layers[:3]] for v in bm.verts])
    near = kdtree.KDTree(len(tree_co))
    for i, p in enumerate(tree_co):
        near.insert(p, i)
    near.balance()
    groups = np.array([tree_group[near.find(p)[1]] for p in pts])

    off = offsets(bm, layers, hull, tree_co, tree_no, tree_group, groups)
    raw = off.copy()
    off = np.maximum(smooth(bm, off, LISCIATURA), SPESSORE_MINIMO[kind])
    nor = np.array([[v[lay] for lay in layers[3:]] for v in bm.verts])
    nor /= np.linalg.norm(nor, axis=1, keepdims=True)
    # forma del capo nella posa delle foto: il tessuto non segue l'anatomia, fa da ponte sugli avvallamenti
    legs = None
    if kind == "jeans":
        legs = {sx: (bones["calf_" + sd][:2] + bones["foot_" + sd][:2]) / 2 for sx, sd in ((1, "l"), (-1, "r"))}
        # tra le cosce le sagome delle foto non separano le gambe: lì il volume è troppo pieno
        crotch = (np.abs(pts[:, 0]) < 0.05) & (pts[:, 2] > JEANS_CAVALLO - 0.14) & (pts[:, 2] < JEANS_CAVALLO + 0.04)
        off[crotch] = np.minimum(off[crotch], 0.02)
    gap = SPESSORE_MINIMO[kind]
    if kind == "felpa":
        # il bordo in fondo resta staccato dal corpo quanto basta a coprire la vita dei jeans
        gap = gap + 0.01 * band(pts[:, 2], FELPA_ORLO, FELPA_ORLO + 0.06, 0.03)
    shape = drape(bm, pts, nor, off, gap)
    if kind == "felpa":
        hem = np.array([v.is_boundary for v in bm.verts]) & (np.abs(pts[:, 2] - FELPA_ORLO) < 0.03)
        shape[hem, 2] = FELPA_ORLO
        shape = taubin(bm, shape, 6)  # toglie le piccole pieghe a X lasciate dal taglio dell'orlo
    if legs is not None:
        shape = straight_legs(bm, shape, pts, legs)
    shape_nor = surface_normals(bm, shape)
    shape += shape_nor * (felpa_details if kind == "felpa" else jeans_details)(pts, bones)[:, None]
    rest = inverse_skin(bm, shape, body, rig)
    for v in bm.verts:
        v.co = rest[v.index]
    bm.normal_update()
    print(f"{kind}: {len(bm.verts)} vertici, scostamento mediano {np.median(raw) * 1000:.0f} mm "
          f"(10%: {np.percentile(raw, 10) * 1000:.0f}, 90%: {np.percentile(raw, 90) * 1000:.0f})")
    for lay in list(bm.verts.layers.float):
        bm.verts.layers.float.remove(lay)
    obj = garment_object("angelo_" + kind, bm, body, rig, SPESSORE_TESSUTO[kind])
    bm.free()
    return obj


# ---------------------------------------------------------------- jeans costruiti per anelli

JEANS_ANELLI = 0.005  # distanza tra gli anelli
JEANS_SPICCHI = 96  # punti per metà anello del bacino
JEANS_CUCITURA = 15  # punti della cucitura interna sotto il cavallo
JEANS_SCESA = 0.06  # quanto la cucitura interna scende sotto l'anello più basso del bacino


def jeans_gap(z):
    """Agio dei jeans sul bacino: aderenti alla vita (sotto la felpa), larghi su fianchi e sedere."""
    return np.interp(z, [JEANS_CAVALLO, JEANS_CAVALLO + 0.08, JEANS_VITA - 0.05, JEANS_VITA],
                     [0.024, 0.022, 0.012, 0.006])


def convexify(center, dirs, radii):
    """Anello convesso: il tessuto passa dritto sugli incavi (solco dei glutei, inguine)."""
    pts = center + dirs * radii[:, None]
    order = np.lexsort((pts[:, 1], pts[:, 0]))
    hull = []
    for pass_pts in (pts[order], pts[order][::-1]):
        part = []
        for q in pass_pts:
            while len(part) >= 2 and np.cross(part[-1] - part[-2], q - part[-2]) <= 0:
                part.pop()
            part.append(q)
        hull += part[:-1]
    hull = np.array(hull)
    out = radii.copy()
    for i, u in enumerate(dirs):
        best = 0.0
        for a, b in zip(hull, np.roll(hull, -1, axis=0)):
            # intersezione del raggio center + t u con il lato a-b
            m = np.array([[u[0], a[0] - b[0]], [u[1], a[1] - b[1]]])
            if abs(np.linalg.det(m)) < 1e-12:
                continue
            t, s_ = np.linalg.solve(m, a - center)
            if t > 0 and -1e-9 <= s_ <= 1 + 1e-9:
                best = max(best, t)
        out[i] = max(out[i], best)
    return out


def outer_radius(bvh, origin, dirs, z, reach=0.35):
    """Distanza dal centro alla superficie più esterna del corpo lungo ogni direzione: il raggio parte da
    fuori e va verso il centro (dal centro si colpirebbe l'interno coscia)."""
    out = np.full(len(dirs), np.nan)
    for i, u in enumerate(dirs):
        start = Vector((origin[0] + u[0] * reach, origin[1] + u[1] * reach, z))
        hit = bvh.ray_cast(start, Vector((-u[0], -u[1], 0.0)), reach)
        if hit[0] is not None:
            out[i] = reach - hit[3]
    return out


def concave_envelope(xs, ys):
    """Il più piccolo profilo concavo sopra i punti (xs, ys): il tessuto teso fa da ponte sugli incavi."""
    order = np.argsort(xs)
    hull = []
    for k in order:
        p = np.array([xs[k], ys[k]])
        while len(hull) >= 2 and np.cross(hull[-1] - hull[-2], p - hull[-2]) >= 0:
            hull.pop()
        hull.append(p)
    hull = np.array(hull)
    return np.interp(xs, hull[:, 0], hull[:, 1])


def body_radius(bvh, origin, dirs, z, fallback):
    """Distanza dal centro alla superficie del corpo lungo ogni direzione orizzontale."""
    out = np.full(len(dirs), fallback)
    for i, u in enumerate(dirs):
        hit = bvh.ray_cast(Vector((origin[0], origin[1], z)), Vector((u[0], u[1], 0.0)), 0.4)
        if hit[0] is not None:
            out[i] = hit[3]
    return out


def leg_axis(bones, side, z):
    knee, ankle = bones["calf_" + side], bones["foot_" + side]
    t = (z - ankle[2]) / (knee[2] - ankle[2])
    return ankle[:2] + t * (knee[:2] - ankle[:2])


def build_jeans(body, rig, posed_co, labels, in_body, bones, body_bvh):
    """Jeans: anelli convessi sul bacino dalla vita al cavallo, poi due gambe dritte a sezione ellittica che
    condividono la cucitura interna. Pesi dello scheletro presi dai vertici del corpo più vicini."""
    n = JEANS_SPICCHI
    angles = np.arange(2 * n) * np.pi / n
    dirs = np.column_stack([np.sin(angles), -np.cos(angles)])  # 0 = davanti, n/2 = sinistra (+x), n = dietro
    zs = np.arange(JEANS_VITA, JEANS_CAVALLO - 1e-6, -JEANS_ANELLI)
    sel = in_body & np.isin(labels, ["busto", "gamba_s", "gamba_d"])
    trunk = [list(f.vertices) for f in body.data.polygons if all(sel[i] for i in f.vertices)]
    trunk_bvh = BVHTree.FromPolygons([Vector(c) for c in posed_co], trunk)
    bm = bmesh.new()
    # centro degli anelli: metà dell'ingombro davanti-dietro del bacino, lisciato in altezza (una parabola)
    mids = []
    for z in zs:
        slab = sel & (np.abs(posed_co[:, 2] - z) < 0.01) & (np.abs(posed_co[:, 0]) < 0.08)
        mids.append((posed_co[slab, 1].min() + posed_co[slab, 1].max()) / 2)
    mid_y = np.polyval(np.polyfit(zs, mids, 2), zs)
    centers, radii = [], []
    for z, cy in zip(zs, mid_y):
        center = np.array([0.0, cy])
        r = outer_radius(trunk_bvh, center, dirs, z)
        # tra le cosce il centro è fuori dal corpo: i raggi che non toccano niente prendono il valore dei vicini
        miss = np.isnan(r)
        if miss.any():
            k = np.arange(len(r))
            r[miss] = np.interp(k[miss], k[~miss], r[~miss], period=len(r))
        centers.append(center)
        radii.append(convexify(center, dirs, r + jeans_gap(z)))
    # anche in altezza il tessuto passa dritto sugli incavi (curva lombare): per ogni direzione il raggio
    # diventa il più piccolo profilo concavo che sta sopra quello misurato
    radii = np.array(radii)
    low = zs < FELPA_ORLO - 0.03  # sopra, la vita resta aderente sotto la felpa
    for i in range(radii.shape[1]):
        radii[low, i] = concave_envelope(zs[low], radii[low, i])
    # lisciatura leggera lungo l'anello e in altezza: niente bande tra un anello e l'altro
    for _ in range(4):
        radii = 0.5 * radii + 0.25 * (np.roll(radii, 1, axis=1) + np.roll(radii, -1, axis=1))
        radii[1:-1] = 0.5 * radii[1:-1] + 0.25 * (radii[:-2] + radii[2:])
    rings = [[bm.verts.new((*(c + d * rr), z)) for d, rr in zip(dirs, r)] for c, r, z in zip(centers, radii, zs)]
    for up, down in zip(rings, rings[1:]):
        for i in range(2 * n):
            bm.faces.new((up[i], up[(i + 1) % (2 * n)], down[(i + 1) % (2 * n)], down[i]))
    bottom = rings[-1]
    z_p = zs[-1]
    front, back = np.array(bottom[0].co[:2]), np.array(bottom[n].co[:2])
    seam = []
    for m in range(1, JEANS_CUCITURA + 1):
        t = m / (JEANS_CUCITURA + 1)  # da dietro a davanti
        y = back[1] + (front[1] - back[1]) * t
        seam.append(bm.verts.new((0.0, y, z_p - JEANS_SCESA * np.sin(np.pi * t))))
    for sx, side in ((1, "l"), (-1, "r")):
        half = bottom[:n + 1] if sx > 0 else [bottom[0]] + bottom[n:][::-1]
        top = half + seam
        top_xy = np.array([v.co[:2] for v in top])
        z_top = z_p - JEANS_SCESA - 0.005
        prev = top
        for z in np.arange(z_top, JEANS_ORLO - 1e-6, -JEANS_ANELLI):
            axis = leg_axis(bones, side, z)
            rel = top_xy - leg_axis(bones, side, z_p)
            u = rel / np.linalg.norm(rel, axis=1, keepdims=True)
            grow = 1 + 0.18 * (1 - smoothstep(JEANS_ORLO + 0.05, JEANS_ORLO + 0.3, z))
            rx, ry = JEANS_RAGGIO * grow, JEANS_PROFONDITA * grow
            r_tube = 1 / np.sqrt((u[:, 0] / rx) ** 2 + (u[:, 1] / ry) ** 2)
            r_body = body_radius(body_bvh, axis, u, z, 0.0) + SPESSORE_MINIMO["jeans"]
            tube = axis + u * np.maximum(r_tube, r_body)[:, None]
            w = smoothstep(0.0, 0.12, z_top - z)
            xy = (1 - w) * (top_xy - leg_axis(bones, side, z_p) + axis) + w * tube
            xy[:, 0] = np.where(xy[:, 0] * sx < 0.004, 0.004 * sx, xy[:, 0])
            ring = [bm.verts.new((*q, z)) for q in xy]
            k = len(ring)
            for i in range(k):
                bm.faces.new((prev[i], prev[(i + 1) % k], ring[(i + 1) % k], ring[i]))
            prev = ring
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    # su una mesh aperta il verso può venire girato all'interno: le normali devono guardare fuori dalle gambe
    outward = 0.0
    for v in bm.verts:
        side = "l" if v.co.x > 0 else "r"
        c = leg_axis(bones, side, v.co.z) if v.co.z < JEANS_CAVALLO else np.array([0.0, 0.0])
        outward += v.normal.x * (v.co.x - c[0]) + v.normal.y * (v.co.y - c[1])
    print("jeans: normali", "verso fuori" if outward > 0 else "girate")
    if outward < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    bm.normal_update()

    # pesi: media dei 6 vertici del corpo più vicini, pesata con la distanza
    idx = np.where(sel)[0]
    tree = kdtree.KDTree(len(idx))
    for i in idx:
        tree.insert(posed_co[i], int(i))
    tree.balance()
    dl = bm.verts.layers.deform.verify()
    for v in bm.verts:
        acc = {}
        total = 0.0
        for _, j, dist in tree.find_n(v.co, 6):
            w = 1.0 / max(dist, 1e-4)
            total += w
            for g in body.data.vertices[j].groups:
                acc[g.group] = acc.get(g.group, 0.0) + w * g.weight
        for gi, wv in acc.items():
            v[dl][gi] = wv / total

    shape = np.array([v.co[:] for v in bm.verts])
    shape += np.array([v.normal[:] for v in bm.verts]) * jeans_details(shape, bones)[:, None]
    rest = inverse_skin(bm, shape, body, rig)
    for v in bm.verts:
        v.co = rest[v.index]
    bm.normal_update()
    print(f"jeans: {len(bm.verts)} vertici")
    obj = garment_object("angelo_jeans", bm, body, rig, SPESSORE_TESSUTO["jeans"])
    bm.free()
    return obj


# ---------------------------------------------------------------- dettagli (spostamenti lungo la normale)

def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def band(x, a, b, soft):
    """1 dentro [a, b], sfuma a 0 in soft."""
    return smoothstep(a - soft, a, x) * (1 - smoothstep(b, b + soft, x))


def groove(dist, width=0.0025, depth=0.0012):
    """Cucitura: solco stretto dove dist vale 0."""
    return -depth * np.exp(-(dist / width) ** 2)


def around(p, a, b):
    """Coordinate rispetto all'asse a->b: lungo l'asse (da a), distanza dall'asse, angolo intorno."""
    axis = (b - a) / np.linalg.norm(b - a)
    rel = p - a
    s = rel @ axis
    radial = rel - s[:, None] * axis
    ref = np.cross(axis, [0, 0, 1.0]) if abs(axis[2]) < 0.9 else np.array([1.0, 0, 0])
    ref /= np.linalg.norm(ref)
    ref2 = np.cross(axis, ref)
    return s, np.linalg.norm(radial, axis=1), np.arctan2(radial @ ref2, radial @ ref)


def folds(s, angle, period, seed):
    """Pieghe ad anello irregolari: l'anello ondeggia intorno all'asse invece di essere un cerchio."""
    phase = 1.3 * np.sin(2 * angle + seed) + 0.7 * np.sin(3 * angle + 2 * seed) + 0.4 * np.sin(5 * angle - seed)
    return 0.5 + 0.5 * np.sin(2 * np.pi * s / period + phase)


def felpa_details(p, bones):
    d = np.zeros(len(p))
    z = p[:, 2]
    # bordo a costine in fondo (5,5 cm), più stretto; sopra la felpa si gonfia un poco e ricade
    h = z - FELPA_ORLO
    d += -0.004 * band(h, 0.0, 0.05, 0.01) + 0.005 * band(h, 0.065, 0.11, 0.03)
    d += groove(h - 0.055) + 0.0015 * band(h, -0.01, 0.004, 0.003)
    # collo a costine (2 cm): staccato dal collo, cucitura alla base
    ys, zs = zip(*FELPA_COLLO)
    n = np.interp(p[:, 1], ys, zs) - z
    d += 0.003 * band(n, 0.0, 0.02, 0.004) + groove(n - 0.022)
    for side, sx in (("l", 1), ("r", -1)):
        on = (p[:, 0] * sx) > 0.05
        # spalla scesa: cucitura della manica 6 cm oltre la spalla
        s, r, ang = around(p, bones["upperarm_" + side], bones["lowerarm_" + side])
        near = on & (r < 0.11) & (s > -0.02)
        d[near] += groove(s[near] - 0.06)
        # polsino a costine (6 cm) e manica che si arriccia sull'avambraccio
        s, r, ang = around(p, bones["lowerarm_" + side], bones["hand_" + side])
        length = np.linalg.norm(bones["hand_" + side] - bones["lowerarm_" + side])
        w = length - s  # distanza dal polso
        arm = on & (r < 0.09) & (s > -0.05)
        cuff = band(w, -0.01, 0.06, 0.01)
        bunch = band(w, 0.07, 0.2, 0.05)
        strength = 0.6 + 0.4 * np.sin(2 * ang + 1.7 * sx) * np.sin(3 * ang - sx)
        d[arm] += (-0.006 * cuff + groove(w - 0.065)
                   + 0.007 * bunch * strength * folds(w + 0.015 * np.sin(ang + sx), ang, 0.038, 1.0 + sx))[arm]
    return d


def jeans_details(p, bones):
    d = np.zeros(len(p))
    z, x, y = p[:, 2], p[:, 0], p[:, 1]
    for side, sx in (("l", 1), ("r", -1)):
        leg = (x * sx) > 0.0
        s, r, ang = around(p, bones["foot_" + side], bones["calf_" + side])
        h = z - JEANS_ORLO
        # orlo ammucchiato sul pattino: pieghe ad anello sempre più fitte e profonde verso il basso
        stack = 1 - smoothstep(0.05, 0.3, h)
        uneven = 0.55 + 0.45 * np.sin(2 * ang + 2.3 * sx) * np.cos(3 * ang - sx)
        d[leg] += (0.008 * stack * uneven * folds(h + 0.018 * np.sin(2 * ang + sx), ang, 0.06, 2.0 + 1.7 * sx)
                   + 0.002 * band(h, -0.01, 0.012, 0.004))[leg]
        # cucitura laterale e interna: lungo la gamba, dove la gamba guarda fuori e dentro
        lat = np.abs(x - bones["calf_" + side][0])
        seam_y = np.interp(z, [0.17, 0.95], [-0.01, 0.0])
        d[leg & (z < 0.93) & (lat > 0.04)] += groove((y - seam_y)[leg & (z < 0.93) & (lat > 0.04)])
    # pieghe lunghe e oblique della gamba larga, più marcate in basso; dietro il ginocchio qualche piega
    for side, sx in (("l", 1), ("r", -1)):
        leg = (x * sx) > 0.0
        s_, r_, ang = around(p, bones["foot_" + side], bones["calf_" + side])
        low = band(z, JEANS_ORLO, JEANS_CAVALLO - 0.1, 0.1)
        drape_f = (np.sin(3 * ang + 6 * z + 1.3 * sx) + 0.6 * np.sin(5 * ang - 9 * z + sx)) / 1.6
        d[leg] += (0.0035 * low * drape_f)[leg]
    # tasche dietro applicate: pentagono a punta in basso, tessuto doppio (2 mm) con doppia cucitura sul bordo
    back = smoothstep(0.0, 0.04, y - 0.02)
    for sx in (1, -1):
        u = x * sx
        top, left, right = 0.95, 0.04, 0.145
        bottom = 0.815 + 0.022 * np.abs((u - 0.0925) / 0.0525)
        inside = band(u, left, right, 0.0015) * band(z, bottom, top, 0.0015)
        d += back * 0.0035 * inside
        edge = np.minimum.reduce([np.abs(u - left), np.abs(u - right), np.abs(z - bottom)])
        near = back * band(u, left - 0.01, right + 0.01, 0.002) * band(z, bottom - 0.01, top, 0.002)
        d += near * (groove(edge - 0.003, 0.0012, 0.0012) + groove(edge - 0.008, 0.0012, 0.0012))
    # cucitura centrale dietro, sotto la felpa fino al cavallo
    d += back * band(z, 0.78, 1.05, 0.02) * groove(x, 0.002, 0.0012)
    # patta davanti: cucitura a J e bottone in alto (sotto la felpa)
    front = y < -0.02
    fly_x = np.where(z > 0.86, 0.03, 0.03 * np.clip((z - 0.82) / 0.04, 0, 1))
    d += front * band(z, 0.82, 1.0, 0.01) * groove(x - fly_x, 0.002, 0.0012)
    d += front * band(z, 0.84, 1.0, 0.01) * groove(x, 0.002, 0.0009)
    return d


def wrist_field(p, bones):
    """Positivo prima del polso lungo l'avambraccio, negativo oltre (sulla mano); lontano dalle braccia vale 1."""
    side = "l" if p[0] > 0 else "r"
    elbow, wrist = bones["lowerarm_" + side], bones["hand_" + side]
    axis = wrist - elbow
    length = np.linalg.norm(axis)
    axis = axis / length
    s = (p - elbow) @ axis
    radial = np.linalg.norm((p - elbow) - s * axis)
    if s < 0 or radial > 0.09:
        return 1.0
    return (length - s) + FELPA_POLSO


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    work = os.path.abspath(argv[0])
    out_path = os.path.abspath(argv[1]) if len(argv) > 1 else bpy.data.filepath
    for name in ("angelo_felpa", "angelo_jeans"):
        if name in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[name])
    body = bpy.data.objects["angelo_corpo"]
    rig = vm.posed_rig()
    hull = Hull(os.path.join(work, "scafo.npz"))
    posed_co, posed_no = posed_body(body)
    labels = np.array([p or "altro" for p in vm.part_of_vertices(body)])
    gi = body.vertex_groups["body"].index
    in_body = np.array([any(g.group == gi and g.weight > 0.5 for g in v.groups) for v in body.data.vertices])
    bones = {b.name: np.array((rig.matrix_world @ b.head)[:]) for b in rig.pose.bones}
    faces = [list(f.vertices) for f in body.data.polygons if all(in_body[i] for i in f.vertices)]
    body_bvh = BVHTree.FromPolygons([Vector(c) for c in posed_co], faces)
    build("felpa", body, rig, hull, posed_co, posed_no, labels, in_body, bones, body_bvh)
    build_jeans(body, rig, posed_co, labels, in_body, bones, body_bvh)
    reset_pose(rig)
    bpy.ops.wm.save_as_mainfile(filepath=out_path)
    print("salvato", out_path)


if __name__ == "__main__":
    main()
