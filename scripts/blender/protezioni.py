"""Casco e polsiere, pezzi del corredo montabili su ogni personaggio (ADR 0015).

Forme delle protezioni di Angelo nelle foto, semplificate e senza marchi:
- casco da skate: calotta tonda con visiera corta, punta con la borchia davanti all'orecchio, scavo sopra
  l'orecchio, nuca bassa, prese d'aria e cinghie a V che si uniscono in una fibbia sotto l'orecchio;
- polsiere: manicotto che esce dal polsino e copre mezza mano, con la stecca sul dorso, due strap e la
  placca sul palmo; dita e pollice restano liberi.
"""

import math

import bmesh
from mathutils import Vector

import crea_nico as N
from personaggio import merge_bm, piece

V = Vector
COLORS = {"guscio": "#201C28", "prese": "#0C0A10", "borchie": "#3A3543", "cinghie": "#17141C", "manicotto": "#1E1A24", "placche": "#332E3C", "strap": "#121016"}


def face_out(bm, inner):
    """Gira le facce verso l'esterno: sono forme aperte, Blender da solo non saprebbe da che parte. inner(punto): un punto all'interno."""
    bm.normal_update()
    bmesh.ops.reverse_faces(bm, faces=[f for f in bm.faces if f.normal.dot(f.calc_center_median() - inner(f.calc_center_median())) < 0])
    return bm


# --- Casco -----------------------------------------------------------------------------------------

RX, RY = 0.101, 0.121  # semiassi della calotta (m, testa a riposo)
# bordo del casco: (avanti-indietro dal centro del casco, quota rispetto agli occhi)
EDGE = [(-RY, 0.038), (-0.066, 0.031), (-0.040, -0.006), (-0.026, -0.013), (-0.012, -0.007), (0.006, 0.015), (0.022, 0.015),
        (0.046, -0.030), (0.064, -0.045), (0.090, -0.046), (0.108, -0.038), (RY, -0.032)]
# prese d'aria: (angolo dal davanti, altezza da 0 all'equatore a 90 in cima, mezza larghezza, mezza altezza), gradi e metri
VENTS = [(24, 14, 0.015, 0.0055), (38, 60, 0.013, 0.0065), (90, 64, 0.013, 0.0065), (142, 58, 0.013, 0.0065), (156, 16, 0.013, 0.0070), (156, -10, 0.012, 0.0065)]


def edge_height(y):
    for (y0, z0), (y1, z1) in zip(EDGE, EDGE[1:]):
        if y <= y1:
            return z0 + (z1 - z0) * N.smoothstep(0, 1, (y - y0) / (y1 - y0))
    return EDGE[-1][1]


