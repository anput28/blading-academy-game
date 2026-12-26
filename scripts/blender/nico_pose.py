"""Pose e animazioni di Nico, scritte con nomi d'osso semplici e tradotte sullo scheletro
"game engine" di MPFB (crea_nico.py).

Le rotazioni sono in gradi, attorno agli assi del personaggio a riposo (X verso la sua sinistra,
Y indietro, Z in alto: il personaggio guarda -Y) e relative all'osso genitore. Le posizioni dei
pattini (foot_ik) sono le caviglie di uno scheletro di riferimento con le caviglie a riposo in
(±0.10, 0, 0.17) e gambe lunghe 0.79 m: si scalano sulle gambe vere.
"""

import math

import bpy
from mathutils import Euler, Quaternion, Vector

V = Vector
FPS = 30

# nome semplice -> [(osso dello scheletro, quota della rotazione)]
BONE_MAP = {
    "hips": [("pelvis", 1.0)],
    "spine": [("spine_01", 1.0)],
    "chest": [("spine_02", 0.4), ("spine_03", 0.6)],
    "neck": [("neck_01", 1.0)],
    "head": [("head", 1.0)],
}
for _s, _m in (("L", "l"), ("R", "r")):
    BONE_MAP.update({
        f"shoulder.{_s}": [(f"clavicle_{_m}", 1.0)],
        f"upper_arm.{_s}": [(f"upperarm_{_m}", 1.0)],
        f"forearm.{_s}": [(f"lowerarm_{_m}", 1.0)],
        f"hand.{_s}": [(f"hand_{_m}", 1.0)],
        f"foot_ik.{_s}": [(f"foot_ik_{_m}", 1.0)],
        f"knee.{_s}": [(f"knee_pole_{_m}", 1.0)],  # (0, 0, gradi): dove punta il ginocchio rispetto al pattino
    })
REF_ANKLE = {"L": V((0.10, 0.0, 0.17)), "R": V((-0.10, 0.0, 0.17))}
REF_LEG = 0.79

# dita rilassate (rotazione locale attorno all'asse X dell'osso, gradi) in tutte le pose
FINGER_CURL = {"01": 12, "02": 22, "03": 16}
THUMB_CURL = {"01": 0, "02": 10, "03": 10}

SCALE = {"leg": 1.0}

SIDES = {"L": "R", "R": "L"}


def mirror_name(n):
    if n.endswith(".L"):
        return n[:-1] + "R"
    if n.endswith(".R"):
        return n[:-1] + "L"
    return n


def mirror_pose(pose):
    """Specchia sinistra/destra."""
    out = {}
    for name, val in pose.items():
        m = mirror_name(name)
        if isinstance(val, dict):
            nv = {}
            if "loc" in val:
                x, y, z = val["loc"]
                nv["loc"] = (-x, y, z)
            if "rot" in val:
                rx, ry, rz = val["rot"]
                nv["rot"] = (rx, -ry, -rz)
            out[m] = nv
        else:
            rx, ry, rz = val
            out[m] = (rx, -ry, -rz)
    return out


def merge(*poses):
    out = {}
    for p in poses:
        for k, v in p.items():
            out[k] = v
    return out


def feet(lx, ly, rx_, ry_, lyaw=6, ryaw=-6, lz=0.17, rz=0.17, lrot=None, rrot=None):
    """Caviglie (posizioni assolute) e rotazione dei pattini (pitch, rollio, imbardata in gradi)."""
    return {
        "foot_ik.L": {"loc": (lx, ly, lz), "rot": lrot or (0, 0, lyaw)},
        "foot_ik.R": {"loc": (rx_, ry_, rz), "rot": rrot or (0, 0, ryaw)},
    }




def to_quat(rx, ry, rz):
    return Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_quaternion()


def planted(arm, side, rot, contact, target):
    """Un pattino appoggiato all'ostacolo: girato di `rot` (pitch, rollio, imbardata), con il suo punto `contact`
    (CONTACTS nel modulo del pattino) in `target`, in metri veri rispetto all'origine del personaggio."""
    rest = arm.data.bones[f"foot_{side.lower()}"].head_local
    x, y, z = contact
    offset = V((x if side == "L" else -x, y, z - rest.z))
    ankle = V(target) - to_quat(*rot) @ offset
    return {f"foot_ik.{side}": {"loc": tuple(REF_ANKLE[side] + (ankle - rest) / SCALE["leg"]), "rot": rot}}


