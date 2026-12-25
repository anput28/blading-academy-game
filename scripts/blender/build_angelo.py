"""Angelo secondo l'ADR 0015: corpo comune MakeHuman (CC0), scheletro e animazioni di Nico, e sopra
i pezzi del personaggio, ognuno generato a parte e a tinta unita: testa, barba, capelli, viso, collo,
mani, felpa, jeans. Casco, polsiere e pattini sono ancora quelli del prototipo (ticket #7).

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
from personaggio import (  # noqa: E402
    Head, attach, build_clips, decimate, ellipse, export, follow, garment, paint, piece, reset_pose, rigid, triangles,
)

V = Vector
N.MACRO.update(age=0.45, muscle=0.45, weight=0.36, height=0.5, proportions=0.7)
HEAD_SCALE = 1.14

# le animazioni che il gioco usa (CLIPS in src/view/characterAnimation.ts): se ne manca una, `npm run assets` la segnala
CLIPS = {"idle", "glide_slow", "glide_fast", "glide_fakie", "push", "push_fakie", "brake", "brake_fakie", "jump_charge",
         "jump_charge_fakie", "air", "air_fakie", "land_impact", "land_recover", "soul"}

# gradi di apertura delle braccia (sinistra, destra), dove le maniche entrerebbero nelle cosce (controlla_vestiti.py)
OPEN_ARMS = {"push": (17, 17), "jump_charge": (18, 18), "jump_charge_fakie": (4, 44), "land_impact": (8, 8), "land_recover": (8, 8)}

COLORS = {
    "pelle": "#D09A74", "barba": "#35231F", "occhi": "#17100F", "labbra": "#B0705A",
    "felpa": "#784832", "costine": "#603928", "jeans": "#3D322E",
    "nero": "#201C28", "ruote": "#FFF0D2", "telaio": "#4A4358",
}


def ramp(x, points):
    """Curva morbida per punti (x crescente)."""
    if x <= points[0][0]:
        return points[0][1]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * N.smoothstep(x0, x1, x)
    return points[-1][1]


def soft_max(a, b, k):
    """Unione di due forme con l'angolo arrotondato su `k` metri."""
    h = max(k - abs(a - b), 0.0) / k
    return max(a, b) + h * h * k / 4


# --- Viso, barba e capelli -----------------------------------------------------------------------


