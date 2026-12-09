"""Greybox del Tombstoned Skatepark (Bari, sotto il Ponte Adriatico) e del suo contesto.

Ricostruzione "simile" dalle foto e dalla descrizione del posto: le misure sono stimate
(nessun rilievo). Scena a tre livelli di dettaglio (ADR 0008):
- park: 3D completo, collisioni e linee di grind;
- contesto vicino (ponte, recinzioni, strade, muro del cimitero, auto, cipressi): 3D semplicissimo, senza collisioni;
- città lontana: blocchi semplici (in seguito sostituiti da uno sfondo).

Assi: X attraverso il park (-X = lato cimitero), Y lungo il park
(0 = ingresso principale, verso +Y l'ingresso secondario sotto la spalla del ponte), Z in alto.

Uso:
    blender -b --factory-startup --python scripts/blender/build_tombstoned.py -- <cartella-output>

Scrive <cartella-output>/tombstoned.blend e <cartella-output>/export/tombstoned.glb.
"""

import math
import os
import random
import sys

import bpy
from mathutils import Matrix

sys.path.append(os.path.dirname(__file__))
from export import export_glb  # noqa: E402
from kit import (  # noqa: E402
    bank_curve,
    box,
    box_between,
    closed,
    collection,
    collider,
    extrude_up,
    fix_normals,
    tube,
    grind_lines,
    join_by_material,
    material,
    mesh_object,
    prism,
    quarter_curve,
    reset_scene,
    revolve,
    run_of,
    spawn,
)

# --- Misure stimate (metri) ----------------------------------------------------
# Scala del mondo rispetto alle misure qui sotto (scelta di Angelo dopo il primo playtest: 1:1,5).
# Si applica a tutta la scena alla fine; lo skater nel gioco resta della sua misura.
WORLD_SCALE = 1.5

# Passaggio per chi non pattina: fascia libera lungo tutta la recinzione, dentro il park.
# Nessun pezzo tocca la recinzione: tutti stanno nell'area interna.
PAD = 1.5
INNER = {"x": 11.0, "length": 37.0}  # area dei pezzi: X da -11 a 11, Y da PAD a PAD + 37
SLAB = {"x": INNER["x"] + PAD, "length": INNER["length"] + 2 * PAD}  # platea fino alla recinzione
FENCE_HEIGHT = 2.6
BOUNDARY_HEIGHT = 6.0  # muro invisibile lungo la recinzione: lo skater resta nel park

# corner_radius: raggio del bordo del deck (e del coping) negli angoli stondati tra due rampe
HIGH_QUARTER = {"height": 1.6, "radius": 2.4, "deck_x": (6.0, 11.0), "deck_depth": 3.5, "corner_radius": 1.0}
MINI = {"height": 1.0, "radius": 1.8, "x": (4.5, 10.5), "deck": 1.5, "flat": 2.5, "corner_radius": 0.5}
# Funbox: rampe davanti, dietro e a destra (verso il centro) con la stessa inclinazione; a sinistra i ledge.
FUNBOX = {"x0": -7.5, "top_width": 3.5, "height": 0.65, "bank": 2.5, "top": 4.0}
# Verso la recinzione (photo2): ledge curvo, "vasca" larga 1,5 m tra i due ledge, ledge squadrato.
# Entrambi i ledge seguono la pendenza del funbox e finiscono con testate verticali nette.
CURVED_LEDGE = {"x": (-7.95, -7.5), "rise": 0.35}
SQUARE_LEDGE = {"x": (-9.95, -9.45), "rise": 0.35}
FUNBOX_LENGTH = 2 * FUNBOX["bank"] + FUNBOX["top"]
# Dosso nella "vasca": riempie lo spazio tra i due ledge ed è lungo quanto il funbox (photo2).
# Il centro del park resta vuoto.
HUMP = {"x": (SQUARE_LEDGE["x"][1], CURVED_LEDGE["x"][0]), "bank": 1.8, "height": 0.6, "dip": 0.35, "middle": FUNBOX_LENGTH - 2 * 1.8}
# Parete in fondo: 5 rampe con un unico deck, da destra (+X) a sinistra guardando dall'ingresso.
# Il quarter (foto della parete) parte da terra sulla stessa linea dei bank e ne segue il piano
# fino a metà altezza; da lì si curva più dei bank (fino a `quarter_top_angle` gradi sotto il coping)
# e si alza leggermente rispetto a loro: il piccolo gradino verso i bank cresce solo verso l'alto.
# Nell'insieme le 5 rampe occupano la stessa larghezza delle due rampe d'ingresso (da bordo esterno a bordo esterno).
WALL = {"deck_depth": 2.0, "width": 2 * HIGH_QUARTER["deck_x"][1] / 5, "high": 1.5, "low": 1.3, "bank_run": 2.1, "quarter_top_angle": 60.0}


# --- Disposizione lungo il park (Y), calcolata dalle misure sopra ----------------------
WALL_DECK_Y = (PAD + INNER["length"] - WALL["deck_depth"], PAD + INNER["length"])
WALL_LOW_BANK_RUN = WALL["bank_run"] * WALL["low"] / WALL["high"]


