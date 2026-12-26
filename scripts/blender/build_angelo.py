"""Angelo secondo l'ADR 0015: corpo comune MakeHuman (CC0), scheletro e animazioni di Nico, e sopra
i pezzi del personaggio, ognuno generato a parte e a tinta unita: testa, barba, capelli, viso, collo,
mani, felpa, jeans. Casco e polsiere sono in protezioni.py; i pattini sono un modello a sé
(pattino_aggressive.py).

Serve l'estensione MPFB, quindi senza --factory-startup:
    blender -b --python scripts/blender/build_angelo.py -- assets-src/characters/angelo

Scrive <cartella>/angelo-stilizzato.blend (pezzi separati) e <cartella>/export/angelo.glb (tutto unito).
"""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crea_nico as N  # noqa: E402
import nico_pose  # noqa: E402
from pattino_aggressive import build_skate  # noqa: E402
from personaggio import (  # noqa: E402
    Head, add_half_bones, attach, build_clips, decimate, ellipse, export, follow, garment, paint, piece, ramp, reset_pose, rest_on_ground, share_joint, triangles,
)
from protezioni import build_helmet, build_wrist_guards  # noqa: E402

V = Vector
N.MACRO.update(age=0.45, muscle=0.45, weight=0.36, height=0.5, proportions=0.7)
HEAD_SCALE = 1.14

# le animazioni che il gioco usa (CLIPS in src/view/characterAnimation.ts): se ne manca una, `npm run assets` la segnala
CLIPS = {"idle", "glide_slow", "glide_fast", "glide_fakie", "push", "push_fakie", "brake", "brake_fakie", "jump_charge",
         "jump_charge_fakie", "jump_takeoff", "jump_takeoff_fakie", "air", "air_fakie", "land_impact", "land_impact_fakie",
         "land_recover", "land_recover_fakie", "soul", "soul_fakie", "soul_mirror", "soul_mirror_fakie", "bail_knees", "bail_back", "bail_grind", "bail_grind_mirror"}

# le cadute, appoggiate a terra misurando il corpo: fotogramma in cui lo toccano (rest_on_ground)
FALLS = {"bail_knees": 0, "bail_back": 0, "bail_grind": 9, "bail_grind_mirror": 9}

# gradi di apertura delle braccia (sinistra, destra), dove le maniche entrerebbero nelle cosce (controlla_vestiti.py)
OPEN_ARMS = {"push": (17, 17), "land_impact": (13, 13), "land_recover": (13, 13)}

COLORS = {
    "pelle": "#D09A74", "capelli": "#35231F", "barba": "#67483A", "occhi": "#17100F", "labbra": "#B0705A",
    "felpa": "#784832", "costine": "#603928", "jeans": "#201D21",
}


# --- Viso, barba e capelli -----------------------------------------------------------------------


def build_head(head):
    """Quote (m) rispetto agli occhi: base del naso -0.046, bocca -0.068, mento -0.110."""
    ez, ex = head.eye_z, head.eye_x
    mouth = ez - 0.068

    def lips(p, grow=1.0):
        return grow - math.hypot(p.x / 0.0195, (p.z - mouth) / (0.0048 if p.z < mouth else 0.0030))

    def beard(p):
        """Dalle basette, davanti all'orecchio, lungo la mandibola fino al mento: resta sotto baffi e mosca."""
        y, z = -p.y, p.z - ez
        along = min(max((y - 0.066) / 0.069, 0.0), 1.0)  # 0 alla basetta, 1 al mento
        chin = along * (9.0 * min(abs(p.x), 0.045) ** 2 - 0.0060)  # davanti il bordo è una U che segue il mento
        cheek = 0.016 - 0.1045 * (1 - (1 - along) ** 2.2) + chin - z
        jaw = min(cheek, y - 0.069 + 0.024 * N.smoothstep(0.035, 0.055, -z))
        edge = z - ramp(y, [(0.045, -0.078), (0.090, -0.110), (0.130, -0.128)])  # sotto la mandibola, prima del collo
        return min(jaw, edge)

    def moustache(p):
        ax, z = abs(p.x), p.z - ez
        if p.y > -0.10:
            return -1
        return min(-0.0538 - z - ax * 0.10 - 15 * ax * ax, 0.029 - ax, z + 0.0700, -lips(p, 1.14) * 0.006)  # punte affilate

    def soul_patch(p):
        """La mosca: una goccia sotto il labbro, più stretta in basso."""
        z = p.z - ez + 0.0785
        return (1 - math.hypot(p.x / (0.0068 + 0.45 * z), z / 0.0042)) * 0.004 if p.y < -0.12 else -1

    def hair(p):
        line = ramp(-p.y, [(-0.03, -0.072), (0.010, -0.058), (0.030, -0.030), (0.040, 0.024), (0.064, 0.024), (0.070, 0.010),
                           (0.080, 0.012), (0.098, 0.045), (0.130, 0.064)])
        return p.z - ez - line

    def eye(p):
        return (1 - math.hypot((abs(p.x) - ex) / 0.0084, (p.z - ez) / 0.0064)) * 0.008 if p.y < -0.08 else -1

    def brow(p):
        dx = abs(p.x) - ex
        arc = 0.0205 - 7.0 * (dx + 0.002) ** 2
        return min(0.0032 - 0.05 * max(0, dx) - abs(p.z - ez - arc), 0.018 - abs(dx)) if p.y < -0.08 else -1

    skin, dark, short = COLORS["pelle"], COLORS["capelli"], COLORS["barba"]
    return [
        head.skin(skin, 2900),
        head.patch("barba", beard, short, 0.0012, 1300, soft=0.005),
        head.patch("baffi", moustache, short, 0.0013, 260, soft=0.003),
        head.patch("mosca", soul_patch, short, 0.0011, 90, soft=0.002),
        head.patch("capelli", hair, dark, 0.008, 1300, soft=0.012),
        head.patch("occhi", eye, COLORS["occhi"], 0.0016, 160, soft=0.004),
        head.patch("sopracciglia", brow, dark, 0.0030, 220, soft=0.003),
        head.patch("labbra", lambda p: lips(p) * 0.006 if p.y < -0.12 else -1, COLORS["labbra"], 0.0010, 160, soft=0.004),
    ]


