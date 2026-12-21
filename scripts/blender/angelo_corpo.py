"""Corpo e viso di Angelo, fase 1 dell'ADR 0013 (forma, tutto grigio).

Il corpo parte dal modello umano di base di MPFB (estensione di Blender, topologia MakeHuman)
ed è legato allo scheletro comune "game engine" (53 ossa: pelvis, spine_01, thigh_l…).
Il viso non si regola a mano: si adatta alle foto. Lo stesso rilevatore di punti del viso
(MediaPipe, 478 punti) gira sulla foto frontale e su un rendering del modello; ogni punto
del modello si sposta sul suo bersaglio (bersagli_viso.py) e il resto della testa segue con
una deformazione morbida (funzioni a base radiale).

Fasi, in Blender in background con le estensioni dell'utente attive (senza --factory-startup);
le lancia tutte crea_angelo.py:
    blender -b --python angelo_corpo.py -- <lavoro> base
        corpo, altezza, ritocchi del corpo -> <lavoro>/angelo_base.blend e il rendering
        <lavoro>/viso_modello.png (con camera_viso.json) su cui cercare i punti del viso
    blender -b <lavoro>/angelo_base.blend --python angelo_corpo.py -- <lavoro> punti3d
        punti del viso trovati sul rendering (punti_modello.json) -> punti 3D sulla mesh (modello_3d.json)
    blender -b <lavoro>/angelo_base.blend --python angelo_corpo.py -- <lavoro> finale <uscita.blend>
        deformazione sui bersagli (bersagli_viso.json), scheletro, barba e capelli
"""

import json
import math
import os
import sys

import bmesh
from mathutils.bvhtree import BVHTree
import bpy
import numpy as np
from mathutils import Vector

from bl_ext.blender_org.mpfb.services.humanservice import HumanService
from bl_ext.blender_org.mpfb.services.targetservice import TargetService

ALTEZZA = 1.67  # metri, a piedi nudi (dato di Angelo)

MACRO = {
    "gender": 1.0,
    "age": 0.5,  # circa 25 anni
    "muscle": 0.5,
    "weight": 0.38,  # corporatura asciutta
    "proportions": 0.55,
    "height": 0.3,
    "cupsize": 0.5,
    "firmness": 0.5,
    "race": {"asian": 0.04, "caucasian": 0.86, "african": 0.10},
}

# Ritocchi del corpo (il viso viene dalle foto): nome del target senza "-incr"/"-decr" ->
# valore con segno; per le coppie sinistra/destra il nome senza "l-"/"r-" vale per i due lati.
TARGET = {
    "neck-scale-horiz": -0.2,
    "measure-neck-height": 0.2,
    "measure-shoulder-dist": -0.1,
    "torso-scale-depth": -0.1,
    "upperarm-fat": -0.2,
    "lowerarm-fat": -0.2,
}

# Gruppi della mesh MPFB che restano visibili: il corpo e i bulbi oculari.
VISIBILI = ("body", "helper-l-eye", "helper-r-eye")
OCCHI = ("helper-l-eye", "helper-r-eye")

RISOLUZIONE_VISO = (768, 1024)
SMUSSATURA_RBF = 2e-3  # quanto la deformazione può discostarsi dai singoli punti (metri)
ITERAZIONI_LISCIATURA = 20
ARRETRA_OCCHI = 0.0008  # il bulbo resta appena dietro le palpebre
IRIDI = (468, 473)
# punti sulla linea tra le labbra: il raggio rischia di infilarsi nella fessura della bocca
LABBRA_INTERNE = {78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 191, 80, 81, 82, 13, 312, 311, 310, 415}


# ---------------------------------------------------------------- utilità

def _target_file(name, value):
    suffix = "incr" if value > 0 else "decr"
    for candidate in (f"{name}-{suffix}", f"{name}-{'up' if value > 0 else 'down'}"):
        path = TargetService.target_full_path(candidate)
        if path and os.path.basename(path).startswith(candidate + "."):
            return path
    path = TargetService.target_full_path(name)
    if path and os.path.basename(path).startswith(name + "."):
        return path
    raise KeyError(f"target non trovato: {name} ({value:+})")