def wall_quarter_curve(segments: int):
    """Profilo (s, z) del quarter in fondo, dal coping (s = 0) a terra.

    Da terra: tratto dritto con l'inclinazione dei bank fino a metà altezza, poi un arco tangente
    che si fa più ripido fino a `quarter_top_angle` sotto il coping.
    """
    h = WALL["low"]
    theta = math.atan2(WALL["high"], WALL["bank_run"])  # inclinazione dei bank
    top = math.radians(WALL["quarter_top_angle"])
    half = h / 2
    straight = half / math.tan(theta)
    r = half / (math.cos(theta) - math.cos(top))
    run = straight + r * (math.sin(top) - math.sin(theta))
    pts = []  # (u, z) con u = distanza dalla base, dal coping verso terra
    for i in range(segments + 1):
        phi = top + (theta - top) * i / segments
        pts.append((straight + r * (math.sin(phi) - math.sin(theta)), half + r * (math.cos(theta) - math.cos(phi))))
    pts.append((0.0, 0.0))
    pts[0] = (run, h)
    return [(run - u, z) for u, z in pts]


# Tutte le rampe della parete partono da terra sulla stessa linea (la base del bank 3, il più alto):
# il bank 5, più basso, ha quindi il deck un po' più avanti, e il quarter ancora un po' di più.
BACK_TOE = WALL_DECK_Y[0] - WALL["bank_run"]
# Base delle rampe d'ingresso e della parete in fondo: i pezzi centrali stanno esattamente a metà.
FRONT_TOE = PAD + HIGH_QUARTER["deck_depth"] + run_of(quarter_curve(HIGH_QUARTER["height"], HIGH_QUARTER["radius"], 2))
CENTER_Y = (FRONT_TOE + BACK_TOE) / 2
MINI_RUN = run_of(quarter_curve(MINI["height"], MINI["radius"], 2))
MINI_LENGTH = 4 * MINI_RUN + 2 * MINI["deck"] + MINI["flat"]
FUNBOX_Y = CENTER_Y - FUNBOX_LENGTH / 2
MINI_Y = CENTER_Y - MINI_LENGTH / 2

# La spalla del ponte sta 2,5 m oltre la recinzione di fondo: in mezzo passa il percorso dell'ingresso secondario.
ABUTMENT_Y = (SLAB["length"] + 2.5, SLAB["length"] + 10.5)
BRIDGE = {"width": 26.0, "underside": 8.0, "girder_x": 6.5, "girder_depth": 1.8, "y": (-260.0, ABUTMENT_Y[0])}
PIER_ROWS = [-4.0 - 32.0 * k for k in range(8)]

ROAD = {"gravel": 3.0, "width": 7.0, "sidewalk": 2.0}  # dal bordo della platea verso l'esterno
SEGMENTS = {"visual": 14, "collision": 8, "corner": 8}

rng = random.Random(28)


