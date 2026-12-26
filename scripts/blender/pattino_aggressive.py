"""Pattino aggressive anti-rocker, modello a sé montabile su ogni personaggio (glossario: Pattino).

Dettagli dei pattini di Angelo nelle foto (Razors Cult Level One), in forme pulite e senza marchi:
- scocca unica: suola e telaio sono un solo pezzo stampato, con un leggero incavo al centro (H-block),
  l'onda del bordo che sale verso il tallone, l'ala bombata su cui si grinda (più larga all'esterno),
  l'incavo davanti e le borchie attorno agli assi;
- coppa del tallone rialzata, con il canale verticale in cui scende la nervatura della scarpa;
- scarpa liscia con riquadro sulla punta, apertura a U, quattro linguette per lato con anelli di metallo
  e linee in rilievo sui fianchi; al posto della scritta, due barrette chiare;
- due ruote chiare agli estremi con il nucleo dentato, due rotelle nere più piccole in mezzo.

Il collo segue le misure di N.CUFF (forma di aggancio); la caviglia è a N.ANKLE_Z sopra il fondo delle ruote.
"""

import math

import bmesh
from mathutils import Vector

import crea_nico as N
from personaggio import merge_bm, piece

V = Vector
COLORS = {
    "scarpa": "#1D1B21", "scocca": "#2D2A33", "gambale": "#29262E", "imbottitura": "#131116", "rilievi": "#2C2931",
    "lacci": "#100E12", "metallo": "#8F8A94", "ruote": "#F3DFB8", "nuclei": "#1A181D", "antirocker": "#0F0D11", "barrette": "#CFC8BC",
}
AXLE_Z = 0.0285
BACK, ANTI_BACK, ANTI_FRONT, FRONT = 0.078, -0.014, -0.108, -0.200
MIDDLE = (ANTI_BACK + ANTI_FRONT) / 2  # centro dell'H-block
WALL_IN, WALL_OUT = 0.0165, 0.0245  # fianchi del telaio, dal centro
BOSS = 0.015  # raggio della borchia attorno agli assi
TIP, HEEL = N.SHELL[-1][0], N.SHELL[0][0]
SHELL_LOW = 0.078  # fondo della scarpa, nascosto nella scocca
BODY_BACK, BODY_FRONT = HEEL + 0.012, TIP - 0.007  # estremi della scocca
PANEL_BACK, PANEL_FRONT = -0.126, -0.180  # incavo sui fianchi del telaio, davanti: dietro lo coprirebbe l'ala
PANEL_LOW, PANEL_HIGH, PANEL_DEPTH = 0.0190, 0.0480, 0.0030
# Dove il pattino tocca l'ostacolo nei grind: x verso l'esterno del piede e y dalla caviglia, z dal fondo delle ruote
CONTACTS = {
    "soul": (0.0535, 0.020, 0.0600),  # sotto l'ala esterna; il telaio passa accanto a un tubo di 5 cm senza entrarci
    "groove": (-WALL_OUT, MIDDLE, AXLE_Z - BOSS + 0.010),  # nell'H-block, sullo spigolo interno del telaio
}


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


# --- Forma della scarpa: sezioni piene, fianchi dritti e dorso tondo --------------------------------


def shell_width(y):
    return N.shell_at(y)[0] * (1 + 0.10 * N.smoothstep(0.17, 0.20, -y))


def shell_top(y):
    """Come N.SHELL, con la punta più alta e piena."""
    return N.SOLE_TOP - 0.004 + N.shell_at(y)[1] * (1 + 0.20 * N.smoothstep(0.09, 0.17, -y))


def shell_section(y, segs):
    w, h = shell_width(y), shell_top(y) - SHELL_LOW
    out = []
    for i in range(segs):
        c, s = math.cos(2 * math.pi * i / segs), math.sin(2 * math.pi * i / segs)
        e = 2 / (3.6 if s < 0 else 2.3)
        out.append((w * math.copysign(abs(c) ** (2 / 3.2), c), y, SHELL_LOW + h * (0.5 + 0.5 * math.copysign(abs(s) ** e, s))))
    return out