def build_head(head):
    """Quote (m) rispetto agli occhi: base del naso -0.046, bocca -0.068, mento -0.110."""
    ez, ex = head.eye_z, head.eye_x
    mouth = ez - 0.068

    def lips(p, grow=1.0):
        return grow - math.hypot(p.x / 0.0195, (p.z - mouth) / (0.0048 if p.z < mouth else 0.0030))

    def beard(p):
        ax, y, z = abs(p.x), -p.y, p.z - ez
        # dalle basette, davanti all'orecchio, lungo la guancia fino agli angoli della bocca
        cheek = ramp(y, [(0.066, 0.016), (0.078, -0.008), (0.097, -0.050), (0.124, -0.066)]) - z
        jaw = min(cheek, y - 0.069 + 0.024 * N.smoothstep(0.035, 0.055, -z))
        moustache = min(-0.0475 - z - ax * 0.22, 0.033 - ax, y - 0.10)
        edge = z - ramp(y, [(0.045, -0.078), (0.090, -0.110), (0.130, -0.128)])  # sotto la mandibola, prima del collo
        shape = min(soft_max(jaw, moustache, 0.012), edge)
        return min(shape, -lips(p, 1.14) * 0.006) if y > 0.12 else shape

    def hair(p):
        line = ramp(-p.y, [(-0.03, -0.072), (0.010, -0.058), (0.030, -0.030), (0.040, 0.024), (0.064, 0.024), (0.070, 0.010),
                           (0.080, 0.012), (0.098, 0.045), (0.130, 0.064)])
        return p.z - ez - line

    def eye(p):
        return (1 - math.hypot((abs(p.x) - ex) / 0.0078, (p.z - ez) / 0.0088)) * 0.008 if p.y < -0.08 else -1

    def brow(p):
        dx = abs(p.x) - ex
        arc = 0.0205 - 7.0 * (dx + 0.002) ** 2
        return min(0.0032 - 0.05 * max(0, dx) - abs(p.z - ez - arc), 0.018 - abs(dx)) if p.y < -0.08 else -1

    skin, dark = COLORS["pelle"], COLORS["barba"]
    return [
        head.skin(skin, 3600),
        head.patch("barba", beard, dark, 0.0048, 1700),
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
    decimate(hands, 2600)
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
    hem_rings = level([(hem + 0.030, 0.182, 0.148, 0, 2.3), (hem + 0.012, 0.190, 0.154, 0, 2.3), (hem - 0.028, 0.187, 0.151, 0, 2.3),
                       (hem - 0.032, 0.179, 0.143, 0, 2.3), (hem + 0.0, 0.172, 0.136, 0, 2.3)], 0.012)
    z = neck.z
    collar_rings = level([(z - 0.060, 0.090, 0.080, -0.002, 2), (z - 0.018, 0.093, 0.086, 0.0, 2), (z + 0.006, 0.079, 0.074, 0.004, 2),
                          (z + 0.005, 0.071, 0.067, 0.004, 2), (z - 0.022, 0.070, 0.066, 0.0, 2)], 0.008)
    return [felpa, band("orlo", hem_rings, ribs, felpa), band("girocollo", collar_rings, ribs, felpa),
            *(band(name, rings, ribs, felpa) for name, rings in cuffs)]


def build_jeans(human, B, bone_names):
    """Jeans larghi e dritti, cavallo basso, che si accumulano sopra il pattino."""
    hip = B["thigh_l"][0]
    volumes = [N.loft([ellipse(V((0, hip.y + dy, hip.z + dz)), a, b) for dz, a, b, dy in (
        (0.05, 0.125, 0.100, 0.004), (0.0, 0.148, 0.116, 0.004), (-0.07, 0.168, 0.126, 0.004), (-0.13, 0.150, 0.108, 0.002))], True, True)]
    for s, sx in (("l", 1), ("r", -1)):
        h, k, a = B[f"thigh_{s}"][0], B[f"calf_{s}"][0], B[f"foot_{s}"][0]
        out = V((0.008 * sx, 0, 0))
        points = [h + V((-0.018 * sx, 0, -0.01)), h.lerp(k, 0.16) + V((-0.012 * sx, 0, 0)), h.lerp(k, 0.4) + out, h.lerp(k, 0.75) + out, k + out + V((0, -0.003, -0.02)), k.lerp(a, 0.4) + out]
        points += [V((a.x + 0.004 * sx, a.y + 0.010, z)) for z in (0.405, 0.365, 0.335, 0.300, 0.272)]
        volumes.append(N.loft(N.tube_rings(points, [0.088, 0.092, 0.097, 0.095, 0.093, 0.093, 0.099, 0.111, 0.097, 0.111, 0.101], 24), True, True))

    def bone_of(co, bone):
        side = "l" if co.x > 0 else "r"
        if bone.startswith(("foot", "ball")):
            return "calf_" + side
        if bone.startswith(("thigh", "calf")):
            return bone[:-1] + (side if abs(co.x) > 0.02 else bone[-1])
        return bone if bone in ("pelvis", "spine_01") else ("pelvis" if bone in bone_names else None)
    return [garment("jeans", volumes, COLORS["jeans"], human, 5600, bone_of, apart=lambda z: 0.06 * (1 - N.smoothstep(hip.z - 0.40, hip.z - 0.16, z)), smooth=7)]


# --- Casco, polsiere, pattini: quelli del prototipo ----------------------------------------------


def build_helmet(head):
    ez, cy = head.eye_z, head.center.y
    center = V((0, cy + 0.012, ez + 0.028))
    rx, ry, rz = 0.092, 0.112, head.top + 0.02 - center.z
    rings, segs = [], 40
    for j in range(15):
        ring = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)  # sa = -1 davanti
            edge = (0.05 if sa < 0 else -0.62) * abs(sa) ** 1.4 - 0.12 * (1 - abs(sa))
            low = math.asin(max(-0.75, min(0.3, edge)))
            phi = low + (math.pi / 2 - 0.02 - low) * j / 14
            k = 1.0 + 0.05 * math.exp(-(((phi - low) / 0.18) ** 2))  # bordo leggermente svasato
            f = abs(math.cos(phi)) ** 0.85
            ring.append(center + V((rx * ca * f * k, ry * sa * f * k, rz * math.sin(phi))))
        rings.append(ring)
    helmet = N.mesh_object("casco", head.grown(N.loft(rings, False, True)))
    m = helmet.modifiers.new("s", "SOLIDIFY")
    m.thickness, m.offset = 0.012, 1.0
    N.bake_modifiers(helmet)
    helmet.data.shade_smooth()
    paint(helmet, COLORS["nero"])
    out = [rigid(helmet, {"head": 1})]
    for s in (-1, 1):
        points = [V((s * 0.088, cy - 0.028, ez + 0.02)), head.on_surface(V((s * 0.075, -0.01, -0.05)), 0.007),
                  head.on_surface(V((s * 0.045, -0.02, -0.095)), 0.007), head.on_surface(V((0, -0.035, -0.115)), 0.008)]
        out.append(piece("cinghia", head.grown(N.loft(N.tube_rings(points, [0.0042] * 4, 8), True, True)), COLORS["nero"], {"head": 1}))
    return out