# --- Elementi del park --------------------------------------------------------------
class Park:
    def __init__(self, cols, mats):
        self.visual, self.collision, self.grind, self.markers, self.context = cols
        self.mats = mats

    # Rampa diritta (quarter o bank) lungo il bordo a→b del deck, che scende verso `normal`.
    def ramp(self, name, a, b, normal, curve_visual, curve_collision, coping: bool):
        prism(name, closed(curve_visual), a, b, normal, self.visual, self.mats["ramp"])
        collider(prism(f"COL_{name}", closed(curve_collision), a, b, normal, self.collision), "concrete")
        if coping:
            h = curve_visual[0][1]
            self.copings.append([(a[0], a[1], h), (b[0], b[1], h)])
            pipe(f"{name}_coping", a, b, h, self.visual, self.mats["metal"])

    def quarter(self, name, a, b, normal, height, radius, coping=True):
        self.ramp(name, a, b, normal, quarter_curve(height, radius, SEGMENTS["visual"]), quarter_curve(height, radius, SEGMENTS["collision"]), coping)
        return run_of(quarter_curve(height, radius, 2))

    def bank(self, name, a, b, normal, height, run):
        curve = bank_curve(height, run)
        self.ramp(name, a, b, normal, curve, curve, coping=False)

    def block(self, name, lo, hi, mat="ramp"):
        box_between(name, lo, hi, self.visual, self.mats[mat])
        collider(box_between(f"COL_{name}", lo, hi, self.collision), "concrete")

    # --- Pezzi del park ---
    def slab(self):
        x, length = SLAB["x"], SLAB["length"]
        self.block("slab", (-x, 0, -0.2), (x, length, 0.0), mat="slab")

    # Lati di un deck rettangolare, in senso antiorario: (inizio, fine, normale verso l'esterno).
    @staticmethod
    def _edges(xs, ys):
        (x0, x1), (y0, y1) = xs, ys
        return {
            "-y": ((x0, y0), (x1, y0), (0, -1)),
            "+x": ((x1, y0), (x1, y1), (1, 0)),
            "+y": ((x1, y1), (x0, y1), (0, 1)),
            "-x": ((x0, y1), (x0, y0), (-1, 0)),
        }

    def platform(self, name, xs, ys, height, radius, ramps, corner_radius):
        """Deck rettangolare con un quarter sui lati in `ramps` ("-y", "+x", "+y", "-x").

        Dove due quarter si incontrano l'angolo è stondato: il bordo del deck diventa un arco
        di raggio `corner_radius` e coping e linea di grind girano attorno senza interruzioni.
        """
        order = ["-y", "+x", "+y", "-x"]
        edges = self._edges(xs, ys)
        rc = corner_radius
        # rounded[i]: angolo alla fine del lato i (= inizio del lato i + 1)
        rounded = [order[i] in ramps and order[(i + 1) % 4] in ramps for i in range(4)]

        def center(i):
            corner = edges[order[i]][1]
            na, nb = edges[order[i]][2], edges[order[(i + 1) % 4]][2]
            return (corner[0] - rc * (na[0] + nb[0]), corner[1] - rc * (na[1] + nb[1]))

        def arc(i, steps):
            """Punti dell'arco del coping attorno all'angolo i, dal lato i al lato i + 1."""
            c = center(i)
            na, nb = edges[order[i]][2], edges[order[(i + 1) % 4]][2]
            a0, a1 = math.atan2(na[1], na[0]), math.atan2(nb[1], nb[0])
            if a1 - a0 > math.pi:
                a1 -= 2 * math.pi
            elif a0 - a1 > math.pi:
                a1 += 2 * math.pi
            return [(c[0] + rc * math.cos(a0 + (a1 - a0) * k / steps), c[1] + rc * math.sin(a0 + (a1 - a0) * k / steps)) for k in range(steps + 1)], (a0, a1)

        # Deck: rettangolo con una tacca quadrata negli angoli stondati (la riempie il pezzo d'angolo)
        outline = []
        for i in range(4):
            corner = edges[order[i]][1]
            if rounded[i]:
                c = center(i)
                na, nb = edges[order[i]][2], edges[order[(i + 1) % 4]][2]
                outline += [(c[0] + rc * na[0], c[1] + rc * na[1]), c, (c[0] + rc * nb[0], c[1] + rc * nb[1])]
            else:
                outline.append(corner)
        extrude_up(f"{name}_deck", outline, 0.0, height, self.visual, self.mats["ramp"])
        collider(extrude_up(f"COL_{name}_deck", outline, 0.0, height, self.collision), "concrete")

        # Quarter diritti, accorciati dove l'angolo è stondato
        lips = {}
        for i, key in enumerate(order):
            if key not in ramps:
                continue
            (sx, sy), (ex, ey), n = edges[key]
            length = math.hypot(ex - sx, ey - sy)
            dx, dy = (ex - sx) / length, (ey - sy) / length
            cut0 = rc if rounded[i - 1] else 0.0
            cut1 = rc if rounded[i] else 0.0
            a, b = (sx + dx * cut0, sy + dy * cut0), (ex - dx * cut1, ey - dy * cut1)
            lips[i] = (a, b)
            self.ramp(f"{name}_{key}", a, b, n, quarter_curve(height, radius, SEGMENTS["visual"]), quarter_curve(height, radius, SEGMENTS["collision"]), coping=False)

        # Angoli stondati: la curva del quarter ruotata attorno al centro dell'arco
        for i in range(4):
            if not rounded[i]:
                continue
            _, (a0, a1) = arc(i, 1)
            lo, hi = min(a0, a1), max(a0, a1)
            for target, segs, steps, prefix in ((self.visual, SEGMENTS["visual"], SEGMENTS["corner"], ""), (self.collision, SEGMENTS["collision"], SEGMENTS["corner"] // 2, "COL_")):
                curve = [(0.0, height)] + [(rc + s, z) for (s, z) in quarter_curve(height, radius, segs)]
                obj = revolve(f"{prefix}{name}_corner_{i}", curve, center(i), lo, hi, steps, target, self.mats["ramp"] if not prefix else None)
                if prefix:
                    collider(obj, "concrete")

        # Coping: catene continue lungo i lati con quarter, attraverso gli angoli stondati
        start = next((i for i in range(4) if i in lips and not rounded[i - 1]), next(iter(lips)))
        chains, chain = [], []
        for k in range(4):
            i = (start + k) % 4
            if i not in lips:
                continue
            a, b = lips[i]
            if not chain:
                chain.append(a)
            chain.append(b)
            if rounded[i]:
                chain += arc(i, 6)[0][1:-1]
            else:
                chains.append(chain)
                chain = []
        if chain:
            chains.append(chain)
        for j, pts in enumerate(chains):
            pts3 = [(x, y, height) for (x, y) in pts]
            tube(f"{name}_coping_{j}", pts3, 0.03, self.visual, self.mats["metal"])
            self.copings.append(pts3)

    def high_quarters(self):
        """Ingresso: due quarter alti con deck ampio, rampa davanti e rampa verso l'interno,
        unite da un angolo stondato (anche il coping)."""
        q = HIGH_QUARTER
        y0, y1 = PAD, PAD + q["deck_depth"]
        for side, label, inner_edge in ((-1, "left", "+x"), (1, "right", "-x")):
            inner, outer = side * q["deck_x"][0], side * q["deck_x"][1]
            xs = (min(inner, outer), max(inner, outer))
            self.platform(f"high_quarter_{label}", xs, (y0, y1), q["height"], q["radius"], {"+y", inner_edge}, q["corner_radius"])
            # ringhiera ad angolo sul bordo dei due lati senza coping (dietro, verso l'ingresso, e verso
            # la recinzione), da dove inizia la rampa interna fino al coping della rampa davanti
            e = 0.03  # mezzo montante: la ringhiera sta sul bordo senza sporgere
            corner, back = outer - side * e, y0 + e
            self.railing(f"high_quarter_{label}_rail", [(corner, y1 - e, q["height"]), (corner, back, q["height"]), (inner + side * e, back, q["height"])])

    def mini_ramps(self):
        """Lato destro: mini quarter, mini rampa e mini quarter. I due deck hanno anche una rampa
        verso il centro del park, con angoli e coping stondati come all'ingresso (photo2)."""
        m = MINI
        x0, x1 = m["x"]
        y = MINI_Y + MINI_RUN  # bordo del primo mini quarter (rivolto verso l'ingresso)
        for label in ("a", "b"):
            self.platform(f"mini_{label}", (x0, x1), (y, y + m["deck"]), m["height"], m["radius"], {"-y", "+y", "-x"}, m["corner_radius"])
            y += m["deck"] + 2 * MINI_RUN + m["flat"]

    def funbox_profile(self):
        f = FUNBOX
        b, t, h = f["bank"], f["top"], f["height"]
        return [(0.0, 0.0), (b, h), (b + t, h), (2 * b + t, 0.0)]

    def funbox_solid(self, name, col, mat=None):
        """Tronco di piramide: piano in cima, rampe davanti, dietro e a destra, fianco sinistro verticale."""
        f = FUNBOX
        b, t, h = f["bank"], f["top"], f["height"]
        x0, xt = f["x0"], f["x0"] + f["top_width"]
        y0, length = FUNBOX_Y, FUNBOX_LENGTH
        verts = [
            (x0, y0 + b, h), (xt, y0 + b, h), (xt, y0 + b + t, h), (x0, y0 + b + t, h),  # cima
            (x0, y0, 0), (xt + b, y0, 0), (xt + b, y0 + length, 0), (x0, y0 + length, 0),  # base
        ]
        faces = [(0, 1, 2, 3), (4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3), (4, 7, 6, 5)]
        return fix_normals(mesh_object(name, verts, faces, col, mat=mat))

    def funbox(self):
        """Lato sinistro: funbox con ledge curvo, vasca e ledge squadrato verso la recinzione."""
        y0 = FUNBOX_Y
        profile = self.funbox_profile()  # sezione lungo Y (s = Y - y0), usata dai ledge
        self.funbox_solid("funbox", self.visual, self.mats["ramp"])
        collider(self.funbox_solid("COL_funbox", self.collision), "concrete")

        # Accanto al funbox, verso la recinzione: ledge curvo, la "vasca" (il canale basso
        # tra i due ledge) e il ledge squadrato. Entrambi seguono la pendenza del funbox
        # e finiscono con testate verticali nette.
        length = profile[-1][0]
        samples = 32
        curved, square = [], []
        for i in range(samples + 1):
            s = length * i / samples
            # curvo: superficie ammorbidita (media su ±0,75 m), quindi senza spigoli
            soft = sum(surface_height(profile, min(length, max(0.0, s + d / 4))) for d in range(-3, 4)) / 7
            curved.append((s, soft + CURVED_LEDGE["rise"]))
            # squadrato: segue i piani del funbox con spigoli netti
            square.append((s, surface_height(profile, s) + SQUARE_LEDGE["rise"]))
        self.side_ledge("curved_ledge", curved, CURVED_LEDGE["x"], y0)
        self.side_ledge("square_ledge", square, SQUARE_LEDGE["x"], y0)

    def side_ledge(self, name, top, xs, y0):
        """Ledge parallelo al funbox con il profilo superiore `top` [(s, z)]; grindabile sui due spigoli."""
        length = top[-1][0]
        # contorno chiuso lungo il suolo; niente vertici doppi dove il profilo tocca già terra
        outline = list(top)
        if top[-1][1] > 1e-6:
            outline.append((length, 0.0))
        if top[0][1] > 1e-6:
            outline.append((0.0, 0.0))
        x0, x1 = xs
        prism(name, outline, (x0, y0), (x1, y0), (0, 1), self.visual, self.mats["ledge"])
        collider(prism(f"COL_{name}", outline, (x0, y0), (x1, y0), (0, 1), self.collision), "concrete")
        chains = [[(x, y0 + s, z) for (s, z) in top if z > 0.05] for x in (x0, x1)]
        grind_lines(f"GRIND_{name}", chains, self.grind, "concrete", "ledge")

    def hump(self):
        """Tra i due ledge accanto al funbox: bank in salita, avvallamento morbido e bank speculare."""
        hm = HUMP
        b, h, dip, mid = hm["bank"], hm["height"], hm["dip"], hm["middle"]
        profile = [(0.0, 0.0), (b, h)]
        steps = 12
        for i in range(1, steps):
            u = i / steps
            profile.append((b + mid * u, h - (h - dip) * (1 - math.cos(2 * math.pi * u)) / 2))
        profile += [(b + mid, h), (2 * b + mid, 0.0)]
        x0, x1 = hm["x"]
        prism("hump", profile, (x0, FUNBOX_Y), (x1, FUNBOX_Y), (0, 1), self.visual, self.mats["ramp"])
        collider(prism("COL_hump", profile, (x0, FUNBOX_Y), (x1, FUNBOX_Y), (0, 1), self.collision), "concrete")

    def back_wall(self):
        """In fondo: 5 rampe con un unico deck. Da destra: 3 bank (quello centrale con ledge),
        poi un gradino e un quarter con coping e un bank più bassi."""
        w = WALL
        d0, d1 = WALL_DECK_Y
        width = w["width"]
        right = 2.5 * width  # bordo destro della prima rampa
        for i in range(5):
            xa, xb = right - (i + 1) * width, right - i * width
            high = i < 3
            h = w["high"] if high else w["low"]
            if i == 3:
                # base allineata ai bank; in alto curva di più, quindi il coping sta un po' più avanti
                lip = BACK_TOE + run_of(wall_quarter_curve(12))
                self.block(f"back_deck_{i + 1}", (xa, lip, 0), (xb, d1, h))
                self.ramp(f"back_quarter_{i + 1}", (xa, lip), (xb, lip), (0, -1), wall_quarter_curve(12), wall_quarter_curve(6), coping=True)
            else:
                # stessa base per tutti i bank: quelli più bassi hanno il bordo del deck più avanti
                lip = BACK_TOE + w["bank_run"] * h / w["high"]
                self.block(f"back_deck_{i + 1}", (xa, lip, 0), (xb, d1, h))
                self.bank(f"back_bank_{i + 1}", (xa, lip), (xb, lip), (0, -1), h, w["bank_run"] * h / w["high"])
            if i == 1:  # ledge stretto in cima al bank centrale
                lo, hi = (xa + 0.2, d0, h), (xb - 0.2, d0 + 0.3, h + 0.3)
                self.block("back_ledge", lo, hi, mat="ledge")
                grind_lines("GRIND_back_ledge", [[(lo[0], d0, hi[2]), (hi[0], d0, hi[2])]], self.grind, "concrete", "ledge")
        left, rightmost = right - 5 * width, right
        # ringhiere ad angolo: sul fondo e sui due lati, fino all'inizio della rampa
        left_lip = BACK_TOE + w["bank_run"] * w["low"] / w["high"]
        right_lip = BACK_TOE + w["bank_run"]
        self.railing("back_rail", [(left + 0.1, left_lip, w["low"]), (left + 0.1, d1 - 0.1, w["low"]), (right - 3 * width, d1 - 0.1, w["low"])])
        self.railing("back_rail_high", [(right - 3 * width, d1 - 0.1, w["high"]), (rightmost - 0.1, d1 - 0.1, w["high"]), (rightmost - 0.1, right_lip, w["high"])])

    def railing(self, name, pts, height=1.0):
        """Ringhiera lungo una spezzata di tratti paralleli agli assi (anche ad angolo), alla quota z dei punti."""
        post = 0
        for j, ((x0, y0, z), (x1, y1, _)) in enumerate(zip(pts, pts[1:])):
            lo, hi = (min(x0, x1), min(y0, y1)), (max(x0, x1), max(y0, y1))
            box_between(f"{name}_top_{j}", (lo[0] - 0.03, lo[1] - 0.03, z + height - 0.05), (hi[0] + 0.03, hi[1] + 0.03, z + height), self.visual, self.mats["metal"])
            n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 1.5) + 1)
            for i in range(0 if j == 0 else 1, n):  # il montante d'angolo è già quello del tratto prima
                t = i / (n - 1)
                box(f"{name}_post_{post}", (0.05, 0.05, height), (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, z + height / 2), self.visual, self.mats["metal"])
                post += 1
            collider(box_between(f"COL_{name}_{j}", (lo[0] - 0.05, lo[1] - 0.05, z), (hi[0] + 0.05, hi[1] + 0.05, z + height), self.collision), "metal")

    def fence_and_boundary(self):
        """Recinzione a maglie (solo grafica) e muro invisibile poco più in là."""
        x, length, h = SLAB["x"], SLAB["length"], FENCE_HEIGHT
        sides = [((-x, 0), (-x, length)), ((x, 0), (x, length)), ((-x, 0), (x, 0)), ((-x, length), (x, length))]
        for i, (a, b) in enumerate(sides):
            dx, dy = b[0] - a[0], b[1] - a[1]
            span = math.hypot(dx, dy)
            n = int(span / 2.5) + 1
            for k in range(n + 1):
                px, py = a[0] + dx * k / n, a[1] + dy * k / n
                box(f"fence_post_{i}_{k}", (0.06, 0.06, h), (px, py, h / 2), self.context, self.mats["fence_post"])
            mesh_object(f"fence_mesh_{i}", [(a[0], a[1], 0.05), (b[0], b[1], 0.05), (b[0], b[1], h), (a[0], a[1], h)], [(0, 1, 2, 3)], self.context, mat=self.mats["fence"])
        # Muro invisibile appena fuori dalla recinzione (spesso 0,3 m, verso l'esterno)
        t, z0, z1 = 0.3, -1.0, BOUNDARY_HEIGHT
        walls = {
            "left": ((-x - t, -t, z0), (-x, length + t, z1)),
            "right": ((x, -t, z0), (x + t, length + t, z1)),
            "front": ((-x - t, -t, z0), (x + t, 0.0, z1)),
            "back": ((-x - t, length, z0), (x + t, length + t, z1)),
        }
        for label, (lo, hi) in walls.items():
            collider(box_between(f"COL_boundary_{label}", lo, hi, self.collision), "concrete")

    def build(self):
        self.copings = []
        self.slab()
        self.high_quarters()
        self.mini_ramps()
        self.funbox()
        self.hump()
        self.back_wall()
        self.fence_and_boundary()
        grind_lines("GRIND_copings", self.copings, self.grind, "metal", "coping")
        # Oltre i quarter dell'ingresso, così la camera (5 m dietro) parte già dentro la recinzione
        spawn("SPAWN_ingresso", (0.0, FRONT_TOE + 1.2, 0.0), 0.0, self.markers)