def apply_targets(obj, targets):
    for name, value in targets.items():
        if abs(value) < 1e-4:
            continue
        sides = [name]
        probe = TargetService.target_full_path(f"l-{name}")
        if probe and os.path.basename(probe).startswith(f"l-{name}"):
            sides = [f"l-{name}", f"r-{name}"]
        for side in sides:
            TargetService.load_target(obj, _target_file(side, value), weight=abs(value))


def in_group(v, gi):
    return any(g.group == gi and g.weight > 0.5 for g in v.groups)


def group_indices(obj, name):
    gi = obj.vertex_groups[name].index
    return [v.index for v in obj.data.vertices if in_group(v, gi)]


def group_center(obj, name):
    idx = group_indices(obj, name)
    return sum((obj.data.vertices[i].co for i in idx), Vector()) / len(idx)


def body_height(obj):
    """Altezza e quota minima della parte visibile (gruppo body), in metri."""
    zs = [obj.data.vertices[i].co.z for i in group_indices(obj, "body")]
    return max(zs) - min(zs), min(zs)


def visible_group(obj):
    vg = obj.vertex_groups.get("visibile") or obj.vertex_groups.new(name="visibile")
    idx = sorted({i for n in VISIBILI for i in group_indices(obj, n)})
    vg.add(idx, 1.0, "REPLACE")
    obj.modifiers["Hide helpers"].vertex_group = "visibile"


def material(name, color):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.6
    return mat


def detection_skin_material():
    """Pelle con labbra e sopracciglia dipinte (texture di MPFB): MediaPipe trova i contorni giusti."""
    from bl_ext.blender_org.mpfb.services.locationservice import LocationService
    path = LocationService.get_user_data(
        os.path.join("skins", "young_caucasian_male", "young_lightskinned_male_diffuse.png"))
    mat = material("pelle_rilevamento_texture", (0.75, 0.52, 0.4))
    nodes = mat.node_tree.nodes
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(path)
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def grey_material():
    return material("grigio", (0.5, 0.5, 0.5))


def hair_material():
    """Grigio più scuro per barba e capelli: in fase 1 serve solo a leggerne la forma."""
    return material("grigio_peli", (0.18, 0.18, 0.18))


IRIDE_SEMIANGOLO = 32  # gradi: l'iride vista dal centro del bulbo (iride di circa 12 mm)


def beard_material():
    """Barba rada: un grigio a metà tra pelle e capelli, perché la pelle si vede tra i peli."""
    return material("grigio_barba", (0.3, 0.3, 0.3))


def set_body_materials(body, skin, white, iris):
    """Pelle su tutto il corpo; sul bulbo oculare bianco e, davanti, l'iride."""
    body.data.materials.clear()
    for mat in (skin, white, iris):
        body.data.materials.append(mat)
    mats = [0] * len(body.data.polygons)
    limit = math.cos(math.radians(IRIDE_SEMIANGOLO))
    for name in OCCHI:
        idx = set(group_indices(body, name))
        center = group_center(body, name)
        for poly in body.data.polygons:
            if all(v in idx for v in poly.vertices):
                d = (poly.center - center).normalized()
                mats[poly.index] = 2 if -d.y > limit else 1
    body.data.polygons.foreach_set("material_index", mats)


