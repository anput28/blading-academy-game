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


def make_action(arm, name, keys, period=0):
    """keys: lista di (frame, posa). Con period > 0 è un ciclo: al frame period torna la prima posa."""
    loop = period > 0
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    arm.animation_data.action = act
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

    # idle: respiro, peso che si sposta, sguardo intorno
    def idle_pose(breath, sway, look):
        return merge(base, {
            "hips": {"loc": (0.012 * sway, 0, -0.06 - 0.006 * breath), "rot": (0, 0, 0, )},
            "spine": (6 + 1.5 * breath, 0, -1.5 * sway), "chest": (4 - 2 * breath, 0, 0),
            "neck": (-4, 0, 6 * look), "head": (-5 + 2 * breath, 2 * sway, 10 * look),
            "upper_arm.L": (-6 - 2 * breath, 34 - 1.5 * breath, 0), "upper_arm.R": (-6 - 2 * breath, -34 + 1.5 * breath, 0),
        })
    make_action(arm, "idle", [(0, idle_pose(0, 0, 0)), (30, idle_pose(1, 1, 0.3)), (60, idle_pose(0, 0.2, 1)),
                              (90, idle_pose(1, -1, 0.2)), (120, idle_pose(0, -0.5, -0.7)), (150, idle_pose(1, 0, -0.2))], 180)

    # glide: scorre senza spingere, più basso e raccolto
    def glide_pose(b, look=0.0):
        return merge(base, {
            "hips": {"loc": (0.008 * b, 0.01, -0.12 - 0.012 * abs(b)), "rot": (10, 0, 2 * b)},
            "spine": (14, 0, -2 * b), "chest": (6, 0, 0), "neck": (-8, 0, 0), "head": (-12, 0, 4 * look),
            "upper_arm.L": (-14, 22 + 3 * b, 0), "upper_arm.R": (-12, -22 + 3 * b, 0),
            "forearm.L": (-34, 0, 0), "forearm.R": (-30, 0, 0),
        }, feet(0.115, -0.11, -0.115, 0.10, 8, -12))
    make_action(arm, "glide", [(0, glide_pose(0)), (30, glide_pose(1, 0.5)), (60, glide_pose(0)), (90, glide_pose(-1, -0.5))], 120)

    # glide_fakie: va all'indietro guardando oltre la spalla sinistra
    look_back = {"chest": (2, 0, 22), "neck": (-6, 0, 22), "head": (-8, 4, 30)}

    def glide_fakie_pose(b):
        return merge(glide_pose(b), look_back, {"spine": (10, 0, 8)}, feet(0.115, -0.08, -0.115, 0.08, 8, -12))
    make_action(arm, "glide_fakie", [(0, glide_fakie_pose(0)), (30, glide_fakie_pose(1)), (60, glide_fakie_pose(0)),
                                     (90, glide_fakie_pose(-1))], 120)

    # push: spinta del destro (frame 0-20) e del sinistro (20-40, specchiata)
    def push_half():
        support_l = {"loc": (0.10, -0.03, 0.17), "rot": (0, 0, 4)}
        common = {"spine": (18, 0, 0), "chest": (6, 0, 0), "neck": (-10, 0, 0), "head": (-12, 0, 0)}
        k0 = merge(common, {
            "hips": {"loc": (0.03, 0.0, -0.15), "rot": (14, 0, 4)},
            "chest": (6, 0, -4),
            "upper_arm.L": (-10, 30, 0), "upper_arm.R": (0, -30, 0), "forearm.L": (-30, 0, 0), "forearm.R": (-30, 0, 0),
            "foot_ik.L": support_l, "foot_ik.R": {"loc": (-0.13, 0.03, 0.17), "rot": (0, 8, -22)},
        })
        k1 = merge(common, {
            "hips": {"loc": (0.06, 0.02, -0.19), "rot": (14, -3, 8)},
            "chest": (8, 0, -10),
            "upper_arm.L": (-42, 26, -12), "upper_arm.R": (32, -26, 0), "forearm.L": (-45, 0, 0), "forearm.R": (-18, 0, 0),
            "foot_ik.L": support_l, "foot_ik.R": {"loc": (-0.30, 0.18, 0.17), "rot": (0, 14, -32)},
        })
        k2 = merge(common, {
            "hips": {"loc": (0.065, 0.03, -0.2), "rot": (14, -4, 9)},
            "chest": (8, 0, -11),
            "upper_arm.L": (-48, 24, -14), "upper_arm.R": (40, -24, 0), "forearm.L": (-48, 0, 0), "forearm.R": (-16, 0, 0),
            "foot_ik.L": support_l, "foot_ik.R": {"loc": (-0.40, 0.30, 0.18), "rot": (-10, 16, -36)},
        })
        k3 = merge(common, {
            "hips": {"loc": (0.04, 0.02, -0.16), "rot": (14, -2, 5)},
            "chest": (6, 0, -6),
            "upper_arm.L": (-24, 28, -6), "upper_arm.R": (16, -28, 0), "forearm.L": (-36, 0, 0), "forearm.R": (-24, 0, 0),
            "foot_ik.L": support_l, "foot_ik.R": {"loc": (-0.27, 0.20, 0.27), "rot": (-6, 0, -20)},
        })
        k4 = merge(common, {
            "hips": {"loc": (0.0, 0.01, -0.15), "rot": (14, 0, 0)},
            "upper_arm.L": (-10, 30, 0), "upper_arm.R": (-4, -30, 0), "forearm.L": (-30, 0, 0), "forearm.R": (-30, 0, 0),
            "foot_ik.L": support_l, "foot_ik.R": {"loc": (-0.13, 0.04, 0.21), "rot": (0, 0, -8)},
        })
        return [(0, k0), (6, k1), (9, k2), (14, k3), (18, k4)]

    half = push_half()
    keys = half + [(f + 20, mirror_pose(p)) for f, p in half]
    make_action(arm, "push", keys, 40)

    # push_fakie: spinte a C all'indietro, testa sempre oltre la spalla sinistra
    def fakie_half():
        torso = merge(look_back, {"spine": (12, 0, 8)})
        k0 = merge(torso, {"hips": {"loc": (0.03, 0, -0.15), "rot": (8, 0, 0)}, "upper_arm.L": (-8, 22, 0), "upper_arm.R": (-8, -28, 0),
                           "forearm.L": (-30, 0, 0), "forearm.R": (-30, 0, 0)},
                   feet(0.10, 0.02, -0.12, -0.02, 4, -4))
        k1 = merge(torso, {"hips": {"loc": (0.06, 0.0, -0.19), "rot": (8, 0, 0)}, "upper_arm.L": (-14, 16, 0), "upper_arm.R": (-20, -18, 0),
                           "forearm.L": (-34, 0, 0), "forearm.R": (-36, 0, 0)},
                   feet(0.10, 0.02, -0.30, -0.16, 4, 28, rz=0.17, rrot=(0, -12, 28)))
        k2 = merge(torso, {"hips": {"loc": (0.05, 0.0, -0.18), "rot": (8, 0, 0)}, "upper_arm.L": (-12, 18, 0), "upper_arm.R": (-14, -22, 0),
                           "forearm.L": (-32, 0, 0), "forearm.R": (-32, 0, 0)},
                   feet(0.10, 0.02, -0.24, 0.02, 4, 10, rz=0.22, rrot=(0, -6, 10)))
        k3 = merge(torso, {"hips": {"loc": (0.0, 0, -0.16), "rot": (8, 0, 0)}, "upper_arm.L": (-8, 22, 0), "upper_arm.R": (-8, -28, 0),
                           "forearm.L": (-30, 0, 0), "forearm.R": (-30, 0, 0)},
                   feet(0.10, 0.02, -0.12, 0.0, 4, -4, rz=0.19))
        return [(0, k0), (7, k1), (13, k2), (18, k3)]

    half = fakie_half()
    keep = ("chest", "neck", "head", "spine")
    keys = half + [(f + 20, mirror_pose(p, keep)) for f, p in half]
    make_action(arm, "push_fakie", keys, 40)

    # brake: frenata a T, destro trascinato di traverso dietro al sinistro
    def brake_pose(j):
        return merge({
            "hips": {"loc": (0.03, 0.05, -0.16 - 0.006 * j), "rot": (0, 0, -10)},
            "spine": (2, 0, 4), "chest": (-2, 0, 6), "neck": (0, 0, 0), "head": (-2, 0, 0),
            "upper_arm.L": (-24, -8 + 3 * j, 0), "upper_arm.R": (-10, 2 - 3 * j, 0),
            "forearm.L": (-30, 0, 0), "forearm.R": (-25, 0, 0),
            "hand.L": (0, 0, 10), "hand.R": (0, 0, -10),
        }, feet(0.07, -0.08, -0.02, 0.26, 4, -84, rz=0.17, rrot=(0, -8, -84)))
    make_action(arm, "brake", [(0, brake_pose(0)), (5, brake_pose(1)), (10, brake_pose(-0.5)), (15, brake_pose(0.8))], 20)

    # brake_fakie: all'indietro, il destro trascinato davanti, sguardo oltre la spalla
    def brake_fakie_pose(j):
        return merge({
            "hips": {"loc": (0.03, -0.05, -0.16 - 0.006 * j), "rot": (0, 0, 8)},
            "spine": (10, 0, 6), "upper_arm.L": (-10, -6 + 3 * j, 0), "upper_arm.R": (-30, 4 - 3 * j, 0),
            "forearm.L": (-25, 0, 0), "forearm.R": (-35, 0, 0),
        }, look_back, feet(0.07, 0.08, -0.02, -0.27, 4, -84, rz=0.17, rrot=(0, -8, -84)))
    make_action(arm, "brake_fakie", [(0, brake_fakie_pose(0)), (5, brake_fakie_pose(1)), (10, brake_fakie_pose(-0.5)),
                                     (15, brake_fakie_pose(0.8))], 20)

    # crouch: carica del salto, braccia indietro
    crouch = merge({
        "hips": {"loc": (0, 0.06, -0.33), "rot": (16, 0, 0)},
        "spine": (30, 0, 0), "chest": (14, 0, 0), "neck": (-18, 0, 0), "head": (-22, 0, 0),
        "upper_arm.L": (48, 22, 0), "upper_arm.R": (48, -22, 0), "forearm.L": (-20, 0, 0), "forearm.R": (-20, 0, 0),
    }, feet(0.13, -0.02, -0.13, 0.02, 6, -6))
    make_action(arm, "crouch", [(0, crouch), (20, merge(crouch, {"hips": {"loc": (0, 0.06, -0.335), "rot": (16, 0, 0)}}))], 40)

    # air: gambe raccolte, braccia larghe per l'equilibrio
    def air_pose(b):
        return merge({
            "hips": {"loc": (0, 0.0, -0.04 + 0.01 * b)},
            "spine": (16, 0, 0), "chest": (6, 0, 2 * b), "neck": (-10, 0, 0), "head": (-12, 0, 0),
            "upper_arm.L": (-24, -6 - 6 * b, 0), "upper_arm.R": (-20, 6 - 6 * b, 0),
            "forearm.L": (-40, 0, 0), "forearm.R": (-40, 0, 0),
            "hand.L": (0, 0, 10), "hand.R": (0, 0, -10),
        }, feet(0.13, -0.03, -0.13, 0.03, 6, -6, lz=0.42 + 0.02 * b, rz=0.40 + 0.02 * b,
                lrot=(-10, 0, 6), rrot=(-10, 0, -6)))
    make_action(arm, "air", [(0, air_pose(0)), (20, air_pose(1)), (40, air_pose(0)), (60, air_pose(-1))], 80)

    # land: impatto, si piega a fondo e torna su
    land0 = merge(air_pose(0), feet(0.13, -0.05, -0.13, 0.05, 8, -10), {"hips": {"loc": (0, 0, -0.1), "rot": (12, 0, 0)}})
    land1 = merge(crouch, {"hips": {"loc": (0, 0.03, -0.36), "rot": (12, 0, 0)}, "spine": (24, 0, 0),
                           "upper_arm.L": (-30, 4, 0), "upper_arm.R": (-30, -4, 0), "forearm.L": (-40, 0, 0),
                           "forearm.R": (-40, 0, 0)}, feet(0.13, -0.06, -0.13, 0.06, 8, -10))
    land2 = merge(crouch, {"hips": {"loc": (0, 0.02, -0.2), "rot": (12, 0, 0)}, "spine": (16, 0, 0), "upper_arm.L": (-16, 18, 0),
                           "upper_arm.R": (-16, -18, 0)}, feet(0.12, -0.08, -0.12, 0.08, 8, -12))
    make_action(arm, "land", [(0, land0), (5, land1), (12, land2), (24, glide_pose(0))])

    # soul: il sinistro di traverso nell'H-block, il destro lungo il rail sulla soul plate
    def soul_pose(b):
        return merge({
            "hips": {"loc": (-0.02, 0.03, -0.2 + 0.008 * b), "rot": (10, 4, -8)},
            "spine": (18, 0, 6), "chest": (6, 0, 8 + 2 * b), "neck": (-8, 0, -6), "head": (-10, 0, -14),
            "upper_arm.L": (-30, -10 - 6 * b, -10), "upper_arm.R": (-14, 4 - 6 * b, 0),
            "forearm.L": (-40, 0, 0), "forearm.R": (-30, 0, 0),
            "hand.L": (0, 0, 12), "hand.R": (0, 0, -12),
        }, feet(0.20, -0.01, -0.21, 0.04, 0, -90, lz=0.165, rz=0.19, lrot=(0, 0, 0), rrot=(0, -28, -95)))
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
    make_action(arm, "bail", [(0, b0), (8, b1), (16, b2), (24, b3), (40, b3)])