def build_helmet(head):
    center = V((0, head.center.y + 0.012, head.eye_z + 0.028))
    rz = head.top + 0.030 - center.z

    def at(turn, lift, off=0.0):
        """Punto della calotta. turn: 0 davanti, pi dietro; lift: 0 all'equatore, pi/2 in cima."""
        s, c = math.sin(turn), -math.cos(turn)
        wide = max(0.0, math.cos(lift)) ** 0.85 if lift > 0 else 1 - 0.20 * math.sin(lift) ** 2
        visor = 0.013 * max(0.0, -c) ** 3 * (1 - N.smoothstep(0.0, 0.75, lift))  # la visiera prosegue la calotta in avanti
        return center + V(((RX + off) * s * wide, (RY + off) * c * wide - visor, (rz + off) * math.sin(lift)))

    def lowest(turn):
        return math.asin((edge_height(-RY * math.cos(turn)) + head.eye_z - center.z) / rz)

    # più colonne ai lati, dove il bordo scende e risale attorno all'orecchio
    half = [math.pi * i / 26 + 0.27 * math.sin(2 * math.pi * i / 26) for i in range(27)]
    turns = half + [2 * math.pi - t for t in reversed(half[1:-1])]
    lows = [lowest(t) for t in turns]
    rows = [[at(t, low + 0.35, -0.012) for t, low in zip(turns, lows)], [at(t, low + 0.02, -0.010) for t, low in zip(turns, lows)],
            [at(t, low, -0.007) for t, low in zip(turns, lows)], [at(t, low, 0.0) for t, low in zip(turns, lows)]]
    for k in range(1, 11):
        share = 0.035 if k == 1 else (k - 1) / 9.3
        rows.append([at(t, low + (math.pi / 2 - low) * share, 0.0015 * (k == 1)) for t, low in zip(turns, lows)])
    out = [piece("casco", head.grown(N.loft(rows, False, True)), COLORS["guscio"], {"head": 1})]

    def on_shell(turn, lift, u, v, off):
        """Spostato di u metri di lato e v in alto sulla calotta."""
        return at(turn + u / (RX * max(0.35, math.cos(lift))), lift + v / rz, off)

    frames, holes, studs = [], [], []
    for turn, lift, w, h in VENTS:
        for side in (1, -1):
            t0, l0 = math.radians(turn) * side, math.radians(lift)

            def ring(grow, off, t0=t0, l0=l0, w=w, h=h, side=side):
                corners = [(1, -0.45), (1, 0.45), (0.72, 1), (-0.72, 1), (-1, 0.45), (-1, -0.45), (-0.72, -1), (0.72, -1)]
                return [on_shell(t0, l0, side * x * (w + grow), z * (h + grow), off) for x, z in corners]
            frames.append(N.loft([ring(0.0050, -0.0005), ring(0.0030, 0.0026), ring(0.0, 0.0016)]))
            holes.append(N.loft([ring(0.0, 0.0017)], False, True))
    for side in (1, -1):
        for y, z in ((-0.030, 0.006), (0.070, -0.030)):  # borchie delle cinghie
            turn, lift = side * math.acos(-y / RY), math.asin((z + head.eye_z - center.z) / rz)
            studs.append(N.loft([[on_shell(turn, lift, r * math.cos(a), r * math.sin(a), off) for a in (2 * math.pi * i / 10 for i in range(10))]
                                 for r, off in ((0.0062, -0.001), (0.0052, 0.0022))], False, True))
    for name, parts, color in (("prese_bordo", frames, "guscio"), ("prese", holes, "prese"), ("borchie", studs, "borchie")):
        bm = face_out(merge_bm(*parts), lambda _: center)
        out.append(piece(name, head.grown(bm), COLORS[color], {"head": 1}, smooth=False))
    return out + build_straps(head, center)


def build_straps(head, center):
    """Le cinghie: nastri piatti appoggiati alla pelle."""
    ez = head.eye_z

    def skin(x, y, z, off=0.0050):
        return head.on_surface(V((x, y, ez + z)) - head.center, off)

    def ribbon(points, width=0.0068, thick=0.0011):
        rings = []
        for i, p in enumerate(points):
            along = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
            out = p - V((0, head.center.y, max(p.z, ez - 0.075)))  # verso l'esterno della testa
            out = (out - along * out.dot(along)).normalized()
            across = along.cross(out) * width
            rings.append([p + across - out * thick, p + across + out * thick, p - across + out * thick, p - across - out * thick])
        return N.loft(rings, True, True)

    ribbons, clips = [], []
    for s in (1, -1):
        buckle = skin(s * 0.066, -0.078, -0.072, 0.0065)
        front = [V((s * 0.089, center.y - 0.030, ez - 0.002)), skin(s * 0.075, -0.079, -0.026, 0.008), skin(s * 0.070, -0.079, -0.050), buckle]
        back = [V((s * 0.080, center.y + 0.064, ez - 0.036)), skin(s * 0.066, -0.010, -0.056, 0.008), skin(s * 0.066, -0.046, -0.066, 0.008), buckle]
        chin = [buckle, skin(s * 0.052, -0.098, -0.095), skin(s * 0.032, -0.114, -0.113), skin(s * 0.012, -0.122, -0.120), skin(0, -0.123, -0.121)]
        ribbons += [ribbon(front), ribbon(back), ribbon(chin)]
        clips.append(ribbon([buckle + V((0, 0, 0.008)), buckle + V((0, -0.003, -0.009))], 0.0105, 0.0028))
    clips.append(ribbon([skin(0.017, -0.120, -0.119, 0.006), skin(0.0, -0.123, -0.121, 0.006), skin(-0.010, -0.122, -0.120, 0.006)], 0.0085, 0.0028))
    out = []
    for name, parts, color in (("cinghie", ribbons, "cinghie"), ("fibbie", clips, "borchie")):
        bm = head.grown(merge_bm(*parts))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        out.append(piece(name, bm, COLORS[color], {"head": 1}, smooth=False))
    return out


