"""Pattino aggressive anti-rocker, modello a sé montabile su ogni personaggio (glossario: Pattino).

Forme dei pattini di Angelo nelle foto (Razors Cult Level One), semplificate e senza marchi: scarpa
in un pezzo con la punta tonda e alta, soul plate larga che sale a onda verso il tallone, gambale con
perni alla caviglia, telaio basso con l'H-block al centro, due ruote chiare agli estremi e due
rotelle anti-rocker nere, più piccole, in mezzo.

Il collo segue le misure di N.CUFF (forma di aggancio); la caviglia è a N.ANKLE_Z sopra il fondo delle ruote.
"""

import math

import bmesh
from mathutils import Vector

import crea_nico as N
from personaggio import merge_bm, piece

V = Vector
COLORS = {
    "scarpa": "#1D1B21", "suola": "#2D2A33", "telaio": "#26232A", "gambale": "#29262E", "imbottitura": "#131116",
    "lacci": "#100E12", "occhielli": "#8F8A94", "ruote": "#F3DFB8", "nuclei": "#1A181D", "antirocker": "#0F0D11",
}
AXLE_Z = 0.0285
BACK, ANTI_BACK, ANTI_FRONT, FRONT = (y for y, _, _ in N.AXLES)
MIDDLE = (ANTI_BACK + ANTI_FRONT) / 2  # centro dell'H-block
WALL = 0.0235  # metà larghezza interna del telaio
TIP, HEEL = N.SHELL[-1][0], N.SHELL[0][0]


def shell_height(y):
    """Altezza della scarpa sopra la suola: come N.SHELL, con la punta più alta e piena."""
    return N.shell_at(y)[1] * (1 + 0.32 * N.smoothstep(0.09, 0.17, -y))


def spread(count, start, end):
    """Punti più fitti agli estremi, dove le forme girano."""
    return [start + (end - start) * (1 - math.cos(math.pi * i / (count - 1))) / 2 for i in range(count)]


def curve(y, points):
    """Curva morbida per punti (y decrescente: dal tallone alla punta)."""
    for (y0, v0), (y1, v1) in zip(points, points[1:]):
        if y >= y1:
            return v0 + (v1 - v0) * N.smoothstep(0, 1, (y0 - y) / (y0 - y1))
    return points[-1][1]


def tube(points, radius, segs=6, ref=V((0, 0, 1))):
    return N.loft(N.tube_rings(points, [radius] * len(points), segs, ref=ref), True, True)