def set_material(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def save(path):
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print("salvato", path)


# ---------------------------------------------------------------- fase base

def face_camera(body):
    """Fotocamera frontale fissa sul viso del modello, per il rilevatore di punti."""
    eye = (group_center(body, "joint-l-eye") + group_center(body, "joint-r-eye")) / 2
    cam = bpy.data.objects.new("camera_viso", bpy.data.cameras.new("camera_viso"))
    bpy.context.scene.collection.objects.link(cam)
    cam.data.lens = 50
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 24
    cam.location = (eye.x, eye.y - 0.6, eye.z - 0.02)
    cam.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.scene.camera = cam
    return cam


def render_face(body, out_dir):
    """Rendering del viso con un colore pelle neutro: MediaPipe lo riconosce come un volto."""
    scene = bpy.context.scene
    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    scene.render.resolution_x, scene.render.resolution_y = RISOLUZIONE_VISO
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("mondo")
    scene.world = world
    world.use_nodes = True
    next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs["Color"].default_value = (0.6, 0.6, 0.6, 1)
    sun = bpy.data.objects.new("sole", bpy.data.lights.new("sole", "SUN"))
    sun.data.energy = 2.5
    # luce dall'alto, davanti e un po' di lato (direzione in cui viaggia la luce)
    sun.rotation_euler = Vector((0.4, 1.0, -0.9)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(sun)
    cam = face_camera(body)
    # occhi con bianco e iride, labbra colorate: con tutto color pelle MediaPipe legge male occhi e bocca
    set_body_materials(body, detection_skin_material(),
                       material("bianco_rilevamento", (0.85, 0.85, 0.82)), material("iride_rilevamento", (0.12, 0.07, 0.04)))
    scene.render.filepath = os.path.join(out_dir, "viso_modello.png")
    bpy.ops.render.render(write_still=True)
    json.dump({"location": list(cam.location), "rotation": list(cam.rotation_euler),
               "lens": cam.data.lens, "sensor_height": cam.data.sensor_height,
               "risoluzione": RISOLUZIONE_VISO},
              open(os.path.join(out_dir, "camera_viso.json"), "w"))
    for obj in (cam, sun):
        bpy.data.objects.remove(obj)
    set_material(body, grey_material())


def build_base(out_dir):
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    human = HumanService.create_human(macro_detail_dict=MACRO)
    apply_targets(human, TARGET)
    TargetService.bake_targets(human)

    # scala esatta all'altezza reale, poi piedi a terra
    height, _ = body_height(human)
    k = ALTEZZA / height
    human.scale = (k, k, k)
    bpy.ops.object.select_all(action="DESELECT")
    human.select_set(True)
    bpy.context.view_layer.objects.active = human
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    _, zmin = body_height(human)
    human.location.z -= zmin
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    visible_group(human)
    human.name = human.data.name = "angelo_corpo"
    for poly in human.data.polygons:
        poly.use_smooth = True
    set_material(human, grey_material())
    render_face(human, out_dir)
    save(os.path.join(out_dir, "angelo_base.blend"))


# ---------------------------------------------------------------- fase punti3d

def project_points(out_dir):
    """Ogni punto trovato sul rendering diventa il punto della mesh colpito dal raggio della fotocamera."""
    cam_info = json.load(open(os.path.join(out_dir, "camera_viso.json")))
    found = json.load(open(os.path.join(out_dir, "punti_modello.json")))["punti"]
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = cam_info["risoluzione"]
    cam = bpy.data.objects.new("camera_viso", bpy.data.cameras.new("camera_viso"))
    scene.collection.objects.link(cam)
    cam.location = cam_info["location"]
    cam.rotation_euler = cam_info["rotation"]
    cam.data.lens = cam_info["lens"]
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = cam_info["sensor_height"]
    bpy.context.view_layer.update()
    tr, br, bl, tl = cam.data.view_frame(scene=scene)
    w, h = cam_info["risoluzione"]
    body = bpy.data.objects["angelo_corpo"]
    eyes = [(group_center(body, n), max((body.data.vertices[i].co - group_center(body, n)).length
                                        for i in group_indices(body, n))) for n in OCCHI]
    lips = [i for i in group_indices(body, "lips") if body.data.vertices[i].normal.y < -0.3]
    lips_co = np.array([body.data.vertices[i].co[:] for i in lips])
    skin = group_indices(body, "body")
    skin_co = np.array([body.data.vertices[i].co[:] for i in skin])
    deps = bpy.context.evaluated_depsgraph_get()
    out = []
    for idx, (x, y, _) in enumerate(found):
        local = tl + (tr - tl) * (x / w) + (bl - tl) * (y / h)
        direction = (cam.matrix_world.to_3x3() @ local).normalized()
        hit, loc, *_ = scene.ray_cast(deps, cam.matrix_world.translation, direction)
        if idx in LABBRA_INTERNE:
            # il vertice del bordo delle labbra (rivolto in avanti) più vicino al raggio
            origin = np.array(cam.matrix_world.translation[:])
            d = np.array(direction[:])
            rel = lips_co - origin
            dist = np.linalg.norm(rel - np.outer(rel @ d, d), axis=1)
            out.append(list(lips_co[np.argmin(dist)]))
            continue
        on_eye = hit and any((loc - c).length < r + 0.0005 for c, r in eyes)
        if hit and on_eye and idx not in IRIDI:
            # punto sul bordo della palpebra che il raggio manca di poco: il vertice di pelle più vicino
            near = skin_co[np.argmin(np.linalg.norm(skin_co - np.array(loc[:]), axis=1))]
            loc = Vector(near) if np.linalg.norm(near - np.array(loc[:])) < 0.003 else None
        # le iridi stanno sul bulbo: valgono solo per la scala (distanza tra gli occhi)
        out.append(list(loc) if hit and loc is not None else None)
    json.dump({"punti": out}, open(os.path.join(out_dir, "modello_3d.json"), "w"))
    print(f"punti 3D: {sum(p is not None for p in out)} di {len(out)}")


# ---------------------------------------------------------------- fase finale

def rbf_displacement(centers, values, points, smoothing=2e-5):
    """Interpolazione a base radiale (nucleo |r|, parte affine): spostamenti morbidi in tutto lo spazio."""
    n = len(centers)
    k = np.linalg.norm(centers[:, None] - centers[None], axis=2) + smoothing * np.eye(n)
    p = np.hstack([np.ones((n, 1)), centers])
    a = np.zeros((n + 4, n + 4))
    a[:n, :n], a[:n, n:], a[n:, :n] = k, p, p.T
    rhs = np.vstack([values, np.zeros((4, 3))])
    sol = np.linalg.solve(a, rhs)
    w, aff = sol[:n], sol[n:]
    out = np.empty_like(points)
    for s in range(0, len(points), 2000):
        chunk = points[s:s + 2000]
        kv = np.linalg.norm(chunk[:, None] - centers[None], axis=2)
        out[s:s + 2000] = kv @ w + np.hstack([np.ones((len(chunk), 1)), chunk]) @ aff
    return out


def smooth_on_mesh(obj, disp, region, iterations):
    """Liscia il campo di spostamento sulla superficie (media con i vicini), solo nella regione:
    toglie le increspature dovute alle piccole imprecisioni dei punti, la forma resta."""
    edges = np.empty(len(obj.data.edges) * 2, dtype=np.int64)
    obj.data.edges.foreach_get("vertices", edges)
    edges = edges.reshape(-1, 2)
    mask = np.zeros(len(disp), bool)
    mask[region] = True
    edges = edges[mask[edges[:, 0]] & mask[edges[:, 1]]]
    deg = np.zeros(len(disp))
    np.add.at(deg, edges[:, 0], 1)
    np.add.at(deg, edges[:, 1], 1)
    movable = mask & (deg > 0)
    for _ in range(iterations):
        acc = np.zeros_like(disp)
        np.add.at(acc, edges[:, 0], disp[edges[:, 1]])
        np.add.at(acc, edges[:, 1], disp[edges[:, 0]])
        avg = acc[movable] / deg[movable, None]
        disp[movable] = 0.5 * disp[movable] + 0.5 * avg
    return disp


def fit_face(body, out_dir):
    model = json.load(open(os.path.join(out_dir, "modello_3d.json")))["punti"]
    targets = json.load(open(os.path.join(out_dir, "bersagli_viso.json")))["bersagli"]
    pairs = [(m, t) for i, (m, t) in enumerate(zip(model, targets))
             if m is not None and t is not None and i not in IRIDI and i < 468]
    centers = np.array([m for m, _ in pairs])
    values = np.array([t for _, t in pairs]) - centers

    co = np.array([v.co[:] for v in body.data.vertices])
    chin_z = centers[:, 2].min()
    face_y = centers[:, 1].max()  # punti del viso più indietro (vicino alle orecchie)
    # ancore ferme: nuca e collo, così la deformazione resta sulla faccia
    anchors = np.where(((co[:, 1] > face_y + 0.035) & (co[:, 2] > chin_z - 0.06)) |
                       ((co[:, 2] < chin_z - 0.05) & (co[:, 2] > chin_z - 0.12)))[0][::4]
    all_centers = np.vstack([centers, co[anchors]])
    all_values = np.vstack([values, np.zeros((len(anchors), 3))])

    head = np.where(co[:, 2] > chin_z - 0.12)[0]
    disp = np.zeros_like(co)
    disp[head] = rbf_displacement(all_centers, all_values, co[head], smoothing=SMUSSATURA_RBF)
    # sfuma a zero scendendo sul collo
    t = np.clip((co[head, 2] - (chin_z - 0.11)) / 0.05, 0, 1)
    disp[head] *= (t * t * (3 - 2 * t))[:, None]
    disp = smooth_on_mesh(body, disp, head, ITERAZIONI_LISCIATURA)
    new = co + disp
    # i bulbi oculari si spostano rigidi, come le palpebre intorno
    for name in OCCHI:
        idx = group_indices(body, name)
        c = co[idx].mean(0)
        radius = np.linalg.norm(co[idx] - c, axis=1).max()
        near = np.where(np.linalg.norm(co - c, axis=1) < radius + 0.006)[0]
        near = np.setdiff1d(near, idx)
        new[idx] = co[idx] + disp[near].mean(0) + np.array([0.0, ARRETRA_OCCHI, 0.0])
    body.data.vertices.foreach_set("co", new.ravel())
    body.data.update()
    print(f"viso adattato: {len(pairs)} punti, {len(anchors)} ancore, spostamento medio "
          f"{np.linalg.norm(values, axis=1).mean() * 1000:.1f} mm")


# ---------------------------------------------------------------- barba e capelli

BARBA_SPESSORE = 0.0012  # barba molto corta e rada: poco più di un velo (metri)
BARBA_SOGLIE = (0.35, 0.65)  # densità dei peli: sotto la prima niente barba, sopra la seconda piena
BARBA_COLLO = 0.045  # sotto il mento la barba scende al massimo di tanto (metri)
BARBA_LISCIATURA = 6  # passaggi di media con i vicini sulla mesh suddivisa (lati di 2-3 mm)
CAPELLI_SPESSORE = 0.006
# attaccatura dei capelli: (distanza dalle orecchie verso la nuca, altezza sopra gli occhi), metri.
# Davanti alta sulla fronte, scende alle basette davanti all'orecchio, sulla nuca arriva sotto le orecchie.
CAPELLI_ATTACCATURA = [(-0.08, 0.072), (-0.045, 0.060), (-0.025, 0.035), (-0.012, -0.030), (0.0, 0.012),
                       (0.02, 0.0), (0.045, -0.075)]
CAPELLI_SFUMATURA = 0.008


def load_map(path):
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]  # riga 0 in alto
    bpy.data.images.remove(img)
    return px


def sample(px, x, y):
    """Valore bilineare di rosso e verde nel punto (x, y) della mappa; fuori dalla mappa: 0."""
    h, w = px.shape[:2]
    if not (0 <= x < w - 1 and 0 <= y < h - 1):
        return 0.0, 0.0
    x0, y0 = int(x), int(y)
    fx, fy = x - x0, y - y0
    c = (px[y0, x0] * (1 - fx) * (1 - fy) + px[y0, x0 + 1] * fx * (1 - fy) +
         px[y0 + 1, x0] * (1 - fx) * fy + px[y0 + 1, x0 + 1] * fx * fy)
    return float(c[0]), float(c[1])


def visible_from(tree, p, eye, tolerance=0.003):
    """True se il punto p si vede da eye: il primo punto del corpo sul raggio è p stesso."""
    d = p - eye
    dist = np.linalg.norm(d)
    hit = tree.ray_cast(Vector(eye), Vector(d / dist), dist + 1.0)
    return hit[0] is None or hit[3] > dist - tolerance


def beard_density(points, normals, fit, front_map, side_map, tree, scale=0.5):
    """Densità della barba in ogni punto: dalla foto che lo vede meglio (fronte o lato).
    Un punto nascosto in una foto (il collo sotto il mento visto di fronte) non prende nulla da quella foto."""
    fr, sd = fit["fronte"], fit["lato"]
    s, r, t = fr["s"], np.array(fr["R"]), np.array(fr["t"])
    f, dist = fr["focale_px"], fr["distanza"]
    w, h = fr["dimensione"]
    sig, phi, st = sd["sigma"], sd["phi"], np.array(sd["t"])
    c, sn = math.cos(phi), math.sin(phi)
    cam = t + s * r @ np.array([0.0, -dist, 0.0])
    out = np.zeros(len(points))
    for i, (p, n) in enumerate(zip(points, normals)):
        p_out = p + n * 0.0015  # appena fuori dalla pelle, per non colpire la superficie stessa
        # foto frontale
        q = r.T @ (p - t) / s
        depth = dist + q[1]
        d_f, v_f = sample(front_map, (f * q[0] / depth + w / 2) * scale, (f * -q[2] / depth + h / 2) * scale)
        w_f = max(0.0, -n[1]) ** 2 * v_f * visible_from(tree, p_out, cam)
        # foto di lato (lato destro; il sinistro è simmetrico)
        yz = (np.array([p[1], p[2]]) - st) / sig
        mu, mv = c * yz[0] + sn * yz[1], -sn * yz[0] + c * yz[1]
        d_s, v_s = sample(side_map, -mu * scale, -mv * scale)
        side_eye = p_out + np.array([math.copysign(1.0, p[0]), 0.0, 0.0])
        w_s = (abs(n[0]) + 0.6 * max(0.0, -n[2])) ** 2 * v_s * visible_from(tree, p_out, side_eye)
        if w_f + w_s > 1e-4:
            # se nessuna foto vede bene il punto (di taglio, o fuori dalla zona) la barba sfuma a zero
            out[i] = (d_f * w_f + d_s * w_s) / (w_f + w_s) * min(1.0, (w_f + w_s) / 0.35)
    return out


def shell_object(name, bm, rig, groups, weights, thickness):
    """Oggetto guscio dalla bmesh: spessore verso l'esterno pesato per vertice, stesse ossa del corpo."""
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    for g in groups:
        obj.vertex_groups.new(name=g)
    fade = obj.vertex_groups.new(name="spessore")
    for i, wv in enumerate(weights):
        fade.add([i], float(wv), "REPLACE")
    obj.parent = rig
    sol = obj.modifiers.new("spessore", "SOLIDIFY")
    sol.thickness = thickness
    sol.offset = 1.0
    sol.use_even_offset = False  # con l'offset uniforme le pieghe strette fanno punte
    sol.vertex_group = "spessore"
    sol.thickness_vertex_group = 0.0
    sol.use_rim = False
    obj.modifiers.new("scheletro", "ARMATURE").object = rig
    set_material(obj, hair_material())
    for poly in mesh.polygons:
        poly.use_smooth = True
    return obj


def face_region_bmesh(body, keep_vertex, cuts):
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.verts.ensure_lookup_table()
    keep = [f for f in bm.faces if all(keep_vertex(v.index) for v in f.verts)]
    keep_set = set(keep)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in keep_set], context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    if cuts:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    bm.normal_update()
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    return bm