def shell_side(y, z):
    """Mezza larghezza della scarpa a una certa altezza."""
    r = min(1.0, max(0.0, (z - SHELL_LOW) / (shell_top(y) - SHELL_LOW))) * 2 - 1
    s = abs(r) ** ((3.6 if r < 0 else 2.3) / 2)
    return shell_width(y) * max(0.0, 1 - s * s) ** (1 / 3.2)


def shell_back(x, y):
    """Altezza del dorso della scarpa in un punto della pianta."""
    c = min(1.0, abs(x) / shell_width(y)) ** 1.6
    return SHELL_LOW + (shell_top(y) - SHELL_LOW) * (0.5 + 0.5 * (1 - c * c) ** (1 / 2.3))


# --- Forma della scocca ----------------------------------------------------------------------------


def body_top(y):
    """Bordo superiore: basso attorno alla punta, a onda sul fianco, alto sul tallone."""
    return curve(y, [(BODY_BACK, 0.136), (0.086, 0.132), (0.064, 0.108), (0.026, 0.115), (-0.012, 0.110), (-0.082, 0.090), (-0.15, 0.088), (BODY_FRONT, 0.091)])


def body_low(y):
    """Bordo inferiore della suola, da cui cominciano i fianchi del telaio."""
    return curve(y, [(BODY_BACK, 0.076), (0.076, 0.068), (0.044, 0.060), (0.004, 0.060), (-0.064, 0.063), (-0.190, 0.065), (BODY_FRONT, 0.069)])


def wing(y):
    """Quanto sporge l'ala bombata su cui si grinda, da 0 a 1."""
    return N.smoothstep(-0.066, -0.010, y) * (1 - N.smoothstep(0.050, 0.074, y))


def frame_bottom(y):
    """Fondo dei fianchi del telaio: tondo attorno agli assi estremi, con un leggero incavo al centro, l'H-block."""
    over = max(y - BACK, FRONT - y, 0)
    if over > 0:
        return AXLE_Z - math.sqrt(max(0.0, BOSS**2 - over**2))
    return AXLE_Z - BOSS + 0.010 * (1 - N.smoothstep(0.006, 0.044, abs(y - MIDDLE)))


def body_half(y, frame, panel, bulge):
    """Mezza sezione della scocca, dal bordo alto al centro sotto: (x, z).

    frame: se qui ci sono i fianchi del telaio; panel: se qui c'è l'incavo.
    """
    inside = HEEL - (BODY_BACK - y) * (HEEL - TIP) / (BODY_BACK - BODY_FRONT)
    w, top, low = shell_width(inside), body_top(y), body_low(y)
    lip = shell_side(inside, top)
    b = bulge * wing(y)
    tuck = 0.012 * N.smoothstep(0.058, 0.090, y) + 0.004 * N.smoothstep(0.180, 0.215, -y)  # tallone e punta si stringono verso la ruota
    bottom = frame_bottom(y) if frame else low
    solid = frame and abs(y - MIDDLE) < 0.025
    ceiling = bottom if solid or not frame else 0.0625
    depth = PANEL_DEPTH if panel else 0.0

    def down(z):
        return max(z, bottom)
    return [
        (max(0.001, lip - 0.007), top - 0.006), (lip + 0.0012, top - 0.0006), (max(lip + 0.0045, w + 0.0050), top), (w + 0.0075, top - 0.0045),
        (w + 0.0070 + 0.34 * b - 0.3 * tuck, top + (low - top) * 0.38), (w + 0.0080 + 0.84 * b - 0.65 * tuck, top + (low - top) * 0.70),
        (w + 0.0085 + b - tuck, low + 0.0065), (w + 0.0060 + b - tuck, low + 0.0010),
        (min(w, WALL_OUT + 0.007), down(low - 0.0010)), (min(w, WALL_OUT), down(low - 0.0090)),
        (min(w, WALL_OUT), max(down(PANEL_LOW), min(low - 0.0090, down(PANEL_HIGH)))), (min(w, WALL_OUT - depth), down(PANEL_HIGH - depth)),
        (min(w, WALL_OUT - depth), down(PANEL_LOW + depth)), (min(w, WALL_OUT), down(PANEL_LOW)),
        (min(w, WALL_OUT), bottom), (min(w, WALL_IN), bottom), (min(w, WALL_IN), ceiling), (0.0, ceiling),
    ]