def apply_pose(arm, pose, frame):
    """Mette lo scheletro nella posa e inserisce le chiavi di tutte le ossa al frame."""
    k = SCALE["leg"]
    wanted = {}
    for name, val in pose.items():
        loc, rot = None, (0, 0, 0)
        if isinstance(val, dict):
            loc = val.get("loc")
            rot = val.get("rot", (0, 0, 0))
        else:
            rot = val
        for bone, share in BONE_MAP[name]:
            if name.startswith("forearm"):
                # rx è la flessione del gomito: attorno alla cerniera vera, perpendicolare al braccio a riposo
                # e alla direzione in avanti (con un asse fisso, a braccio aperto il gomito ruoterebbe su sé stesso)
                upper = arm.data.bones["upperarm_" + bone[-1]]
                hinge = V((0, -1, 0)).cross((upper.tail_local - upper.head_local).normalized()).normalized()
                q = to_quat(0, rot[1], rot[2]) @ Quaternion(hinge, math.radians(rot[0]))
            else:
                q = to_quat(*(r * share for r in rot))
            lv = None
            if name.startswith("knee"):
                ahead = arm.data.bones[bone].head_local - arm.data.bones[bone].parent.head_local
                lv = q @ ahead - ahead
            if loc is not None:
                if name.startswith("foot_ik"):
                    lv = (V(loc) - REF_ANKLE[name[-1]]) * k
                else:
                    lv = V(loc) * k
            wanted[bone] = (q, lv)
    for pb in arm.pose.bones:
        rest = arm.data.bones[pb.name].matrix_local.to_3x3()
        rest_q = rest.to_quaternion()
        q, lv = wanted.get(pb.name, (None, None))
        name = pb.name
        if q is None and any(name.startswith(f) for f in ("index", "middle", "ring", "pinky", "thumb")):
            seg = name.split("_")[1]
            ang = (THUMB_CURL if name.startswith("thumb") else FINGER_CURL).get(seg, 0)
            pb.rotation_quaternion = Euler((math.radians(ang), 0, 0)).to_quaternion()
            pb.location = V((0, 0, 0))
        else:
            g = q if q is not None else Quaternion()
            pb.rotation_quaternion = rest_q.inverted() @ g @ rest_q
            pb.location = rest.inverted() @ (lv if lv is not None else V((0, 0, 0)))
        pb.keyframe_insert("rotation_quaternion", frame=frame)
        pb.keyframe_insert("location", frame=frame)


FAKIE_SHOULDERS = 55.0  # in fakie: angolo tra spalle e fianchi visto dall'alto (gradi, a sinistra; ADR 0015: 50-60)
SPINE_TWIST = {"spine": 0.3, "chest": 0.7}  # come la torsione si distribuisce lungo la schiena


def shoulder_angle(arm, pose):
    """Angolo tra la linea delle spalle e quella dei fianchi visto dall'alto, con la schiena in questa posa (gradi)."""
    turns = {bone: to_quat(*(r * share for r in _split(val)[0])) for name, val in pose.items()
             if not name.startswith(("foot_ik", "knee", "forearm")) for bone, share in BONE_MAP[name]}

    def head(bone):
        point = bone.head_local.copy()
        parent = bone.parent
        while parent is not None:  # ogni osso sopra gira attorno al suo attacco, con gli assi del personaggio
            if parent.name in turns:
                point = parent.head_local + turns[parent.name] @ (point - parent.head_local)
            parent = parent.parent
        return point

    def heading(part):
        line = head(arm.data.bones[f"{part}_l"]) - head(arm.data.bones[f"{part}_r"])
        return math.atan2(line.y, line.x)
    return math.degrees(heading("upperarm") - heading("thigh"))


def turn_shoulders(arm, pose, angle):
    """La stessa posa con la schiena torta finché le spalle fanno `angle` gradi con i fianchi."""
    out = dict(pose)
    for _ in range(12):
        missing = angle - shoulder_angle(arm, out)
        for name, share in SPINE_TWIST.items():
            x, y, z = _split(out.get(name, (0, 0, 0)))[0]
            out[name] = (x, y, z + missing * share)
    return out


FAKIE_GAZE = (122.0, 12.0)  # in fakie, nel salto: sguardo girato a sinistra e in su (gradi), come quando scorre e frena
SOUL_GAZE = (0.0, -12.0)  # nel Soul: avanti lungo lo spigolo, un po' in basso
SOUL_FAKIE_GAZE = (122.0, -12.0)  # nel Soul in fakie: dove va, oltre la spalla dalla parte dell'ostacolo (qui a sinistra)
NECK_SHARE = 0.45  # quanta parte della rotazione fa il collo; il resto la testa


def aim_head(arm, pose, gaze):
    """La stessa posa con collo e testa girati perché il viso, dritto, guardi verso `gaze`, qualunque sia la posizione del busto."""
    turn, up = gaze
    torso = Quaternion()
    for name in ("hips", "spine", "chest"):
        for _, share in BONE_MAP[name]:
            torso = torso @ to_quat(*(r * share for r in _split(pose.get(name, (0, 0, 0)))[0]))
    whole = torso.inverted() @ to_quat(0, 0, turn) @ to_quat(-up, 0, 0)
    neck = Quaternion().slerp(whole, NECK_SHARE)
    out = dict(pose)
    for name, q in (("neck", neck), ("head", neck.inverted() @ whole)):
        out[name] = tuple(math.degrees(a) for a in q.to_euler("XYZ"))
    return out


def action_fcurves(act):
    for layer in act.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                yield from cb.fcurves


CLIPS = []