# --- Polsiere --------------------------------------------------------------------------------------


def build_wrist_guards(B):
    out = []
    for s in ("l", "r"):
        elbow, wrist, knuckle = B[f"lowerarm_{s}"][0], B[f"hand_{s}"][0], B[f"middle_01_{s}"][0]
        arm, palm = (wrist - elbow).normalized(), (knuckle - wrist).normalized()
        length, reach = (wrist - elbow).length, (knuckle - wrist).length

        def section(t, wrist=wrist, arm=arm, palm=palm, length=length, reach=reach):
            """Centro e semiassi a una quota: da -1 (gomito) a 0 (polso) a 1 (nocche)."""
            center = wrist + (palm * reach if t > 0 else arm * length) * t
            along = arm.lerp(palm, N.smoothstep(-0.15, 0.3, t)).normalized()
            side = (V((0, 1, 0)) - along * along.y).normalized()
            back = side.cross(along)
            if back.z < 0:
                back.negate()
            thick = N.smoothstep(-0.06, 0.45, t)
            wide = 0.036 + 0.014 * N.smoothstep(0.05, 0.5, t)
            return center, back, side, 0.037 - 0.012 * thick, wide

        def at(t, angle, off=0.0):
            """angle: 0 sul dorso della mano, 180 sul palmo."""
            center, back, side, thick, wide = section(t)
            a = math.radians(angle)
            return center + back * (thick + off) * math.cos(a) + side * (wide + off) * math.sin(a)

        def weights(co, wrist=wrist, arm=arm, s=s):
            k = N.smoothstep(-0.02, 0.02, (co - wrist).dot(arm))
            return {f"lowerarm_{s}": 1 - k, f"hand_{s}": k}

        def on_axis(co, wrist=wrist, arm=arm, palm=palm):
            along = palm if (co - wrist).dot(arm) > 0 else arm
            return wrist + along * (co - wrist).dot(along)

        around = [20 * i for i in range(18)]
        sleeve = N.loft([[at(t, a, off) for a in around] for t, off in (
            (-0.24, -0.002), (-0.13, 0.0), (-0.05, 0.0), (0.03, 0.0), (0.20, 0.0), (0.42, 0.0), (0.66, 0.0), (0.76, 0.0), (0.78, -0.005))], True, True)

        def plate(stops, middle, spread, off):
            """Placca bombata appoggiata al manicotto, con il bordo smussato."""
            rows = []
            last = len(stops) - 1
            for i, t in enumerate(stops):
                height = -0.002 if i in (0, last) else off
                narrow = 0.82 if i in (0, 1, last - 1, last) else 1.0
                rows.append([at(t, middle + k * spread * narrow, -0.002 if abs(k) == 1 else height) for k in (-1, -0.86, -0.4, 0, 0.4, 0.86, 1)])
            return N.loft(rows, wrap=False)

        def strap(low, high):
            return N.loft([[at(t, a, off) for a in around] for t, off in ((low, -0.001), (low, 0.0034), (high, 0.0034), (high, -0.001))])
        plates = merge_bm(plate((-0.105, -0.095, -0.03, 0.08, 0.30, 0.52, 0.55), 0, 44, 0.0062), plate((0.12, 0.15, 0.32, 0.50, 0.53), 180, 40, 0.0055))
        straps = merge_bm(strap(-0.085, -0.020), strap(0.24, 0.42))
        for name, bm, color in ((f"polsiera_{s}", sleeve, "manicotto"), (f"polsiera_placche_{s}", plates, "placche"), (f"polsiera_strap_{s}", straps, "strap")):
            obj = piece(name, face_out(bm, on_axis), COLORS[color], weights)
            obj.data.set_sharp_from_angle(angle=math.radians(40))
            out.append(obj)
    return out