def build_neck(B, head):
    low, high = B["neck_01"][0], B["head"][0]

    def weights(co):
        k = N.smoothstep(low.z + 0.03, high.z + 0.02, co.z)
        return {"neck_01": 1 - k, "head": k}
    points = [low + V((0, 0.014, -0.05)), low + V((0, 0.008, 0.0)), low.lerp(high, 0.5) + V((0, 0.002, 0)), head.grow(high) + V((0, 0.004, 0.03))]
    rings = [ellipse(p, rx, ry, 24, 2) for p, rx, ry in zip(points, (0.068, 0.063, 0.060, 0.060), (0.066, 0.063, 0.062, 0.064))]
    return [piece("collo", N.loft(rings, True, True), COLORS["pelle"], weights)]


def build_hands(human, bone_names):
    names = {g.index: g.name for g in human.vertex_groups}
    hands = human.copy()
    hands.data = human.data.copy()
    hands.name = "mani"
    N.link(hands)
    hands.modifiers.clear()
    bm = bmesh.new()
    bm.from_mesh(hands.data)
    layer = bm.verts.layers.deform.active
    parts = ("hand",) + N.FINGER_PREFIX
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if sum(w for g, w in v[layer].items() if names[g].startswith(parts)) < 0.5], context="VERTS")
    bm.to_mesh(hands.data)
    bm.free()
    m = hands.modifiers.new("s", "SMOOTH")
    m.factor, m.iterations = 0.4, 3
    N.bake_modifiers(hands)
    decimate(hands, 2000)
    hands.data.shade_smooth()
    for g in list(hands.vertex_groups):
        if g.name not in bone_names:
            hands.vertex_groups.remove(g)
    paint(hands, COLORS["pelle"])
    return [hands]


# --- Vestiti -------------------------------------------------------------------------------------


def band(name, rings, color, *sources):
    """Un bordo a costine: anello pieno che segue il tessuto vicino."""
    return follow(piece(name, N.loft(rings, closed=True), color, {}), *sources)