# Braccia sciolte (follow-through): ogni anello della catena arriva in ritardo rispetto a quello
# sopra, come un peso trascinato; quando il braccio cambia direzione il gomito si piega.
ARM_LAG = {"shoulder": 0.0, "upper_arm": 1.5, "forearm": 3.5, "hand": 5.5}  # frame di ritardo
ELBOW_MIN = -26.0  # il gomito non si distende mai del tutto (gradi, flessione negativa)
ELBOW_DRAG = 1.6  # gradi di flessione in più per ogni grado/frame di velocità del braccio
WRIST_DRAG = 1.2  # la mano si piega all'indietro rispetto al moto dell'avambraccio


def _split(val):
    if isinstance(val, dict):
        return tuple(val.get("rot", (0, 0, 0))), val.get("loc")
    return tuple(val), None


def _slopes(ts, vs, period):
    """Pendenze monotone (Fritsch-Carlson) nelle chiavi: il movimento le attraversa senza fermarsi e senza superarle."""
    n = len(ts)
    h = [ts[i + 1] - ts[i] for i in range(n - 1)]
    d = [(vs[i + 1] - vs[i]) / h[i] for i in range(n - 1)]
    out = []
    for i in range(n):
        if period > 0 and i in (0, n - 1):
            d0, d1, h0, h1 = d[-1], d[0], h[-1], h[0]
        elif i in (0, n - 1):
            out.append(0.0)
            continue
        else:
            d0, d1, h0, h1 = d[i - 1], d[i], h[i - 1], h[i]
        w0, w1 = 2 * h1 + h0, h1 + 2 * h0
        out.append((w0 + w1) / (w0 / d0 + w1 / d1) if d0 * d1 > 0 else 0.0)
    return out


def flowing(keys, period, step=1):
    """Le pose chiave ricampionate con curve continue anche nella velocità, invece di una sosta a ogni chiave."""
    ks = sorted(keys, key=lambda k: k[0]) + ([(period, keys[0][1])] if period > 0 else [])
    ts = [f for f, _ in ks]
    curves = {}
    for name in {n for _, p in ks for n in p}:
        values = [_split(p.get(name, (0, 0, 0))) for _, p in ks]
        place = next((loc for _, loc in values if loc is not None), None)
        parts = [[rot[i] for rot, _ in values] for i in range(3)]
        if place is not None:
            parts += [[(loc or place)[i] for _, loc in values] for i in range(3)]
        curves[name] = [(vs, _slopes(ts, vs, period)) for vs in parts]
    out = []
    for f in range(0, int(ts[-1]) + (0 if period > 0 else 1), step):
        i = next(i for i in range(len(ts) - 1) if f <= ts[i + 1])
        h = ts[i + 1] - ts[i]
        u = (f - ts[i]) / h
        pose = {}
        for name, parts in curves.items():
            v = tuple(vs[i] * (1 + 2 * u) * (1 - u) ** 2 + m[i] * h * u * (1 - u) ** 2
                      + vs[i + 1] * u * u * (3 - 2 * u) - m[i + 1] * h * u * u * (1 - u) for vs, m in parts)
            pose[name] = {"rot": v[:3], "loc": v[3:]} if len(v) > 3 else v
        out.append((f, pose))
    return out


def _sample(keys, t, period):
    """Posa al tempo t, interpolata con curve morbide fra le pose chiave (ciclica se period > 0)."""
    if period > 0:
        t %= period
        ks = list(keys) + [(period, keys[0][1])]
    else:
        t = min(max(t, keys[0][0]), keys[-1][0])
        ks = keys
    for (f0, p0), (f1, p1) in zip(ks, ks[1:]):
        if f0 <= t <= f1:
            break
    u = 0.0 if f1 == f0 else (t - f0) / (f1 - f0)
    u = u * u * (3 - 2 * u)
    out = {}
    for name in set(p0) | set(p1):
        r0, l0 = _split(p0.get(name, (0, 0, 0)))
        r1, l1 = _split(p1.get(name, (0, 0, 0)))
        rot = tuple(a + (b - a) * u for a, b in zip(r0, r1))
        loc = None
        if l0 is not None or l1 is not None:
            l0 = l0 if l0 is not None else l1
            l1 = l1 if l1 is not None else l0
            loc = tuple(a + (b - a) * u for a, b in zip(l0, l1))
        out[name] = {"rot": rot, "loc": loc} if loc is not None else rot
    return out


def follow_through(keys, period, step=2):
    """Ricampiona l'animazione ogni `step` frame applicando i ritardi della catena del braccio."""
    end = period if period > 0 else keys[-1][0]
    dense = []
    for f in range(0, int(end) + (0 if period > 0 else 1), step):
        pose = _sample(keys, f, period)
        for s in ("L", "R"):
            for part, lag in ARM_LAG.items():
                name = f"{part}.{s}"
                if lag:
                    pose[name] = _sample(keys, f - lag, period).get(name, (0, 0, 0))
            # velocità della parte alta del braccio: piega il gomito e lascia indietro la mano
            ua0 = _split(_sample(keys, f - ARM_LAG["upper_arm"] - 1, period).get(f"upper_arm.{s}", (0, 0, 0)))[0]
            ua1 = _split(_sample(keys, f - ARM_LAG["upper_arm"] + 1, period).get(f"upper_arm.{s}", (0, 0, 0)))[0]
            vel = [(b - a) / 2 for a, b in zip(ua0, ua1)]
            speed = math.sqrt(sum(v * v for v in vel))
            fx, fy, fz = _split(pose.get(f"forearm.{s}", (0, 0, 0)))[0]
            fx = min(fx - ELBOW_DRAG * speed, ELBOW_MIN)
            pose[f"forearm.{s}"] = (fx, fy, fz)
            hx, hy, hz = _split(pose.get(f"hand.{s}", (0, 0, 0)))[0]
            pose[f"hand.{s}"] = (hx - WRIST_DRAG * vel[0], hy, hz - WRIST_DRAG * vel[2])
        dense.append((f, pose))
    return dense