def build_skate(ankle, side):
    """I pezzi di un pattino. ankle: testa dell'osso del piede; side: "l" o "r"."""
    sx = 1 if side == "l" else -1

    def P(x, y, z):  # x positivo verso l'esterno del piede
        return V((ankle.x + x * sx, ankle.y + y, z))

    foot, calf = {f"foot_{side}": 1}, {f"calf_{side}": 1}

    def tongue_weights(co):
        k = N.smoothstep(0.23, 0.29, co.z)
        return {f"foot_{side}": 1 - k, f"calf_{side}": k}

    out = []

    def add(name, bm, color, weights=foot, sharp=38):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        obj = piece(name, bm, COLORS[color], weights)
        obj.data.set_sharp_from_angle(angle=math.radians(sharp))
        out.append(obj)

    # --- scarpa
    ys = spread(17, HEEL, TIP)
    add("scarpa", N.loft([[P(*p) for p in N.shell_section(y, N.shell_at(y)[0], shell_height(y), 24)] for y in ys], True, True), "scarpa", sharp=60)
    seam = N.shell_section(-0.150, N.shell_at(-0.150)[0], shell_height(-0.150), 40, inflate=0.0012)
    add("cucitura", tube([P(*p) for p in seam[3:18]], 0.0017, 5), "imbottitura")

    # --- soul plate: la sporgenza bassa su cui si grinda, sopra una fascia che sale a onda verso il tallone
    rings = []
    for y in spread(25, HEEL + 0.012, TIP - 0.010):
        inside = HEEL - (HEEL + 0.012 - y) * (HEEL - TIP) / (HEEL - TIP + 0.022)
        w = N.shell_at(inside)[0]
        top = curve(y, [(0.11, 0.150), (0.030, 0.158), (-0.065, 0.128), (-0.23, 0.126)])
        ends = N.smoothstep(0.0, 0.03, min(HEEL + 0.012 - y, y - TIP + 0.010))
        outer = w + curve(y, [(0.11, 0.024), (0.0, 0.024), (-0.09, 0.013), (-0.23, 0.009)]) * (0.35 + 0.65 * ends)
        inner = w + curve(y, [(0.11, 0.015), (0.0, 0.015), (-0.09, 0.010), (-0.23, 0.009)]) * (0.35 + 0.65 * ends)

        rise = 0.013 * (1 - N.smoothstep(0.0, 0.045, min(HEEL + 0.012 - y, y - TIP + 0.010)))  # punta e tallone salgono

        def half(edge, w=w, top=top, rise=rise):
            return [(0.62 * edge, N.FRAME_TOP + rise), (edge - 0.002, N.FRAME_TOP + 0.004 + rise), (edge, 0.093 + rise * 0.3), (w + 0.003, 0.1005 + rise * 0.2),
                    (w + 0.0065, 0.108), (w + 0.0055, top - 0.004), (w - 0.004, top)]
        rings.append([P(x, y, z) for x, z in half(outer)] + [P(-x, y, z) for x, z in reversed(half(inner))])
    add("suola", N.loft(rings, True, True), "suola")

    # --- allacciatura
    rows = [(-0.128 + 0.0215 * k, 0.0215 + 0.0016 * k) for k in range(5)]
    eyelets = [(y, N.SOLE_TOP - 0.004 + shell_height(y) * 0.985, half) for y, half in rows]
    eyelets += [(-0.050 - 0.002 * k, z, 0.029) for k, z in enumerate((0.250, 0.282))]
    throat = [P(0, y, z + 0.003) for y, z, _ in eyelets]
    throat = [P(0, -0.142, N.SOLE_TOP - 0.006 + shell_height(-0.142))] + throat + [P(0, -0.060, 0.350)]
    add("linguetta", N.loft(N.tube_rings(throat, [(0.022, 0.006)] * len(throat), 12, ref=V((1, 0, 0))), True, True), "imbottitura", tongue_weights)
    for s in (-1, 1):
        guard = [P(s * (half + 0.006), y, z - 0.001) for y, z, half in eyelets[:5]]
        add("passalacci", N.loft(N.tube_rings(guard, [(0.0095, 0.0045)] * 5, 8, ref=V((1, 0, 0))), True, True), "gambale")
    rounds = [N.cylinder_bm(P(s * (half + 0.004), y, z + 0.0035), 0.0045, 0.004, "Z", 8) for y, z, half in eyelets[:5] for s in (-1, 1)]
    add("occhielli", merge_bm(*rounds), "occhielli")
    laces = []
    for j, (a, b) in enumerate(zip(eyelets, eyelets[1:])):
        lift = V((0, -0.006, 0.002)) if j >= 4 else V((0, -0.001, 0.0075))
        for s in (-1, 1):
            start, end = P(s * a[2], a[0], a[1]) + lift * 0.7, P(-s * b[2], b[0], b[1]) + lift * 0.7
            middle = (start + end) / 2 + lift * (0.75 + 0.2 * s)
            laces.append(N.loft(N.tube_rings([start, middle, end], [(0.0042, 0.0018)] * 3, 6, ref=V((1, 0, 0))), True, True))
    y, z, _ = eyelets[4]
    knot = P(0, y - 0.006, z + 0.015)
    for s in (-1, 1):  # fiocco
        loop = [V((s * 0.004, 0, 0)), V((s * 0.022, -0.008, 0.007)), V((s * 0.040, -0.010, -0.004)), V((s * 0.026, -0.012, -0.010)), V((s * 0.004, -0.004, -0.002))]
        laces.append(tube([knot + p for p in loop], 0.0028))
        laces.append(tube([knot + p for p in (V((0, 0, 0)), V((s * 0.014, -0.012, -0.012)), V((s * 0.024, -0.020, -0.030)))], 0.0026))
    add("lacci", merge_bm(*laces), "lacci", tongue_weights, sharp=80)

    # --- gambale aperto davanti, più basso ai lati dove ci sono i perni
    cy, rx, ry = N.CUFF["dy"], N.CUFF["rx"] - 0.002, N.CUFF["ry"] - 0.002
    turns = [2 * math.pi * i / 32 for i in range(32)]

    def closer(z):
        """In basso il gambale si stringe fino al fianco della scarpa, dove sono i perni."""
        return 0.009 * (1 - N.smoothstep(0.180, 0.232, z))
    grid_out, grid_in = [], []
    for k in range(6):
        t = k / 5
        ring_out, ring_in = [], []
        gap = math.radians(34 + 8 * t)
        for i in range(29):
            a = -math.pi / 2 + gap + (2 * math.pi - 2 * gap) * i / 28
            low = 0.222 - 0.050 * abs(math.cos(a)) ** 4
            z = low + (0.352 - 0.018 * max(0, -math.sin(a)) - low) * t
            for ring, d in ((ring_out, 0.006), (ring_in, 0.0)):
                ring.append(P((rx + 0.004 * t + d - closer(z)) * math.cos(a), cy + (ry + 0.003 * t + d) * math.sin(a), z))
        grid_out.append(ring_out)
        grid_in.append(ring_in)
    add("gambale", N.loft([o + list(reversed(i)) for o, i in zip(grid_out, grid_in)], True, True), "gambale", calf)
    for s in (-1, 1):
        pivot = P(s * (rx + 0.0085 - closer(N.ANKLE_Z + 0.024)), cy, N.ANKLE_Z + 0.024)
        add("perno", N.cylinder_bm(pivot, 0.0135, 0.006, "X", 14), "suola", calf)
        add("vite", N.cylinder_bm(pivot + V((s * sx * 0.003, 0, 0)), 0.006, 0.004, "X", 8), "occhielli", calf)
    strap = [[P((rx + d) * math.cos(t), cy + (ry + d) * math.sin(t), z) for t in turns] for z, d in ((0.303, 0.004), (0.303, 0.0115), (0.327, 0.0125), (0.327, 0.004))]
    add("cinghia_gambale", N.loft(strap, closed=True), "imbottitura", calf)
    liner = [[P((rx + d) * math.cos(t), cy + (ry + d) * math.sin(t), z) for t in turns] for z, d in ((0.19, -0.004), (0.352, -0.002), (0.366, 0.001), (0.372, -0.008), (0.360, -0.018))]
    add("collo_scarpetta", N.loft(liner, True, True), "imbottitura", calf)

    # --- telaio: due fianchi bassi, alti al centro dove il rail entra nell'H-block
    def bottom(y):
        if y > BACK or y < FRONT:
            d = min(abs(y - BACK), abs(y - FRONT), 0.0135)
            return AXLE_Z + 0.002 - math.sqrt(0.0135**2 - d**2)
        return 0.017 + 0.021 * (1 - N.smoothstep(0.014, 0.030, abs(y - MIDDLE)))
    wall_ys = spread(33, BACK + 0.0135, FRONT - 0.0135)
    for s in (-1, 1):
        rows = []
        for y in wall_ys:
            top = 0.043 + (N.FRAME_TOP + 0.002 - 0.043) * N.smoothstep(-0.002, 0.016, min(BACK - y, y - FRONT))
            top -= 0.010 * N.smoothstep(0.004, 0.0135, max(y - BACK, FRONT - y))
            rows.append([P(s * WALL, y, bottom(y)), P(s * (WALL + 0.007), y, bottom(y)), P(s * (WALL + 0.007), y, top), P(s * WALL, y, top)])
        add("telaio", N.loft(rows, True, True), "telaio", sharp=30)
    add("piastra", N.box_bm(P(0, (BACK + FRONT) / 2, N.FRAME_TOP - 0.003), (0.056, BACK - FRONT + 0.004, 0.010)), "telaio")
    block = [[P(x, y, z) for x, z in ((-WALL, low), (WALL, low), (WALL, N.FRAME_TOP), (-WALL, N.FRAME_TOP))]
             for y, low in ((MIDDLE + 0.021, 0.034), (MIDDLE + 0.010, 0.040), (MIDDLE - 0.010, 0.040), (MIDDLE - 0.021, 0.034))]
    add("h_block", N.loft(block, True, True), "suola")

    # --- ruote chiare agli estremi, anti-rocker nere e più piccole in mezzo
    def wheel(y, radius, width):
        profile = [(-1.0, 0.70), (-0.85, 0.90), (-0.45, 1.0), (0.45, 1.0), (0.85, 0.90), (1.0, 0.70)]
        return N.loft([[P(k * width / 2, y + radius * r * math.cos(t), AXLE_Z + radius * r * math.sin(t)) for t in turns[::2]] for k, r in profile], True, True)
    for y in (BACK, FRONT):
        add("ruota", wheel(y, 0.0285, 0.026), "ruote")
        add("nucleo", N.cylinder_bm(P(0, y, AXLE_Z), 0.0135, 0.0275, "X", 12), "nuclei")
    for y in (ANTI_BACK, ANTI_FRONT):
        add("antirocker", wheel(y, 0.0215, 0.024), "antirocker")
    bolts = [N.cylinder_bm(P(s * (WALL + 0.008), y, AXLE_Z), 0.0055, 0.004, "X", 8) for y in (BACK, ANTI_BACK, ANTI_FRONT, FRONT) for s in (-1, 1)]
    add("viti", merge_bm(*bolts), "occhielli")
    return out