def build_sweatshirt(human, B, bone_names):
    """Felpa larga: spalle scese, busto che sborda sull'orlo stretto, maniche ampie raccolte al polsino."""
    y, neck, hip = B["upperarm_l"][0].y, B["neck_01"][0], B["thigh_l"][0]
    hem = hip.z - 0.06
    H = neck.z - hem
    torso = N.loft([ellipse(V((0, y + dy, hem + H * h)), a, b) for h, a, b, dy in (
        (0.0, 0.172, 0.138, 0.012), (0.05, 0.198, 0.164, 0.010), (0.13, 0.206, 0.168, 0.006), (0.30, 0.200, 0.158, 0.0),
        (0.52, 0.192, 0.146, -0.006), (0.70, 0.190, 0.134, -0.002), (0.82, 0.178, 0.114, 0.006), (0.91, 0.128, 0.092, 0.010),
        (0.985, 0.084, 0.076, 0.008))], True, True)
    volumes, cuffs = [torso], []
    for s, sx in (("l", 1), ("r", -1)):
        a, e, w = B[f"upperarm_{s}"][0], B[f"lowerarm_{s}"][0], B[f"hand_{s}"][0]
        points = [a + V((-0.13 * sx, 0, 0.004)), a + V((-0.03 * sx, 0, 0.0)), a.lerp(e, 0.5) + V((0, 0, -0.008)), e + V((0, 0.004, -0.006)),
                  e.lerp(w, 0.4), e.lerp(w, 0.66), e.lerp(w, 0.8)]
        volumes.append(N.loft(N.tube_rings(points, [0.080, 0.086, 0.083, 0.077, 0.076, 0.074, 0.046], 24), True, True))
        cuff = [e.lerp(w, k) for k in (0.77, 0.80, 0.88, 0.89, 0.80)]
        cuffs.append((f"polsino_{s}", N.tube_rings(cuff, [0.045, 0.050, 0.047, 0.040, 0.038], 20)))

    def bone_of(_, bone):
        if bone.startswith(("head", "hand") + N.FINGER_PREFIX):
            return "neck_01" if bone == "head" else "lowerarm_" + bone[-1]
        if bone.startswith("thigh"):
            return "pelvis"
        return bone if bone in bone_names else None

    def lifted_hem(co, bones):
        """Davanti, in basso, la felpa si appoggia sulle cosce: quando si piegano la sollevano invece di bucarla."""
        share = 0.5 * N.smoothstep(0.02, 0.11, -co.y) * (1 - N.smoothstep(hem, hem + 0.34, co.z)) * (abs(co.x) < 0.25)
        left = N.smoothstep(-0.07, 0.07, co.x)
        out = {k: w * (1 - share) for k, w in bones.items()}
        out["thigh_l"] = share * left
        out["thigh_r"] = share * (1 - left)
        return out
    felpa = garment("felpa", volumes, COLORS["felpa"], human, 5200, bone_of, lifted_hem, passes=14)

    def level(profile, center_y):
        return [ellipse(V((0, y + center_y + dy, z)), rx, ry, 40, power) for z, rx, ry, dy, power in profile]
    ribs = COLORS["costine"]
    hem_rings = level([(hem + 0.030, 0.184, 0.149, 0, 2.3), (hem + 0.012, 0.194, 0.156, 0, 2.3), (hem - 0.028, 0.193, 0.155, 0, 2.3),
                       (hem - 0.032, 0.185, 0.147, 0, 2.3), (hem + 0.0, 0.172, 0.136, 0, 2.3)], 0.012)
    z = neck.z
    collar_rings = level([(z - 0.060, 0.090, 0.080, -0.002, 2), (z - 0.018, 0.093, 0.086, 0.0, 2), (z + 0.006, 0.079, 0.074, 0.004, 2),
                          (z + 0.005, 0.071, 0.067, 0.004, 2), (z - 0.022, 0.070, 0.066, 0.0, 2)], 0.008)
    return [felpa, band("orlo", hem_rings, ribs, felpa), band("girocollo", collar_rings, ribs, felpa),
            *(band(name, rings, ribs, felpa) for name, rings in cuffs)]