def make_action(arm, name, keys, period=0, flow=False, shoulders=None, gaze=None):
    """keys: lista di (frame, posa). Con period > 0 è un ciclo: al frame period torna la prima posa.

    flow: il movimento attraversa le pose chiave senza fermarsi (flowing); è il modo delle animazioni rifinite.
    shoulders: angolo delle spalle rispetto ai fianchi, tenuto per tutta l'animazione (turn_shoulders).
    gaze: dove guarda, tenuto per tutta l'animazione (aim_head).
    """
    loop = period > 0
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    arm.animation_data.action = act
    if flow:
        keys = flowing(keys, period)
    keys = follow_through(keys, period, step=1 if flow else 2)
    if shoulders is not None:
        keys = [(f, turn_shoulders(arm, pose, shoulders)) for f, pose in keys]
    if gaze is not None:
        keys = [(f, aim_head(arm, pose, gaze)) for f, pose in keys]
    if loop:
        keys = list(keys) + [(period, keys[0][1])]
    for frame, pose in keys:
        apply_pose(arm, pose, frame)
    end = max(f for f, _ in keys)
    for fc in action_fcurves(act):
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
        if loop:
            fc.modifiers.new("CYCLES")
        fc.update()
    act.use_frame_range = True
    act.frame_start = 0
    act.frame_end = end
    act.use_cyclic = loop
    track = arm.animation_data.nla_tracks.new()
    track.name = name
    track.strips.new(name, 0, act)
    track.mute = True
    arm.animation_data.action = None
    CLIPS.append(name)
    print(f"[nico] animazione {name}: {end} frame{' in ciclo' if loop else ''}")


