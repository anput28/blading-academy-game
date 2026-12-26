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


def mirror_pose(pose, keep=()):
    """Specchia sinistra/destra; le ossa in keep restano come sono (es. testa girata sempre a sinistra)."""
    out = {}
    for name, val in pose.items():
        if name in keep:
            out[name] = val
            continue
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


def make_action(arm, name, keys, period=0):
    """keys: lista di (frame, posa). Con period > 0 è un ciclo: al frame period torna la prima posa."""
    loop = period > 0
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    arm.animation_data.action = act
    keys = follow_through(keys, period)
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

    # idle: peso che passa da un pattino all'altro, braccia che seguono, sguardo che si guarda intorno
    def idle_pose(breath, sway, look, arm):
        return add(merge(base, {
            "hips": {"loc": (0.03 * sway, 0.005 * arm, -0.06 - 0.01 * breath - 0.012 * abs(sway)), "rot": (0, -3 * sway, 4 * look)},
            "spine": (6 + 1.5 * breath, 2 * sway, 0), "chest": (4 - 2 * breath, 1.5 * sway, 0),
            "neck": (-4, 0, 0), "head": (-5 + 3 * breath, -2 * sway, 0),
            "shoulder.L": (0, 3 * breath, 0), "shoulder.R": (0, -3 * breath, 0),
            "upper_arm.L": (-6 + 7 * arm, 33 - 2 * breath - 3 * sway, 0), "upper_arm.R": (-6 - 7 * arm, -33 + 2 * breath - 3 * sway, 0),
            "forearm.L": (-24 - 8 * max(arm, 0), 0, 0), "forearm.R": (-24 - 8 * max(-arm, 0), 0, 0),
        }), torso(18 * look))
    make_action(arm, "idle", [(0, idle_pose(0, 0, 0, 0)), (30, idle_pose(1, 1, 0.4, 0.6)), (60, idle_pose(0, 0.6, 1, 0.2)),
                              (95, idle_pose(1, -1, 0.1, -0.7)), (130, idle_pose(0, -0.7, -0.9, -0.2)),
                              (155, idle_pose(1, -0.2, -0.3, 0.3))], 180)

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
    look_back = {"chest": (2, 0, 22), "neck": (-6, 0, 22), "head": (-8, 4, 30)}

    def glide_fakie_pose(b):
        return merge(glide_pose(b, 0, 0.5 * b), look_back, {"spine": (10, 0, 8)}, feet(0.115, -0.08, -0.115, 0.08, 8, -12))
    make_action(arm, "glide_fakie", [(0, glide_fakie_pose(0)), (30, glide_fakie_pose(1)), (60, glide_fakie_pose(0)),
                                     (90, glide_fakie_pose(-1))], 120)

    # push: spinta del destro (0-20) e del sinistro (20-40, specchiata). Come nel pattinaggio di velocità
    # il braccio dal lato della gamba che spinge va fuori e indietro, l'altro attraversa davanti al petto;
    # le spalle ruotano con le braccia, la testa resta avanti.
    def push_half():
        sup = {"loc": (0.10, -0.03, 0.17), "rot": (0, 0, 4)}

        def key(hx, hz, roll, yaw, twist, arm_l, fore_l, arm_r, fore_r, prot, foot_r):
            # il gomito del braccio che attraversa si chiude verso il centro del corpo (rotazione attorno a Z)
            return add({
                "hips": {"loc": (hx, 0.04, hz), "rot": (22, roll, yaw)},
                "spine": (20, 0, 0), "chest": (10, 0, 0), "neck": (-16, 0, 0), "head": (-18, 0, 0),
                "shoulder.L": (0, 0, -8 * prot), "shoulder.R": (0, 0, -6 * prot),
                "upper_arm.L": arm_l, "upper_arm.R": arm_r,
                "forearm.L": (fore_l, 0, -50 * prot), "forearm.R": (fore_r, 0, 0),
                "hand.L": (0, 0, 12), "hand.R": (0, 0, -12),
                "foot_ik.L": sup, "foot_ik.R": foot_r,
            }, torso(twist, 0, 3 * roll))
        k0 = key(0.03, -0.19, -1, 3, -4, (-24, 30, -10), -46, (10, -24, 0), -26, 0.3,
                 {"loc": (-0.13, 0.03, 0.17), "rot": (0, 8, -22)})
        k1 = key(0.055, -0.215, -3, 8, -12, (-36, 30, -22), -64, (30, 10, 0), -30, 0.8,
                 {"loc": (-0.215, 0.16, 0.17), "rot": (0, 11, -28)})
        k2 = key(0.06, -0.22, -4, 10, -18, (-40, 28, -26), -72, (40, 16, 2), -26, 1.0,
                 {"loc": (-0.27, 0.25, 0.18), "rot": (-10, 12, -31)})
        k3 = key(0.04, -0.20, -2, 5, -8, (-28, 30, -14), -56, (18, -8, 0), -34, 0.5,
                 {"loc": (-0.20, 0.17, 0.26), "rot": (-6, 0, -18)})
        k4 = key(0.0, -0.18, 0, 0, 2, (-10, 32, 0), -36, (-12, -30, 6), -38, 0.0,
                 {"loc": (-0.13, 0.04, 0.21), "rot": (0, 0, -8)})
        return [(0, k0), (6, k1), (9, k2), (14, k3), (18, k4)]

    half = push_half()
    keys = half + [(f + 20, mirror_pose(p)) for f, p in half]
    make_action(arm, "push", keys, 40)

    # push_fakie: spinte a C all'indietro, testa sempre oltre la spalla sinistra, braccia che bilanciano
    def fakie_half():
        torso_b = merge(look_back, {"spine": (12, 0, 8)})
        k0 = merge(torso_b, {"hips": {"loc": (0.03, 0, -0.16), "rot": (8, 0, 0)}, "upper_arm.L": (-14, 22, -4),
                             "upper_arm.R": (-10, -26, 4), "forearm.L": (-36, 0, 0), "forearm.R": (-32, 0, 0)},
                   feet(0.10, 0.02, -0.12, -0.02, 4, -4))
        k1 = merge(torso_b, {"hips": {"loc": (0.06, 0.0, -0.20), "rot": (8, -3, 0)}, "upper_arm.L": (-30, 12, -16),
                             "upper_arm.R": (12, 4, 0), "forearm.L": (-56, 0, 0), "forearm.R": (-18, 0, 0)},
                   feet(0.10, 0.02, -0.30, -0.16, 4, 28, rz=0.17, rrot=(0, -12, 28)))
        k2 = merge(torso_b, {"hips": {"loc": (0.05, 0.0, -0.19), "rot": (8, -2, 0)}, "upper_arm.L": (-24, 16, -10),
                             "upper_arm.R": (4, -6, 0), "forearm.L": (-48, 0, 0), "forearm.R": (-24, 0, 0)},
                   feet(0.10, 0.02, -0.24, 0.02, 4, 10, rz=0.22, rrot=(0, -6, 10)))
        k3 = merge(torso_b, {"hips": {"loc": (0.0, 0, -0.17), "rot": (8, 0, 0)}, "upper_arm.L": (-10, 24, -2),
                             "upper_arm.R": (-12, -26, 4), "forearm.L": (-34, 0, 0), "forearm.R": (-34, 0, 0)},
                   feet(0.10, 0.02, -0.12, 0.0, 4, -4, rz=0.19))
        return [(0, k0), (7, k1), (13, k2), (18, k3)]

    half = fakie_half()
    keep = ("chest", "neck", "head", "spine")
    keys = half + [(f + 20, mirror_pose(p, keep)) for f, p in half]
    make_action(arm, "push_fakie", keys, 40)

    # brake: frenata a T, destro trascinato di traverso; busto dritto, braccia larghe che bilanciano
    def brake_pose(j):
        return add({
            "hips": {"loc": (0.03, 0.05, -0.17 - 0.008 * j), "rot": (4, 2 * j, -10)},
            "spine": (2, 0, 4), "chest": (-2, 0, 6), "neck": (0, 0, -4), "head": (-4, 0, -6),
            "upper_arm.L": (-26, 8 + 5 * j, -8), "upper_arm.R": (-16, -4 - 5 * j, 8),
            "forearm.L": (-34, 0, 0), "forearm.R": (-28, 0, 0),
            "hand.L": (0, 0, 10), "hand.R": (0, 0, -10),
        }, feet(0.07, -0.08, -0.02, 0.26, 4, -84, rz=0.17, rrot=(0, -8, -84)), torso(4 * j, 0, -2 * j))
    make_action(arm, "brake", [(0, brake_pose(0)), (5, brake_pose(1)), (10, brake_pose(-0.6)), (15, brake_pose(0.8))], 20)

    # brake_fakie: all'indietro, il destro trascinato davanti, sguardo oltre la spalla
    def brake_fakie_pose(j):
        return merge({
            "hips": {"loc": (0.03, -0.05, -0.16 - 0.008 * j), "rot": (0, 0, 8)},
            "spine": (10, 0, 6), "upper_arm.L": (-16, 4 + 5 * j, -6), "upper_arm.R": (-30, -2 - 5 * j, 6),
            "forearm.L": (-30, 0, 0), "forearm.R": (-38, 0, 0),
        }, look_back, feet(0.07, 0.08, -0.02, -0.27, 4, -84, rz=0.17, rrot=(0, -8, -84)))
    make_action(arm, "brake_fakie", [(0, brake_fakie_pose(0)), (5, brake_fakie_pose(1)), (10, brake_fakie_pose(-0.5)),
                                     (15, brake_fakie_pose(0.8))], 20)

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
    make_action(arm, "air", [(0, air_pose(0)), (20, air_pose(1)), (40, air_pose(0)), (60, air_pose(-1))], 80)

    # land: impatto assorbito con le gambe, braccia buttate avanti e in fuori, poi si rialza
    land0 = merge(air_pose(0), feet(0.13, -0.05, -0.13, 0.05, 8, -10), {"hips": {"loc": (0, 0, -0.1), "rot": (12, 0, 0)}})
    land1 = merge(crouch, {"hips": {"loc": (0, 0.03, -0.37), "rot": (16, 0, 0)}, "spine": (26, 0, 0), "head": (-28, 0, 0),
                           "upper_arm.L": (-48, 8, -12), "upper_arm.R": (-44, -6, 12), "forearm.L": (-46, 0, 0),
                           "forearm.R": (-50, 0, 0)}, feet(0.13, -0.06, -0.13, 0.06, 8, -10))
    land2 = merge(crouch, {"hips": {"loc": (0, 0.02, -0.21), "rot": (14, 0, 0)}, "spine": (16, 0, 0), "head": (-16, 0, 0),
                           "upper_arm.L": (-28, 20, -6), "upper_arm.R": (-24, -18, 6), "forearm.L": (-44, 0, 0),
                           "forearm.R": (-42, 0, 0)}, feet(0.12, -0.08, -0.12, 0.08, 8, -12))

    # soul (riferimento: Book of Grinds, "Soul"). Si scivola verso la sinistra del personaggio (+X).
    # Il destro (dietro) è bloccato sulla soul plate, lungo il rail, sotto il corpo, in squat profondo;
    # tutti e due i pattini puntano verso la marcia (il ginocchio dietro si piega in avanti);
    # il sinistro (davanti) è teso in avanti lungo il rail nella direzione di marcia, di taglio
    # nell'H-block e inclinato. Anche e busto sono girati verso dove si va; le braccia puntano avanti,
    # nella direzione del grind, e la testa guarda lungo il rail.
    def soul_pose(b):
        return add({
            "hips": {"loc": (0.02 + 0.006 * b, 0.0, -0.34 + 0.008 * b), "rot": (10, 4 + 2 * b, 52)},
            "spine": (12, 0, 14), "chest": (6, 0, 14), "neck": (-8, 0, 6), "head": (-14, 0, 8),
            "shoulder.L": (0, 0, -6), "shoulder.R": (0, 0, 6),
            "upper_arm.L": (-62 + 4 * b, 4 - 6 * b, -10), "upper_arm.R": (-58 - 4 * b, -10 + 6 * b, 14),
            "forearm.L": (-34, 0, 0), "forearm.R": (-40 + 6 * b, 0, 0),
            "hand.L": (0, 0, 10), "hand.R": (0, 0, -10),
        }, feet(0.46, 0.02, -0.04, 0.02, 0, 90, lz=0.17, rz=0.19, lrot=(0, -22, 4), rrot=(0, -26, 92)),
            torso(4 * b, 0, -2 * b))
    make_action(arm, "soul", [(0, soul_pose(0)), (20, soul_pose(1)), (40, soul_pose(0)), (60, soul_pose(-1))], 80)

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