def build_jeans(human, B, bone_names):
    """Jeans larghi e dritti, cavallo basso, che si accumulano sopra il pattino."""
    hip = B["thigh_l"][0]
    volumes = [N.loft([ellipse(V((0, hip.y + dy, hip.z + dz)), a, b) for dz, a, b, dy in (
        (0.05, 0.125, 0.100, 0.004), (0.0, 0.142, 0.112, 0.004), (-0.09, 0.156, 0.120, 0.004), (-0.13, 0.140, 0.112, 0.003))], True, True)]
    # il cavallo: un cuneo che si stringe verso il basso, così le gambe si separano a V da un punto e non da una linea
    volumes.append(N.loft([ellipse(V((0, hip.y + 0.003, hip.z + dz)), a, b, power=2) for dz, a, b in (
        (-0.08, 0.120, 0.108), (-0.16, 0.084, 0.096), (-0.22, 0.046, 0.080), (-0.275, 0.014, 0.058))], True, True))
    for s, sx in (("l", 1), ("r", -1)):
        h, k, a = B[f"thigh_{s}"][0], B[f"calf_{s}"][0], B[f"foot_{s}"][0]
        out = V((0.008 * sx, 0, 0))
        points = [h + V((-0.018 * sx, 0, -0.01)), h.lerp(k, 0.16) + V((-0.012 * sx, 0, 0)), h.lerp(k, 0.4) + V((-0.004 * sx, 0, 0)), h.lerp(k, 0.75) + V((-0.008 * sx, 0, 0)), k + out + V((0, -0.003, -0.02)), k.lerp(a, 0.4) + out]
        points += [V((a.x + 0.004 * sx, a.y + 0.010, z)) for z in (0.385, 0.340, 0.305, 0.258, 0.220)]
        rings = N.tube_rings(points, [0.078, 0.088, 0.100, 0.100, 0.095, 0.093, 0.099, 0.111, 0.097, 0.111, 0.101], 24)
        for ring, tilt in zip(rings[-3:], (0.10, 0.25, 0.32)):  # davanti si ferma sui lacci, dietro scende sul tallone
            for p in ring:
                p.z -= (p.y - a.y - 0.010) * tilt
        volumes.append(N.loft(rings, True, True))

    knee = B["calf_l"][0]

    def leg_weights(co, _):
        """Pesi scritti dalla forma della gamba, non copiati dal corpo: anca e ginocchio si piegano in un tratto ampio, attraverso
        l'osso intermedio. In vita, sotto la felpa, comanda il bacino, altrimenti piegando le cosce i jeans bucherebbero
        l'orlo; il cavallo basso sta a metà tra le due gambe; il fondo si appoggia sul pattino e segue a metà la caviglia."""
        pelvis, hip_half, thigh = share_joint(N.smoothstep(hip.z + 0.04, hip.z - 0.25, co.z))
        above, knee_half, calf = share_joint(N.smoothstep(knee.z + 0.10, knee.z - 0.10, co.z))
        ankle = 0.5 * (1 - N.smoothstep(0.22, 0.33, co.z))
        # l'interno delle cosce al cavallo sta a metà tra le due gambe e scendendo passa poco a poco alla sua: aprendole, il
        # tessuto si tende a V. L'esterno segue sempre la sua gamba.
        shared = min(max((co.z - hip.z + 0.53) / 0.215, 0.0), 1.0) ** 1.5 * (1 - N.smoothstep(0.0, 0.11, abs(co.x)))
        left = 0.5 + math.copysign(0.5 * (1 - shared), co.x)
        out = {"pelvis": pelvis}
        for s, side in (("l", left), ("r", 1 - left)):
            out[f"hip_half_{s}"] = hip_half * side
            out[f"thigh_{s}"] = thigh * above * side
            out[f"knee_half_{s}"] = thigh * knee_half * side
            out[f"calf_{s}"] = thigh * calf * (1 - ankle) * side
            out[f"foot_{s}"] = thigh * calf * ankle * side
        return {bone: w for bone, w in out.items() if w > 1e-4}
    return [garment("jeans", volumes, COLORS["jeans"], human, 5600, lambda _, bone: "pelvis", leg_weights, apart=lambda z: 0.06 * (1 - N.smoothstep(hip.z - 0.48, hip.z - 0.28, z)), smooth=7)]


def main():
    out_dir = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
    os.makedirs(out_dir, exist_ok=True)
    bpy.context.scene.render.fps = nico_pose.FPS
    human, rig, parts = N.build_human()
    N.rest_pose(human, rig, parts)
    N.add_ik(rig)
    add_half_bones(rig)
    rig.name = rig.data.name = "angelo_scheletro"
    B = {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in rig.data.bones}
    bone_names = set(B)

    head = Head(human, rig, parts["Eyes"], HEAD_SCALE)
    pieces = [*build_head(head), *build_neck(B, head), *build_hands(human, bone_names), *build_sweatshirt(human, B, bone_names),
              *build_jeans(human, B, bone_names), *build_helmet(head), *build_wrist_guards(B), *(obj for s in ("l", "r") for obj in build_skate(B[f"foot_{s}"][0], s))]
    for obj in [human, *[p for p in parts.values() if p]]:
        bpy.data.objects.remove(obj)
    attach(pieces, rig)
    for obj in pieces:
        print(f"[angelo] {obj.name}: {triangles(obj)} triangoli")
    build_clips(rig, CLIPS, OPEN_ARMS)
    for clip, contact in FALLS.items():
        rest_on_ground(rig, pieces, clip, contact)
    reset_pose(rig)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, "angelo-stilizzato.blend"))
    export(pieces, "angelo", os.path.join(out_dir, "export", "angelo.glb"))


if __name__ == "__main__":
    main()