def build_animations(arm):
    arm.animation_data_create()
    # --- posa di base: ginocchia morbide, sinistro avanti
    base = merge({
        "hips": {"loc": (0, 0.0, -0.06)},
        "spine": (6, 0, 0), "chest": (4, 0, 0), "neck": (-4, 0, 0), "head": (-5, 0, 0),
        "upper_arm.L": (-6, 34, 0), "upper_arm.R": (-6, -34, 0),
        "forearm.L": (-22, 0, 0), "forearm.R": (-22, 0, 0),
        "hand.L": (0, 0, 8), "hand.R": (0, 0, -8),
    }, feet(0.12, -0.05, -0.12, 0.05, 10, -14))

    # Riferimento: gara di park di un professionista (World Skate 2025). Il busto non sta mai fermo:
    # le spalle ruotano con le braccia, la testa compensa e resta puntata dove si va.

    def torso(twist, pitch=0.0, side=0.0):
        """Torsione del busto (gradi, + verso sinistra) con la testa che la compensa."""
        return {"spine": (pitch * 0.6, side * 0.5, twist * 0.4), "chest": (pitch * 0.4, side * 0.5, twist * 0.6),
                "neck": (0, 0, -twist * 0.45), "head": (0, 0, -twist * 0.4)}

    def add(*poses):
        """Somma le rotazioni ossa per ossa (le posizioni dell'ultima posa che le ha)."""
        out = {}
        for p in poses:
            for k, v in p.items():
                if k not in out:
                    out[k] = v
                    continue
                a0, b0 = out[k], v
                ra = a0["rot"] if isinstance(a0, dict) else a0
                rb = b0["rot"] if isinstance(b0, dict) else b0
                rot = tuple(x + y for x, y in zip(ra or (0, 0, 0), rb or (0, 0, 0)))
                loc = (b0.get("loc") if isinstance(b0, dict) else None) or (a0.get("loc") if isinstance(a0, dict) else None)
                out[k] = {"rot": rot, "loc": loc} if loc else rot
        return out

    # idle_pose: base delle varianti da fermo del catalogo
    def idle_pose(breath, sway, look, arm):
        return add(merge(base, {
            "hips": {"loc": (0.03 * sway, 0.005 * arm, -0.06 - 0.01 * breath - 0.012 * abs(sway)), "rot": (0, -3 * sway, 4 * look)},
            "spine": (6 + 1.5 * breath, 2 * sway, 0), "chest": (4 - 2 * breath, 1.5 * sway, 0),
            "neck": (-4, 0, 0), "head": (-5 + 3 * breath, -2 * sway, 0),
            "shoulder.L": (0, 3 * breath, 0), "shoulder.R": (0, -3 * breath, 0),
            "upper_arm.L": (-6 + 7 * arm, 33 - 2 * breath - 3 * sway, 0), "upper_arm.R": (-6 - 7 * arm, -33 + 2 * breath - 3 * sway, 0),
            "forearm.L": (-24 - 8 * max(arm, 0), 0, 0), "forearm.R": (-24 - 8 * max(-arm, 0), 0, 0),
        }), torso(18 * look))

    # idle: due respiri mentre il peso passa piano da un pattino all'altro. Onde pure: niente soste né scatti.
    def resting(phase):
        a = 2 * math.pi * phase
        breath, sway, late = math.sin(2 * a), math.sin(a), math.sin(a - 0.7)  # la testa e le braccia arrivano dopo
        return merge(base, {
            "hips": {"loc": (0.022 * sway, 0.004 * math.cos(a), -0.062 - 0.003 * breath - 0.005 * sway * sway), "rot": (2, -2.2 * sway, 1.5 * late)},
            "spine": (5 - 0.6 * breath, 1.4 * sway, 0), "chest": (4 - 1.8 * breath, 1.0 * sway, -1.0 * late),
            "neck": (-4 + 0.8 * breath, -0.4 * late, 0), "head": (-6 + 1.2 * breath, -0.6 * late, 2.5 * late),
            "shoulder.L": (0, -1.8 * breath, 0), "shoulder.R": (0, 1.8 * breath, 0),
            "upper_arm.L": (-5 + 1.2 * late, 33 - 1.0 * breath, 0), "upper_arm.R": (-5 - 1.2 * late, -33 + 1.0 * breath, 0),
            "forearm.L": (-27 - 1.5 * breath, 0, 0), "forearm.R": (-27 - 1.5 * breath, 0, 0),
        })
    make_action(arm, "idle", [(f, resting(f / 210)) for f in range(0, 210, 5)], 210, flow=True)

    # glide: scorre basso e sciolto, braccia un po' avanti e larghe che si aggiustano di continuo
    def glide_pose(b, look=0.0, a=0.0):
        return add(merge(base, {
            "hips": {"loc": (0.012 * b, 0.015, -0.14 - 0.012 * abs(b)), "rot": (14, -2 * b, 3 * b)},
            "spine": (14, 0, 0), "chest": (6, 0, 0), "neck": (-10, 0, 0), "head": (-12, 0, 0),
            "shoulder.L": (0, 0, -4 * a), "shoulder.R": (0, 0, -4 * a),
            "upper_arm.L": (-24 - 8 * a, 20 + 4 * b, -6), "upper_arm.R": (-22 + 8 * a, -20 + 4 * b, 6),
            "forearm.L": (-42 - 10 * a, 0, 0), "forearm.R": (-40 + 10 * a, 0, 0),
            "hand.L": (0, 0, 12), "hand.R": (0, 0, -12),
        }, feet(0.115, -0.11, -0.115, 0.10, 8, -12)), torso(8 * a + 14 * look, 0, -3 * b))

    # glide_fakie: va all'indietro guardando oltre la spalla sinistra
    look_back = {"chest": (2, 0, 22), "neck": (-6, 0, 30), "head": (-8, 4, 40)}

    def glide_fakie_pose(b):
        return merge(glide_pose(b, 0, 0.5 * b), look_back, {"spine": (10, 0, 8)}, feet(0.115, -0.08, -0.115, 0.08, 8, -12))
    make_action(arm, "glide_fakie", [(0, glide_fakie_pose(0)), (30, glide_fakie_pose(1)), (60, glide_fakie_pose(0)),
                                     (90, glide_fakie_pose(-1))], 120, shoulders=FAKIE_SHOULDERS)

    # push: spinta del destro (0-20) e del sinistro (20-40, specchiata). Il pattino che spinge parte da sotto il
    # corpo, va in fuori e indietro restando a terra, si stacca e rientra da dietro fin dove porterà il peso;
    # l'altro resta fermo. Il bacino sta sopra il pattino d'appoggio. Le braccia vanno al contrario delle gambe:
    # dal lato che spinge il braccio viene avanti, e le spalle girano con lui.
    support = {"loc": (0.090, -0.03, 0.17), "rot": (0, 0, 4)}

    def push_half():
        def key(foot, x, z, swing, lean=0.0, knee=0.0):
            """swing: 0 braccia pari, 1 braccio destro tutto avanti e sinistro tutto indietro.
            knee: quanto il ginocchio che spinge punta meno in fuori del pattino (gradi)."""
            return {
                "hips": {"loc": (x, 0.045, z), "rot": (16 + lean, -3 * swing, -4 * swing)},
                "spine": (13 + lean, 2 * swing, 6 * swing), "chest": (7, 1 * swing, 8 * swing),
                "neck": (-12, 0, -5 * swing), "head": (-14 - lean, 0, -5 * swing),
                "shoulder.L": (0, 0, 4 * swing), "shoulder.R": (0, 0, 4 * swing),
                "upper_arm.L": (-14 + 34 * swing, 24, -4), "upper_arm.R": (-14 - 30 * swing, -24, 4 + 8 * swing),
                "forearm.L": (-42 + 12 * swing, 0, 0), "forearm.R": (-42 - 18 * swing, 0, 0),
                "hand.L": (0, 0, 10), "hand.R": (0, 0, -10),
                "foot_ik.L": support, "foot_ik.R": foot, "knee.R": (0, 0, knee),
            }

        def foot(x, y, z, pitch, roll, yaw):
            return {"loc": (x, y, z), "rot": (pitch, roll, yaw)}
        return [
            (0, key(foot(-0.090, -0.03, 0.17, 0, 0, -4), 0.0, -0.140, 0.0)),
            (4, key(foot(-0.120, 0.02, 0.17, 0, 5, -14), 0.034, -0.146, 0.45, 1, 7)),
            (8, key(foot(-0.220, 0.15, 0.17, 0, 11, -25), 0.056, -0.128, 0.90, 2, 16)),
            (11, key(foot(-0.280, 0.250, 0.182, -7, 14, -29), 0.060, -0.112, 1.0, 2, 20)),
            (14, key(foot(-0.215, 0.215, 0.235, -4, 5, -20), 0.054, -0.118, 0.72, 1, 15)),
            (17, key(foot(-0.118, 0.030, 0.205, 0, 0, -8), 0.030, -0.132, 0.32, 0, 5)),
            (19, key(foot(-0.093, -0.024, 0.174, 0, 0, -5), 0.010, -0.139, 0.10)),
        ]

    half = push_half()
    keys = half + [(f + 20, mirror_pose(p)) for f, p in half]
    make_action(arm, "push", keys, 40, flow=True)

    # push_fakie: spinte a C all'indietro (destro 0-22, sinistro 22-44). Tutti e due i pattini restano a terra: quello che
    # spinge apre il tallone, va in fuori e in avanti, poi rientra a punta aperta; l'altro porta il peso. Lo sguardo resta
    # oltre la spalla sinistra; il braccio sinistro, dietro, e il destro, davanti, bilanciano.
    fakie_support = {"loc": (0.095, 0.0, 0.17), "rot": (0, 0, 3)}

    def fakie_half(side=1):
        """side: 1 spinge il destro, -1 il sinistro (le gambe si specchiano, busto e braccia no)."""
        def key(x, y, roll, yaw, hx, hz, push, knee=0.0):
            legs = {"hips": {"loc": (hx, 0.01, hz), "rot": (10, -2.5 * push, 0)},
                    "foot_ik.L": fakie_support, "foot_ik.R": {"loc": (x, y, 0.17), "rot": (0, roll, yaw)}, "knee.R": (0, 0, knee)}
            p = side * push
            return merge(legs if side > 0 else mirror_pose(legs), look_back, {
                "spine": (11 + push, 1.5 * p, 8),
                "upper_arm.L": (4 + 7 * p, 18 - 3 * push, 6), "forearm.L": (-36 - 5 * p, 0, 0),
                "upper_arm.R": (-32 - 8 * p, -20 + 3 * push, 6), "forearm.R": (-40 + 5 * p, 0, 0),
                "hand.L": (0, 0, 10), "hand.R": (0, 0, -10),
            })
        return [
            (0, key(-0.095, 0.0, 0, -3, 0.0, -0.135, 0.0)),
            (4, key(-0.140, -0.010, 5, 14, 0.030, -0.138, 0.5, -12)),
            (8, key(-0.235, -0.080, 11, 22, 0.050, -0.124, 1.0, -22)),
            (12, key(-0.270, -0.170, 11, 4, 0.052, -0.118, 1.0, -8)),
            (16, key(-0.195, -0.150, 5, -16, 0.040, -0.126, 0.6, 9)),
            (20, key(-0.108, -0.030, 0, -9, 0.012, -0.134, 0.12, 4)),
        ]

    keys = fakie_half() + [(f + 22, p) for f, p in fakie_half(-1)]
    make_action(arm, "push_fakie", keys, 44, flow=True, shoulders=FAKIE_SHOULDERS)

    # brake: frenata a T. Il sinistro porta il peso; il destro, di traverso dietro il suo tallone, è trascinato sulle ruote
    # con la gamba quasi distesa. Il gambale si inclina verso il corpo e il ginocchio punta tra il pattino e la marcia.
    def brake_pose(j):
        return {
            "hips": {"loc": (0.050 + 0.003 * j, 0.035, -0.120 - 0.004 * j), "rot": (5, 1.0 * j, -20)},
            "spine": (5, 0, 7), "chest": (3, -0.6 * j, 8), "neck": (-4, 0, 2), "head": (-7, 0, 3),
            "upper_arm.L": (-34, 12 + 2 * j, -8), "upper_arm.R": (-14, -16 + 2 * j, 8),
            "forearm.L": (-36, 0, 0), "forearm.R": (-32, 0, 0),
            "hand.L": (0, 0, 10), "hand.R": (0, 0, -10),
            "foot_ik.L": {"loc": (0.075, -0.07, 0.17), "rot": (0, 0, 3)},
            "foot_ik.R": {"loc": (0.020, 0.315, 0.1638), "rot": (0, 18, -84)}, "knee.R": (0, 0, 38),
        }
    make_action(arm, "brake", [(0, brake_pose(0)), (10, brake_pose(1)), (20, brake_pose(0)), (30, brake_pose(-1))], 40, flow=True)

    # brake_fakie: la stessa T all'indietro. Il sinistro porta il peso, il destro è trascinato di traverso davanti alla sua
    # punta, girato a sinistra: l'interno del pattino guarda il corpo, l'esterno guarda fuori. Il bacino si apre dallo stesso
    # lato, quindi collo e testa girano meno per guardare oltre la spalla sinistra
    def brake_fakie_pose(j):
        return merge({
            "hips": {"loc": (0.050 + 0.003 * j, 0.0, -0.120 - 0.004 * j), "rot": (2, 1.0 * j, 22)},
            "spine": (8, -0.6 * j, 6), "upper_arm.L": (-4, 14 + 2 * j, 2), "upper_arm.R": (-34, -20 + 2 * j, 6),
            "forearm.L": (-34, 0, 0), "forearm.R": (-40, 0, 0), "hand.L": (0, 0, 10), "hand.R": (0, 0, -10),
        }, look_back, {
            "neck": (-6, 0, 22), "head": (-8, 4, 28),
            "foot_ik.L": {"loc": (0.080, 0.075, 0.17), "rot": (0, 0, 3)},
            "foot_ik.R": {"loc": (0.000, -0.335, 0.1622), "rot": (0, 20, 90)}, "knee.R": (0, 0, -46),
        })
    make_action(arm, "brake_fakie", [(0, brake_fakie_pose(0)), (10, brake_fakie_pose(1)), (20, brake_fakie_pose(0)),
                                     (30, brake_fakie_pose(-1))], 40, flow=True, shoulders=FAKIE_SHOULDERS)

    # crouch: carica del salto. Accosciato a fondo, busto avanti, braccia basse davanti che caricano
    def crouch_pose(c):
        return merge({
            "hips": {"loc": (0, 0.07, -0.34 - 0.01 * c), "rot": (20, 0, 0)},
            "spine": (30, 0, 0), "chest": (14, 0, 0), "neck": (-22, 0, 0), "head": (-24, 0, 0),
            "shoulder.L": (0, 0, -8), "shoulder.R": (0, 0, 8),
            "upper_arm.L": (-34 + 22 * c, 22, -10), "upper_arm.R": (-34 + 22 * c, -22, 10),
            "forearm.L": (-40 + 10 * c, 0, 0), "forearm.R": (-40 + 10 * c, 0, 0),
            "hand.L": (0, 0, 14), "hand.R": (0, 0, -14),
        }, feet(0.13, -0.02, -0.13, 0.02, 6, -6))
    crouch = crouch_pose(0)

    # air: ginocchia raccolte, braccia larghe all'altezza delle spalle, una più alta, che correggono l'equilibrio
    def air_pose(b):
        return add({
            "hips": {"loc": (0, 0.0, -0.05 + 0.01 * b), "rot": (8, 2 * b, 0)},
            "spine": (16, 0, 0), "chest": (6, 0, 0), "neck": (-12, 0, 0), "head": (-16, 0, 0),
            "shoulder.L": (0, -6, 0), "shoulder.R": (0, 4, 0),
            "upper_arm.L": (-18 + 6 * b, -26 - 8 * b, -8), "upper_arm.R": (-8 - 6 * b, 12 - 8 * b, 8),
            "forearm.L": (-48, 0, 0), "forearm.R": (-55, 0, 0),
            "hand.L": (0, 0, 10), "hand.R": (0, 0, -10),
        }, feet(0.13, -0.03, -0.13, 0.03, 6, -6, lz=0.44 + 0.02 * b, rz=0.42 + 0.02 * b,
                lrot=(-10, 0, 6), rrot=(-10, 0, -6)), torso(6 * b, 0, 4 * b))
    make_action(arm, "air", [(0, air_pose(0)), (20, air_pose(1)), (40, air_pose(0)), (60, air_pose(-1))], 80, flow=True)

    # land: impatto assorbito con le gambe, braccia buttate avanti e in fuori, poi si rialza
    land0 = merge(air_pose(0), feet(0.13, -0.05, -0.13, 0.05, 8, -10), {"hips": {"loc": (0, 0, -0.1), "rot": (12, 0, 0)}})
    land1 = merge(crouch, {"hips": {"loc": (0, 0.03, -0.37), "rot": (16, 0, 0)}, "spine": (26, 0, 0), "head": (-28, 0, 0),
                           "upper_arm.L": (-48, 8, -12), "upper_arm.R": (-44, -6, 12), "forearm.L": (-46, 0, 0),
                           "forearm.R": (-50, 0, 0)}, feet(0.13, -0.06, -0.13, 0.06, 8, -10))
    land2 = merge(crouch, {"hips": {"loc": (0, 0.02, -0.21), "rot": (14, 0, 0)}, "spine": (16, 0, 0), "head": (-16, 0, 0),
                           "upper_arm.L": (-28, 20, -6), "upper_arm.R": (-24, -18, 6), "forearm.L": (-44, 0, 0),
                           "forearm.R": (-42, 0, 0)}, feet(0.12, -0.08, -0.12, 0.08, 8, -12))

    # soul (riferimento: Book of Grinds, "Soul"). Si scivola in avanti (-Y) con l'ostacolo a destra; l'origine è sullo spigolo.
    # Il destro, dietro, porta il peso: piatto lungo lo spigolo, appoggiato sulla soul plate esterna, con il telaio che scende
    # fuori. Il sinistro, davanti, è di traverso con lo spigolo nell'H-block: punta alta sopra l'ostacolo, tallone basso fuori,
    # e tanto più inclinato all'indietro quanto più la gamba è distesa. Anche e busto girano verso l'ostacolo; lo sguardo va
    # avanti lungo lo spigolo. I pattini non si muovono mai: respirano solo gambe, busto e braccia.
    from pattino_aggressive import CONTACTS  # qui e non in cima: quel modulo, tramite crea_nico, importa questo
    soul_feet = merge(planted(arm, "R", (0, 0, 0), CONTACTS["soul"], (0, 0.06, 0)),
                      planted(arm, "L", (-18, -40, -90), CONTACTS["groove"], (0, -0.57, 0)))

    def soul_pose(b, late=0.0):
        """b: il corpo che molleggia e si aggiusta, da -1 a 1; late: le braccia, in ritardo."""
        return merge({
            "hips": {"loc": (0.070 + 0.006 * b, 0.10, -0.41 - 0.008 * b), "rot": (0, 2 * b, -36)},
            "spine": (18 + b, -1.5 * b, 0), "chest": (12, -1.5 * b, 3), "neck": (-6, 0, 0), "head": (-10, 0, 0),
            "shoulder.L": (0, 0, -6), "shoulder.R": (0, 0, 6),
            "upper_arm.L": (-62 + 4 * late, 4 - 5 * late, -10), "upper_arm.R": (-58 - 4 * late, -10 - 5 * late, 14),
            "forearm.L": (-34, 0, 0), "forearm.R": (-40 + 4 * late, 0, 0),
            "hand.L": (0, 0, 10), "hand.R": (0, 0, -10), "knee.L": (0, 0, 45), "knee.R": (0, 0, 0),
        }, soul_feet)
    soul_keys = [(f, soul_pose(math.sin(math.pi * f / 40), math.sin(math.pi * f / 40 - 0.8))) for f in range(0, 80, 5)]
    make_action(arm, "soul", soul_keys, 80, flow=True, gaze=SOUL_GAZE)
    # con l'ostacolo a sinistra il telaio del destro ci entrerebbe: lo stesso Soul allo specchio, sul pattino sinistro
    soul_mirror_keys = [(f, mirror_pose(p)) for f, p in soul_keys]
    make_action(arm, "soul_mirror", soul_mirror_keys, 80, flow=True, gaze=SOUL_GAZE)
    # in fakie i pattini sono gli stessi e si scivola verso +Y: il corpo non gira, e il busto si apre verso l'ostacolo,
    # dove anche e spalle sono già girate, finché lo sguardo arriva dove si va
    turn, up = SOUL_FAKIE_GAZE
    make_action(arm, "soul_fakie", soul_keys, 80, flow=True, shoulders=-FAKIE_SHOULDERS, gaze=(-turn, up))
    make_action(arm, "soul_mirror_fakie", soul_mirror_keys, 80, flow=True, shoulders=FAKIE_SHOULDERS, gaze=(turn, up))

    # bail: in avanti sulle ginocchia, mani a terra (resta nella posa finale)
    b0 = merge(base, {"hips": {"loc": (0, 0, -0.12)}, "spine": (20, 0, 0)})
    b1 = merge({
        "hips": {"loc": (0, -0.1, -0.36)}, "spine": (34, 0, 0), "chest": (10, 0, 0), "neck": (-20, 0, 0), "head": (-20, 0, 0),
        "upper_arm.L": (-60, 10, 0), "upper_arm.R": (-60, -10, 0), "forearm.L": (-20, 0, 0), "forearm.R": (-20, 0, 0),
    }, feet(0.13, 0.05, -0.13, 0.05, 6, -6, lrot=(30, 0, 6), rrot=(30, 0, -6), lz=0.2, rz=0.2))
    b2 = merge({
        "hips": {"loc": (0, -0.12, -0.58)}, "spine": (40, 0, 0), "chest": (14, 0, 0), "neck": (-26, 0, 0), "head": (-24, 0, 0),
        "upper_arm.L": (-62, 16, 0), "upper_arm.R": (-62, -16, 0), "forearm.L": (-8, 0, 0), "forearm.R": (-8, 0, 0),
        "hand.L": (40, 0, 0), "hand.R": (40, 0, 0),
    }, feet(0.15, 0.30, -0.15, 0.30, 4, -4, lrot=(70, 0, 4), rrot=(70, 0, -4), lz=0.12, rz=0.12))
    b3 = merge(b2, {"hips": {"loc": (0, -0.16, -0.61)}, "spine": (46, 0, 0), "head": (-30, 0, 0)})

    # il resto del catalogo (ADR 0012) usa le pose qui sopra
    import nico_catalogo
    nico_catalogo.build(arm, dict(locals()))