def body_stations():
    """Le sezioni della scocca: (y, fianchi, incavo). Doppie dove la forma cambia di netto."""
    ends = (BACK + BOSS, FRONT - BOSS)
    ys = [BODY_BACK, 0.0995, 0.096, 0.091, 0.085, 0.079, 0.073, 0.067, 0.061, 0.054, 0.046, 0.038, 0.029, 0.020, 0.011, 0.002, -0.007, -0.016,
          -0.025, -0.034, -0.043, -0.053, -0.064, -0.076, -0.090, -0.112, -0.140, -0.165, -0.184, -0.197, -0.207, -0.214, -0.2185, -0.2215, BODY_FRONT]
    ys += [y + d for y in (BACK, FRONT) for d in (-0.6 * BOSS, 0.6 * BOSS)]
    ys += [MIDDLE + d for d in (-0.0251, -0.0249, 0.0249, 0.0251)]
    borders = [*ends, PANEL_BACK, PANEL_FRONT]
    ys = [y for y in ys if all(abs(y - b) > 0.0025 for b in borders)]
    ys = [y for i, y in enumerate(ys) if all(abs(y - other) > 0.0015 or abs(abs(y - MIDDLE) - 0.025) < 0.001 for other in ys[i + 1:])]
    out = [(y, ends[1] < y < ends[0], PANEL_FRONT < y < PANEL_BACK) for y in ys]
    out += [(ends[0], False, False), (ends[0] - 1e-6, True, False), (ends[1] + 1e-6, True, False), (ends[1], False, False)]
    out += [(PANEL_BACK, True, False), (PANEL_BACK - 1e-6, True, True), (PANEL_FRONT + 1e-6, True, True), (PANEL_FRONT, True, False)]
    return sorted(out, key=lambda t: -t[0])