def iso_trim(bm, layer, level=0.05):
    """Taglia la mesh lungo la linea dove il peso vale level e tiene la parte sopra: il bordo segue la
    curva di livello, non i lati delle facce (niente scalini). Restituisce i pesi riscalati da 0 a 1."""
    for e in list(bm.edges):
        a, b = e.verts
        wa, wb = a[layer], b[layer]
        if (wa - level) * (wb - level) < 0:
            fac = (level - wa) / (wb - wa)
            _, nv = bmesh.utils.edge_split(e, a, fac)
            nv[layer] = level
    for f in list(bm.faces):
        on = [vv for vv in f.verts if abs(vv[layer] - level) < 1e-6]
        if len(on) == 2 and not any(e.other_vert(on[0]) is on[1] for e in on[0].link_edges):
            bmesh.ops.connect_verts(bm, verts=on)
    drop = [f for f in bm.faces if all(vv[layer] <= level + 1e-6 for vv in f.verts)]
    bmesh.ops.delete(bm, geom=drop, context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[vv for vv in bm.verts if not vv.link_faces], context="VERTS")
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    bm.normal_update()
    return np.array([max(0.0, (vv[layer] - level) / (1 - level)) for vv in bm.verts])


LABBRA_CONTORNO_MODELLO = (61, 37, 0, 267, 291, 314, 17, 84)