def surface_height(profile, s):
    """Altezza della superficie superiore di un profilo (s crescente) nel punto s."""
    for (s0, z0), (s1, z1) in zip(profile, profile[1:]):
        if s0 <= s <= s1 and s1 > s0:
            return z0 + (z1 - z0) * (s - s0) / (s1 - s0)
    return 0.0


def pipe(name, a, b, h, col, mat):
    """Coping: tubo tondo sottile sul bordo della rampa."""
    return tube(name, [(a[0], a[1], h), (b[0], b[1], h)], 0.03, col, mat)


# --- Contesto -----------------------------------------------------------------------
def build_context(col, mats):
    x, length = SLAB["x"], SLAB["length"]
    # Terreno, ghiaia attorno al park, piazzetta dell'ingresso principale
    # quote leggermente diverse per evitare lo z-fighting con la platea (in cima a z = 0)
    box_between("ground", (-400, -400, -0.3), (400, 400, -0.06), col, mats["asphalt"])
    box_between("gravel", (-x - ROAD["gravel"], -12, -0.1), (x + ROAD["gravel"], length + 4, -0.03), col, mats["gravel"])
    box_between("plaza", (-6, -12, -0.1), (6, -0.05, -0.01), col, mats["bricks"])
    for bx in (-3.0, 3.0):
        box(f"bench_{bx}", (1.8, 0.5, 0.45), (bx, -5.0, 0.225), col, mats["ledge"])

    # Due strade lungo il park (Via Nazariantz Hrand), marciapiedi, auto parcheggiate
    for side in (-1, 1):
        edge = x + ROAD["gravel"]
        curb_lo, curb_hi = sorted((side * edge, side * (edge + 0.2)))
        box_between(f"curb_{side}", (curb_lo, -300, 0), (curb_hi, 300, 0.15), col, mats["ledge"])
        walk_in, walk_out = edge + ROAD["width"], edge + ROAD["width"] + ROAD["sidewalk"]
        lo, hi = sorted((side * walk_in, side * walk_out))
        box_between(f"sidewalk_{side}", (lo, -300, 0), (hi, 300, 0.15), col, mats["sidewalk"])
        car_x = side * (walk_in - 1.1)
        y = -280.0
        while y < 280:
            if rng.random() < 0.8:
                car(f"car_{side}_{int(y)}", (car_x, y), col, mats)
            y += 5.0 + rng.random() * 1.5

    wall_x = -(x + ROAD["gravel"] + ROAD["width"] + ROAD["sidewalk"])
    cemetery(wall_x, col, mats)
    city_side(-wall_x, col, mats)
    bridge(col, mats)