# --- Il pattino ------------------------------------------------------------------------------------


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
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        obj = piece(name, bm, COLORS[color], weights)
        obj.data.set_sharp_from_angle(angle=math.radians(sharp))
        out.append(obj)

    def raised(corners, across, along, height):
        """Lastrina in rilievo sul dorso della scarpa. corners: (x, y) in giro; across/along: suddivisioni."""
        (ax, ay), (bx, by), (cx, cy_), (dx, dy) = corners

        def at(u, v, off):
            x = (ax + (bx - ax) * u) * (1 - v) + (dx + (cx - dx) * u) * v
            y = (ay + (by - ay) * u) * (1 - v) + (dy + (cy_ - dy) * u) * v
            return P(x, y, shell_back(x, y) + off)
        inset = 0.06
        rows = []
        for j in range(-1, along + 2):
            v = min(1, max(0, j / along))
            edge = j in (-1, along + 1)
            v2 = inset + (1 - 2 * inset) * v
            row = [at(0, v, -0.002)] + [at(i / across if edge else inset + (1 - 2 * inset) * i / across, v if edge else v2, -0.002 if edge else height) for i in range(across + 1)] + [at(1, v, -0.002)]
            rows.append(row)
        return N.loft(rows, wrap=False)

    # --- scarpa
    add("scarpa", N.loft([[P(*p) for p in shell_section(y, 24)] for y in spread(19, HEEL, TIP)], True, True), "scarpa", sharp=60)
    details = [raised([(-0.0225, -0.160), (0.0225, -0.160), (0.0195, -0.199), (-0.0195, -0.199)], 4, 4, 0.0016)]  # riquadro sulla punta
    details.append(raised([(-0.030, -0.1395), (0.030, -0.1395), (0.026, -0.1535), (-0.026, -0.1535)], 4, 1, 0.0022))  # fondo della U
    rows = [-0.1265 + 0.0215 * k for k in range(4)]
    for s in (-1, 1):
        details.append(raised([(s * 0.0175, -0.050), (s * 0.0245, -0.050), (s * 0.0250, -0.1400), (s * 0.0185, -0.1400)], 1, 6, 0.0026))  # lati della U
        for y in rows:
            details.append(raised([(s * 0.0235, y + 0.0070), (s * 0.0415, y + 0.0060), (s * 0.0415, y - 0.0060), (s * 0.0235, y - 0.0070)], 2, 1, 0.0022))
    add("rilievi", merge_bm(*details), "rilievi", sharp=25)

    def side_line(s, points, radius, color, name):
        add(name, tube([P(s * (shell_side(y, z) + 0.0002), y, z) for y, z in points], radius, 4), color)
    for s in (-1, 1):
        side_line(s, [(-0.128 - 0.0105 * k, 0.1010 + 0.0002 * k) for k in range(8)], 0.0013, "rilievi", "linea_punta")
        side_line(s, [(-0.070 - 0.0125 * k, 0.1065) for k in range(6)], 0.0013, "rilievi", "linea_fianco")
        side_line(s, [(0.052, 0.113), (0.055, 0.132), (0.062, 0.153), (0.073, 0.174)], 0.0013, "rilievi", "linea_tallone")
        for start, length in ((-0.0265, 0.019), (-0.0485, 0.012)):  # barrette chiare, inclinate come l'onda del bordo
            rows_out = []
            for k in range(3):
                y = start - length * k / 2
                low = 0.1225 + 0.34 * (y + 0.0265)
                rows_out.append([P(s * (shell_side(y + d, z) + off), y + d, z) for z, d, off in ((low, 0, -0.001), (low, 0, 0.0010), (low + 0.0062, 0.0015, 0.0010), (low + 0.0062, 0.0015, -0.001))])
            add("barretta", N.loft(rows_out, True, True), "barrette")

    # --- scocca unica
    rings = []
    for y, frame, panel in body_stations():
        outer, inner = body_half(y, frame, panel, 0.0185), body_half(y, frame, panel, 0.0085)
        rings.append([P(x, y, z) for x, z in outer] + [P(-x, y, z) for x, z in reversed(inner[:-1])])
    body = N.loft(rings, True, True)
    bmesh.ops.remove_doubles(body, verts=body.verts, dist=2e-5)
    bmesh.ops.dissolve_degenerate(body, edges=body.edges, dist=2e-5)
    bmesh.ops.dissolve_limit(body, angle_limit=math.radians(1.2), verts=body.verts, edges=body.edges)  # le parti piane non hanno bisogno di suddivisioni
    bmesh.ops.triangulate(body, faces=[f for f in body.faces if len(f.verts) > 4])
    add("scocca", body, "scocca", sharp=34)
    extra = []
    for s in (-1, 1):  # spalle ai lati del canale del tallone
        extra.append(N.loft([[P(s * x, y, z) for x, y in ((0.0065, 0.094), (0.0065, b), (0.0125, b - 0.0008), (0.0165, 0.094))]
                             for z, b in ((0.092, 0.1035), (0.108, 0.1065), (0.137, 0.1060), (0.1425, 0.1030))], True, True))
        for y in (BACK, FRONT):  # borchie attorno agli assi
            extra.append(N.cylinder_bm(P(s * (WALL_OUT + 0.0008), y, AXLE_Z), BOSS - 0.0012, 0.0036, "X", 12))
    extra.append(N.box_bm(P(0, 0.1005, 0.0965), (0.0250, 0.0100, 0.0110)))
    add("coppa_tallone", merge_bm(*extra), "scocca", sharp=30)
    rib = [(0.1000, 0.100), (0.0975, 0.130), (0.0945, 0.162), (0.0915, 0.186), (0.0800, 0.200)]
    add("nervatura", N.loft([[P(x, y + d, z) for x, d in ((-0.0045, -0.012), (-0.0030, 0.0035), (0.0030, 0.0035), (0.0045, -0.012))] for y, z in rib], True, True), "scarpa", sharp=30)

    # --- allacciatura: quattro anelli per lato sulle linguette, poi due ganci nascosti dai jeans
    eyelets = [(y, shell_back(0.0325, y) + 0.0022, 0.0325) for y in rows]
    high = [(-0.050 - 0.002 * k, z, 0.029) for k, z in enumerate((0.250, 0.282))]
    metal, holes = [], []
    for y, z, half in eyelets:
        for s in (-1, 1):
            tilt = (shell_back(half + 0.003, y) - shell_back(half - 0.003, y)) / 0.006
            ring = [[P(s * (half + r * math.cos(t)), y + r * math.sin(t), z + r * math.cos(t) * tilt + h) for t in (2 * math.pi * i / 10 for i in range(10))]
                    for r, h in ((0.0052, -0.001), (0.0046, 0.0016), (0.0030, 0.0014))]
            metal.append(N.loft(ring))
            holes.append(N.loft([[p + V((0, 0, -0.0006)) for p in ring[2]]], False, True))
    add("occhielli", merge_bm(*metal), "metallo", sharp=60)
    add("fori", merge_bm(*holes), "nuclei")
    throat = [P(0, -0.1420, shell_top(-0.142) - 0.004)] + [P(0, y, shell_top(y) + 0.0015) for y in rows] + [P(0, y, z + 0.003) for y, z, _ in high] + [P(0, -0.060, 0.350)]
    add("linguetta", N.loft(N.tube_rings(throat, [(0.0185, 0.0045)] * 5 + [(0.024, 0.006)] * 3, 10, ref=V((1, 0, 0))), True, True), "imbottitura", tongue_weights)
    laces = []

    def ribbon(points, across, width=0.0056, thick=0.0012):
        """Nastro piatto. across: direzione della larghezza, resa perpendicolare al percorso."""
        rings = []
        for i, p in enumerate(points):
            d = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
            u = (across - d * across.dot(d)).normalized()
            n = d.cross(u) * thick
            rings.append([p + u * width - n, p + u * width + n, p - u * width + n, p - u * width - n])
        laces.append(N.loft(rings, True, True))
    slope = V((0, -0.90, -0.42))  # verso la punta, lungo il dorso della scarpa
    y, z, half = eyelets[0]
    ribbon([P(x, y, top) for x, top in ((-half, z + 0.001), (-0.021, z + 0.0050), (0, shell_top(y) + 0.0068), (0.021, z + 0.0050), (half, z + 0.001))], slope)  # primo giro, dritto
    steps = eyelets + high
    for j, (a, b) in enumerate(zip(steps, steps[1:])):
        lift = V((0, -0.006, 0.002)) if j >= 3 else V((0, -0.001, 0.0062))
        across = slope if j < 3 else V((0, -0.2, -1))
        for s in (-1, 1):
            start, end = P(s * a[2], a[0], a[1] + 0.0010), P(-s * b[2], b[0], b[1] + 0.0010)
            ribbon([start, start.lerp(end, 0.25) + lift * 0.9, start.lerp(end, 0.55) + lift * (1.0 + 0.22 * s), end], across)
    y, z, _ = eyelets[3]
    knot = P(0, y - 0.012, z + 0.015)
    tips = []
    laces.append(N.box_bm(knot, (0.014, 0.010, 0.009)))
    for s in (-1, 1):  # fiocco largo e floscio, con i puntali di metallo
        loop = []
        for i in range(9):
            t = 2 * math.pi * i / 8
            reach, open_ = 0.023 * (1 - math.cos(t)), 0.0095 * math.sin(t) * (1 - math.cos(t)) / 1.3
            loop.append(knot + V((s * (0.004 + reach), -0.004 - 0.30 * reach - 0.5 * open_, open_ - 5.0 * reach**2)))
        ribbon(loop, V((s * 0.15, -0.85, 0.45)), 0.0052)
        tail = [knot + V((s * a, b, c)) for a, b, c in ((0.002, -0.004, 0), (0.013, -0.018, -0.001), (0.024, -0.031, -0.010), (0.031, -0.041, -0.022))]
        ribbon(tail, V((s * 0.8, 0.5, 0)), 0.0044)
        tips.append(tube([tail[-1], tail[-1] + (tail[-1] - tail[-2]).normalized() * 0.012], 0.0018, 5))
    add("lacci", merge_bm(*laces), "lacci", tongue_weights, sharp=50)
    add("puntali", merge_bm(*tips), "metallo")

    # --- gambale aperto davanti, con l'intaglio a V dietro, più basso ai lati dove ci sono i perni
    cy, rx, ry = N.CUFF["dy"], N.CUFF["rx"] - 0.002, N.CUFF["ry"] - 0.002
    turns = [2 * math.pi * i / 20 for i in range(20)]

    def closer(z):
        """In basso il gambale si stringe fino al fianco della scarpa, dove sono i perni."""
        return 0.009 * (1 - N.smoothstep(0.180, 0.232, z))
    grid_out, grid_in = [], []
    for k in range(5):
        t = k / 4
        ring_out, ring_in = [], []
        gap = math.radians(34 + 8 * t)
        for i in range(21):
            a = -math.pi / 2 + gap + (2 * math.pi - 2 * gap) * i / 20
            low = 0.222 - 0.050 * abs(math.cos(a)) ** 4
            high_z = 0.352 - 0.018 * max(0, -math.sin(a)) - 0.034 * max(0, math.sin(a)) ** 14
            z = low + (high_z - low) * t
            for ring, d in ((ring_out, 0.006), (ring_in, 0.0)):
                ring.append(P((rx + 0.004 * t + d - closer(z)) * math.cos(a), cy + (ry + 0.003 * t + d) * math.sin(a), z))
        grid_out.append(ring_out)
        grid_in.append(ring_in)
    add("gambale", N.loft([o + list(reversed(i)) for o, i in zip(grid_out, grid_in)], True, True), "gambale", calf)
    for s in (-1, 1):
        pivot = P(s * (rx + 0.0085 - closer(N.ANKLE_Z + 0.024)), cy, N.ANKLE_Z + 0.024)
        add("perno", N.cylinder_bm(pivot, 0.0135, 0.006, "X", 14), "scocca", calf)
        add("vite", N.cylinder_bm(pivot + V((s * sx * 0.003, 0, 0)), 0.006, 0.004, "X", 6), "metallo", calf)
    strap = [[P((rx + d) * math.cos(t), cy + (ry + d) * math.sin(t), z) for t in turns] for z, d in ((0.296, 0.004), (0.296, 0.0115), (0.318, 0.0125), (0.318, 0.004))]
    add("cinghia_gambale", N.loft(strap, closed=True), "imbottitura", calf)
    add("fibbia", N.box_bm(P(rx + 0.0135, cy - 0.022, 0.307), (0.007, 0.036, 0.016)), "rilievi", calf)
    liner = [[P((rx + d) * math.cos(t), cy + (ry + d) * math.sin(t), z) for t in turns] for z, d in ((0.186, -0.012), (0.352, -0.002), (0.366, 0.001), (0.372, -0.008), (0.360, -0.018))]
    add("collo_scarpetta", N.loft(liner, True, True), "imbottitura", calf)

    # --- ruote chiare agli estremi, anti-rocker nere e più piccole in mezzo
    def wheel(y, radius, width, segs, profile):
        return N.loft([[P(k * width / 2, y + radius * r * math.cos(t), AXLE_Z + radius * r * math.sin(t)) for t in (2 * math.pi * i / segs for i in range(segs))]
                       for k, r in profile], True, True)
    for y in (BACK, FRONT):
        add("ruota", wheel(y, 0.0285, 0.025, 22, [(-1.0, 0.72), (-0.86, 0.90), (-0.45, 1.0), (0.45, 1.0), (0.86, 0.90), (1.0, 0.72)]), "ruote")
        gear = [[P(x, y + r * math.cos(t), AXLE_Z + r * math.sin(t)) for t, r in ((2 * math.pi * i / 28, 0.0185 if i % 4 < 2 else 0.0150) for i in range(28))] for x in (-0.0133, 0.0133)]
        add("nucleo", N.loft(gear, True, True), "nuclei", sharp=20)
    for y in (ANTI_BACK, ANTI_FRONT):
        add("antirocker", wheel(y, 0.0205, 0.024, 16, [(-1.0, 0.82), (-0.6, 1.0), (0.6, 1.0), (1.0, 0.82)]), "antirocker")
    bolts, sockets = [], []
    for s in (-1, 1):
        for y, x in ((BACK, WALL_OUT + 0.0026), (ANTI_BACK, WALL_OUT), (ANTI_FRONT, WALL_OUT), (FRONT, WALL_OUT + 0.0026)):
            def disc(r, off, segs, y=y, x=x, s=s):
                return [P(s * (x + off), y + r * math.cos(2 * math.pi * i / segs), AXLE_Z + r * math.sin(2 * math.pi * i / segs)) for i in range(segs)]
            bolts.append(N.loft([disc(0.0058, -0.001, 10), disc(0.0052, 0.0012, 10)], False, True))
            sockets.append(N.loft([disc(0.0030, 0.0010, 6), disc(0.0029, 0.0017, 6)], False, True))
    add("viti", merge_bm(*bolts), "metallo")
    add("brugole", merge_bm(*sockets), "nuclei")
    return out