def inside_polygon(x, y, poly):
    inside = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def polygon_distance(x, y, poly):
    best = 1e9
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        dx, dy = x2 - x1, y2 - y1
        t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(x - x1 - t * dx, y - y1 - t * dy))
    return best


def build_beard(body, rig, out_dir, maps_dir):
    fit = json.load(open(os.path.join(out_dir, "bersagli_viso.json")))
    front_map = load_map(os.path.join(maps_dir, "barba-avanti.png"))
    side_map = load_map(os.path.join(maps_dir, "barba-lato.png"))
    v = body.data.vertices
    in_body = set(group_indices(body, "body"))
    # il gruppo "lips" di MPFB è più largo del rosso delle labbra: il contorno vero lo dà la foto
    excluded = set(group_indices(body, "ears"))
    eye_z = (group_center(body, "joint-l-eye").z + group_center(body, "joint-r-eye").z) / 2
    ear_y = group_center(body, "ears").y
    chin_z = group_center(body, "lips").z - 0.06

    # contorno delle labbra dove l'adattamento le ha messe (punti tenuti della bocca, in ordine)
    targets = fit["bersagli"]
    lip_poly = [(targets[k][0], targets[k][2]) for k in LABBRA_CONTORNO_MODELLO if targets[k]]
    lips = set(group_indices(body, "lips"))

    def candidate(i):
        co = v[i].co
        if i not in in_body or i in excluded or not (chin_z - 0.10 < co.z < eye_z + 0.01 and co.y < ear_y + 0.015):
            return False
        if i in lips and v[i].normal.y > -0.2:
            return False  # interno della bocca
        return True

    bm = face_region_bmesh(body, candidate, cuts=2)
    pts = np.array([vv.co[:] for vv in bm.verts])
    nrm = np.array([vv.normal[:] for vv in bm.verts])
    whole = face_region_bmesh(body, lambda i: i in in_body, cuts=0)  # solo la pelle, senza le geometrie d'aiuto
    tree = BVHTree.FromBMesh(whole)
    whole.free()
    dens = beard_density(pts, nrm, fit, front_map, side_map, tree)
    # media con i vicini sulla superficie: zone continue, senza grumi
    edges = np.array([[e.verts[0].index, e.verts[1].index] for e in bm.edges])
    deg = np.bincount(edges.ravel(), minlength=len(dens)).astype(float)
    for _ in range(BARBA_LISCIATURA):
        acc = np.zeros_like(dens)
        np.add.at(acc, edges[:, 0], dens[edges[:, 1]])
        np.add.at(acc, edges[:, 1], dens[edges[:, 0]])
        dens = 0.5 * dens + 0.5 * acc / np.maximum(deg, 1)
    lo, hi = BARBA_SOGLIE
    t = np.clip((dens - lo) / (hi - lo), 0, 1)
    weights = t * t * (3 - 2 * t)
    # niente barba sul rosso delle labbra: sfuma nei 2 mm fuori dal contorno
    for k, (x, z) in enumerate(pts[:, [0, 2]]):
        if abs(x) < 0.04 and inside_polygon(x, z, lip_poly):
            weights[k] = 0.0
        elif abs(x) < 0.045:
            weights[k] *= min(1.0, polygon_distance(x, z, lip_poly) / 0.002)
    # niente barba sul naso: sopra il punto sotto il naso (subnasale), al centro del viso
    subnasal_z = targets[2][2]
    nose = (np.abs(pts[:, 0]) < 0.022)
    weights[nose] *= np.clip((subnasal_z - 0.0005 - pts[nose, 2]) / 0.002, 0, 1)
    # sotto la mascella la barba finisce sfumando
    # il limite segue la mandibola: sotto il mento scende, verso l'orecchio risale all'angolo della mascella
    floor = np.interp(pts[:, 1], [ear_y - 0.09, ear_y - 0.05, ear_y - 0.035, ear_y],
                      [chin_z - BARBA_COLLO, chin_z - 0.035, chin_z + 0.01, chin_z + 0.02])
    weights *= np.clip((pts[:, 2] - floor) / 0.015, 0, 1)
    # al bordo della zona considerata lo spessore va a zero
    for vv in bm.verts:
        if vv.is_boundary:
            weights[vv.index] = 0.0
    layer = bm.verts.layers.float.new("spessore")
    for vv in bm.verts:
        vv[layer] = float(weights[vv.index])
    weights = iso_trim(bm, layer)
    obj = shell_object("angelo_barba", bm, rig, [g.name for g in body.vertex_groups], weights, BARBA_SPESSORE)
    set_material(obj, beard_material())
    bm.free()
    print(f"barba: {len(obj.data.vertices)} vertici")