def car(name, pos, col, mats):
    x, y = pos
    color = mats[rng.choice(["car_white", "car_grey", "car_dark", "car_blue", "car_red"])]
    box(f"{name}_body", (1.75, 4.0, 0.75), (x, y, 0.55), col, color)
    box(f"{name}_cabin", (1.6, 2.1, 0.6), (x, y - 0.2, 1.2), col, mats["glass"])


def cemetery(wall_x, col, mats):
    """Lato cimitero: muro alto con l'onda in rilievo, cipressi, blocchi dei loculi."""
    box_between("cemetery_wall", (wall_x - 0.4, -300, 0), (wall_x, 300, 3.5), col, mats["wall"])
    y = -290.0
    while y < 290:
        h = 11 + rng.random() * 6
        cypress(f"cypress_{int(y)}", (wall_x - 2.5 - rng.random() * 2, y), h, col, mats)
        y += 2.5 + rng.random() * 2.5
    for i in range(70):
        cx = wall_x - 12 - rng.random() * 260
        cy = -300 + rng.random() * 600
        w, d, h = 6 + rng.random() * 14, 6 + rng.random() * 20, 3 + rng.random() * 6
        box(f"tomb_block_{i}", (w, d, h), (cx, cy, h / 2), col, mats["tomb"])
    for i in range(90):
        cypress(f"cypress_in_{i}", (wall_x - 10 - rng.random() * 250, -300 + rng.random() * 600), 9 + rng.random() * 8, col, mats)