def build_wrist_guards(B):
    out = []
    for s in ("l", "r"):
        e, w, t = B[f"lowerarm_{s}"][0], B[f"hand_{s}"][0], B[f"middle_01_{s}"][0]
        points = [e.lerp(w, 0.7), e.lerp(w, 0.8), w, w.lerp(t, 0.45), w.lerp(t, 0.8)]
        axis = (w - e).normalized()

        def weights(co, w=w, axis=axis, s=s):
            k = N.smoothstep(-0.02, 0.02, (co - w).dot(axis))
            return {f"lowerarm_{s}": 1 - k, f"hand_{s}": k}
        radii = [(0.034, 0.034), (0.036, 0.036), (0.04, 0.034), (0.026, 0.049), (0.022, 0.05)]
        out.append(piece(f"polsiera_{s}", N.loft(N.tube_rings(points, radii, 18, ref=V((0, 1, 0))), True, True), COLORS["nero"], weights))
    return out


def build_skates(B):
    out = []
    for s, sx in (("l", 1), ("r", -1)):
        a = B[f"foot_{s}"][0]

        def P(x, y, z, a=a, sx=sx):
            return V((a.x + x * sx, a.y + y, z))
        foot, calf = {f"foot_{s}": 1}, {f"calf_{s}": 1}
        sole = [(N.FRAME_TOP - 0.004, 0.0), (N.FRAME_TOP, 0.008), (0.104, 0.011), (0.114, 0.006)]
        out.append(piece("suola", N.loft([[P(x, y, z) for x, y in N.outline(o, 16)] for z, o in sole], True, True), COLORS["telaio"], foot))
        out.append(piece("scarpa", N.loft([[P(*p) for p in N.shell_section(y, w, h, 20)] for y, w, h in N.SHELL], True, True), COLORS["nero"], foot))
        cy = N.CUFF["dy"]
        rows = [(0.165, 0.062, 0.07), (0.2, 0.07, 0.078), (0.27, 0.074, 0.081), (0.335, 0.077, 0.083), (0.35, 0.07, 0.076)]
        turns = [2 * math.pi * i / 24 for i in range(24)]
        out.append(piece("gambale", N.loft([[P(rx * math.cos(t), cy + ry * math.sin(t), z) for t in turns] for z, rx, ry in rows], True, True), COLORS["nero"], calf))
        back, front = N.AXLES[0][0], N.AXLES[-1][0]
        for wall in (-0.024, 0.024):
            box = N.box_bm(P(wall, (back + front) / 2, 0.05), (0.008, back - front + 0.04, 0.05))
            bmesh.ops.bevel(box, geom=box.edges[:], offset=0.003, segments=1, affect="EDGES")
            out.append(piece("telaio", box, COLORS["telaio"], foot, smooth=False))
        for ya, r, _ in N.AXLES:
            out.append(piece("ruota", N.cylinder_bm(P(0, ya, 0.0285), r, 0.026, "X", 16), COLORS["ruote"], foot))
    return out


def main():
    out_dir = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
    os.makedirs(out_dir, exist_ok=True)
    bpy.context.scene.render.fps = nico_pose.FPS
    human, rig, parts = N.build_human()
    N.rest_pose(human, rig, parts)
    N.add_ik(rig)
    rig.name = rig.data.name = "angelo_scheletro"
    B = {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in rig.data.bones}
    bone_names = set(B)

    head = Head(human, rig, parts["Eyes"], HEAD_SCALE)
    pieces = [*build_head(head), *build_neck(B, head), *build_hands(human, bone_names), *build_sweatshirt(human, B, bone_names),
              *build_jeans(human, B, bone_names), *build_helmet(head), *build_wrist_guards(B), *build_skates(B)]
    for obj in [human, *[p for p in parts.values() if p]]:
        bpy.data.objects.remove(obj)
    attach(pieces, rig)
    for obj in pieces:
        print(f"[angelo] {obj.name}: {triangles(obj)} triangoli")
    build_clips(rig, CLIPS, OPEN_ARMS)
    reset_pose(rig)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, "angelo-stilizzato.blend"))
    export(pieces, "angelo", os.path.join(out_dir, "export", "angelo.glb"))


if __name__ == "__main__":
    main()