SOPRACCIGLIA_SPESSORE = 0.0025


def build_brows(body, rig, out_dir, maps_dir):
    """Sopracciglia folte dalla foto frontale: guscio sottile, bordi sfumati."""
    fit = json.load(open(os.path.join(out_dir, "bersagli_viso.json")))
    front_map = load_map(os.path.join(maps_dir, "sopracciglia-avanti.png"))
    no_side = np.zeros_like(front_map)
    v = body.data.vertices
    in_body = set(group_indices(body, "body"))
    eyes = [group_center(body, n) for n in ("joint-l-eye", "joint-r-eye")]
    eye_z = (eyes[0].z + eyes[1].z) / 2
    ear_y = group_center(body, "ears").y

    def candidate(i):
        co = v[i].co
        return i in in_body and eye_z < co.z < eye_z + 0.045 and co.y < ear_y - 0.03

    bm = face_region_bmesh(body, candidate, cuts=2)
    pts = np.array([vv.co[:] for vv in bm.verts])
    nrm = np.array([vv.normal[:] for vv in bm.verts])
    whole = face_region_bmesh(body, lambda i: i in in_body, cuts=0)
    tree = BVHTree.FromBMesh(whole)
    whole.free()
    dens = beard_density(pts, nrm, fit, front_map, no_side, tree)
    t = np.clip((dens - 0.3) / 0.4, 0, 1)
    weights = t * t * (3 - 2 * t)
    for vv in bm.verts:
        if vv.is_boundary:
            weights[vv.index] = 0.0
    layer = bm.verts.layers.float.new("spessore")
    for vv in bm.verts:
        vv[layer] = float(weights[vv.index])
    weights = iso_trim(bm, layer)
    obj = shell_object("angelo_sopracciglia", bm, rig, [g.name for g in body.vertex_groups], weights,
                       SOPRACCIGLIA_SPESSORE)
    bm.free()
    print(f"sopracciglia: {len(obj.data.vertices)} vertici")