def cypress(name, pos, height, col, mats):
    x, y = pos
    r = 0.8 + height * 0.05
    sides = 6
    verts = [(x, y, height)]
    # tre anelli: (frazione dell'altezza, raggio relativo)
    for frac, rel in ((0.08, 0.7), (0.35, 1.0), (0.75, 0.7)):
        for k in range(sides):
            a = 2 * math.pi * k / sides
            verts.append((x + math.cos(a) * r * rel, y + math.sin(a) * r * rel, height * frac))
    faces = []
    for ring in range(2):
        a0, a1 = 1 + ring * sides, 1 + (ring + 1) * sides
        for k in range(sides):
            faces.append((a0 + k, a0 + (k + 1) % sides, a1 + (k + 1) % sides, a1 + k))
    top = 1 + 2 * sides
    for k in range(sides):
        faces.append((top + k, top + (k + 1) % sides, 0))
    faces.append(tuple(range(sides, 0, -1)))
    mesh_object(name, verts, faces, col, mat=mats["cypress"])
    box(f"{name}_trunk", (0.25, 0.25, height * 0.1), (x, y, height * 0.05), col, mats["trunk"])


def city_side(wall_x, col, mats):
    """Lato città: muretto con recinzione, due spiazzi abbandonati, palazzi e la città."""
    box_between("lot_wall", (wall_x, -300, 0), (wall_x + 0.3, 300, 0.9), col, mats["wall"])
    box_between("lot_fence", (wall_x + 0.1, -300, 0.9), (wall_x + 0.15, 300, 2.4), col, mats["fence"])
    box_between("lot_concrete", (wall_x, -60, -0.1), (wall_x + 55, 10, -0.03), col, mats["sidewalk"])
    box_between("lot_dirt", (wall_x, 10, -0.1), (wall_x + 55, 80, -0.03), col, mats["dirt"])
    # edificio lungo per uffici dietro gli spiazzi, palazzi bianchi e rosa
    box_between("office", (wall_x + 60, -90, 0), (wall_x + 80, 20, 20), col, mats["building_white"])
    for i in range(160):
        bx = wall_x + 90 + rng.random() * 300
        by = -350 + rng.random() * 700
        h = 12 + rng.random() * 22
        w, d = 12 + rng.random() * 18, 12 + rng.random() * 24
        tint = mats[rng.choice(["building_white", "building_white", "building_pink", "building_beige"])]
        box(f"building_{i}", (w, d, h), (bx, by, h / 2), col, tint)


def bridge(col, mats):
    """Ponte Adriatico: impalcato in acciaio su pile tonde, spalla in fondo al park, pilone strallato lontano."""
    b = BRIDGE
    half = b["width"] / 2
    y0, y1 = b["y"]
    z = b["underside"]
    box_between("bridge_deck", (-half, y0, z), (half, y1, z + 0.6), col, mats["bridge"])
    for side in (-1, 1):
        # barriere antirumore arancioni sui bordi
        lo, hi = sorted((side * half, side * (half - 0.3)))
        box_between(f"bridge_barrier_{side}", (lo, y0, z + 0.6), (hi, y1, z + 3.0), col, mats["barrier"])
        # travi principali
        gx = side * b["girder_x"]
        box_between(f"bridge_girder_{side}", (gx - 0.4, y0, z - b["girder_depth"]), (gx + 0.4, y1, z), col, mats["bridge"])
        # travi di bordo
        ex = side * (half - 0.5)
        box_between(f"bridge_edge_{side}", (ex - 0.2, y0, z - 1.0), (ex + 0.2, y1, z), col, mats["bridge"])
    # traversi ogni 4 m
    y = y0
    while y < y1:
        box_between(f"bridge_cross_{int(y)}", (-half + 0.5, y - 0.15, z - 1.2), (half - 0.5, y + 0.15, z - 0.9), col, mats["bridge_steel"])
        y += 4.0
    # pile
    for py in PIER_ROWS:
        for side in (-1, 1):
            pier(f"pier_{int(py)}_{side}", (side * b["girder_x"], py), z - b["girder_depth"], col, mats)
    # spalla dietro l'ingresso secondario e rilevato che scende
    a0, a1 = ABUTMENT_Y
    box_between("abutment", (-half - 1, a0, 0), (half + 1, a1, z + 0.6), col, mats["wall"])
    prism("embankment", [(0.0, 0.0), (0.0, z + 0.6), (120.0, 0.0)], (-half - 1, a1), (half + 1, a1), (0, 1), col, mats["wall"])
    # pilone strallato in lontananza (riferimento visivo verso sud)
    py = y0 - 20
    prism("pylon", [(-2.0, 0.0), (2.0, 0.0), (10.0, 85.0), (7.0, 85.0)], (-1.5, py), (1.5, py), (0, -1), col, mats["building_white"])
    box_between("bridge_far", (-half, py - 200, z), (half, y0, z + 0.6), col, mats["bridge"])