def build_hair(body, rig):
    """Capelli corti sotto il casco: attaccatura sulla fronte, basette, nuca; bordi sfumati.
    L'altezza dell'attaccatura cambia con continuità dalla fronte alla nuca (CAPELLI_ATTACCATURA)."""
    v = body.data.vertices
    in_body = set(group_indices(body, "body"))
    ears = set(group_indices(body, "ears"))
    eye_z = (group_center(body, "joint-l-eye").z + group_center(body, "joint-r-eye").z) / 2
    ear_y = group_center(body, "ears").y

    def candidate(i):
        return i in in_body and i not in ears and v[i].co.z > eye_z - 0.10

    bm = face_region_bmesh(body, candidate, cuts=2)
    knots_y = [ear_y + dy for dy, _ in CAPELLI_ATTACCATURA]
    knots_z = [eye_z + dz for _, dz in CAPELLI_ATTACCATURA]
    pts = np.array([vv.co[:] for vv in bm.verts])
    line = np.interp(pts[:, 1], knots_y, knots_z)
    t = np.clip((pts[:, 2] - line) / CAPELLI_SFUMATURA, 0, 1)
    weights = t * t * (3 - 2 * t)
    layer = bm.verts.layers.float.new("spessore")
    for vv in bm.verts:
        vv[layer] = float(weights[vv.index])
    weights = iso_trim(bm, layer)
    shell_object("angelo_capelli", bm, rig, [g.name for g in body.vertex_groups], weights, CAPELLI_SPESSORE)
    bm.free()


def build_final(out_dir, out_path):
    body = bpy.data.objects["angelo_corpo"]
    fit_face(body, out_dir)
    rig = HumanService.add_builtin_rig(body, "game_engine")
    rig.name = rig.data.name = "angelo_rig"
    set_body_materials(body, grey_material(), material("grigio_bianco_occhi", (0.8, 0.8, 0.8)),
                       material("grigio_iride", (0.1, 0.1, 0.1)))
    build_beard(body, rig, out_dir, os.path.join(os.path.dirname(out_path), "punti"))
    build_brows(body, rig, out_dir, os.path.join(os.path.dirname(out_path), "punti"))
    build_hair(body, rig)
    save(out_path)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    out_dir = os.path.abspath(argv[0])
    stage = argv[1]
    os.makedirs(out_dir, exist_ok=True)
    if stage == "base":
        build_base(out_dir)
    elif stage == "punti3d":
        project_points(out_dir)
    elif stage == "finale":
        build_final(out_dir, os.path.abspath(argv[2]))
    else:
        raise SystemExit(f"fase sconosciuta: {stage}")


if __name__ == "__main__":
    main()