def pier(name, pos, top, col, mats):
    x, y = pos
    r, sides = 0.9, 12
    verts = []
    for z in (0.0, top):
        for k in range(sides):
            a = 2 * math.pi * k / sides
            verts.append((x + math.cos(a) * r, y + math.sin(a) * r, z))
    faces = [(k, (k + 1) % sides, sides + (k + 1) % sides, sides + k) for k in range(sides)]
    faces.append(tuple(range(sides + sides - 1, sides - 1, -1)))
    mesh_object(name, verts, faces, col, mat=mats["pier"])


# --- Main ----------------------------------------------------------------------------
def materials():
    mats = _materials()
    mats["fence"].use_backface_culling = False  # rete visibile da entrambi i lati (doubleSided)
    return mats


def _materials():
    m = material
    return {
        "slab": m("slab", (0.58, 0.58, 0.56), roughness=0.9),
        "ramp": m("ramp", (0.66, 0.66, 0.64), roughness=0.85),
        "ledge": m("ledge", (0.75, 0.74, 0.7), roughness=0.85),
        # Metalli non metallici nel greybox: senza mappa d'ambiente nel gioco risulterebbero neri.
        "metal": m("metal", (0.55, 0.57, 0.6), roughness=0.4),
        "fence": m("fence", (0.45, 0.47, 0.48), roughness=0.6, alpha=0.25),
        "fence_post": m("fence_post", (0.4, 0.42, 0.43), roughness=0.5),
        "asphalt": m("asphalt", (0.27, 0.27, 0.28), roughness=0.95),
        "gravel": m("gravel", (0.72, 0.7, 0.66), roughness=1.0),
        "bricks": m("bricks", (0.6, 0.55, 0.5), roughness=0.95),
        "sidewalk": m("sidewalk", (0.62, 0.6, 0.57), roughness=0.95),
        "dirt": m("dirt", (0.5, 0.45, 0.33), roughness=1.0),
        "wall": m("wall", (0.86, 0.84, 0.78), roughness=0.9),
        "tomb": m("tomb", (0.9, 0.89, 0.86), roughness=0.9),
        "cypress": m("cypress", (0.1, 0.22, 0.12), roughness=1.0),
        "trunk": m("trunk", (0.3, 0.22, 0.15), roughness=1.0),
        "building_white": m("building_white", (0.9, 0.9, 0.88), roughness=0.9),
        "building_pink": m("building_pink", (0.88, 0.7, 0.66), roughness=0.9),
        "building_beige": m("building_beige", (0.85, 0.78, 0.64), roughness=0.9),
        "bridge": m("bridge", (0.85, 0.83, 0.76), roughness=0.7),
        "bridge_steel": m("bridge_steel", (0.78, 0.77, 0.72), roughness=0.6),
        "barrier": m("barrier", (0.85, 0.35, 0.22), roughness=0.6),
        "pier": m("pier", (0.82, 0.81, 0.77), roughness=0.9),
        "glass": m("glass", (0.2, 0.24, 0.28), roughness=0.2),
        "car_white": m("car_white", (0.88, 0.88, 0.88), roughness=0.4),
        "car_grey": m("car_grey", (0.5, 0.52, 0.55), roughness=0.4),
        "car_dark": m("car_dark", (0.12, 0.13, 0.15), roughness=0.4),
        "car_blue": m("car_blue", (0.15, 0.25, 0.5), roughness=0.4),
        "car_red": m("car_red", (0.6, 0.12, 0.1), roughness=0.4),
    }


def scale_world(factor: float) -> None:
    """Scala tutta la scena attorno all'origine, direttamente nei vertici (scala degli oggetti = 1, ADR 0004)."""
    matrix = Matrix.Scale(factor, 4)
    for obj in bpy.data.objects:
        if obj.type == "MESH":
            obj.data.transform(matrix)
        obj.location = obj.location * factor


def main() -> None:
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    out_dir = os.path.abspath(args[0] if args else "assets-src/locations/tombstoned")
    os.makedirs(out_dir, exist_ok=True)

    reset_scene()
    cols = tuple(collection(n) for n in ("visual", "collision", "grind", "markers", "context"))
    mats = materials()
    Park(cols, mats).build()
    build_context(cols[4], mats)
    scale_world(WORLD_SCALE)
    # Meno draw call: grafica unita per materiale (park e contesto separati)
    join_by_material(cols[0], "park")
    join_by_material(cols[4], "context")

    blend_path = os.path.join(out_dir, "tombstoned.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[build] salvato {blend_path}")
    export_glb(os.path.join(out_dir, "export", "tombstoned.glb"))


if __name__ == "__main__":
    main()
