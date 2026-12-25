"""Tombstoned Skatepark (Bari, sotto il Ponte Adriatico) e il suo contesto, con la grafica finita.

Ricostruzione "simile" dalle foto e dalla descrizione del posto: le misure sono stimate
(nessun rilievo). Scena a tre livelli di dettaglio (ADR 0008):
- park: 3D completo, collisioni e linee di grind;
- contesto vicino (ponte, recinzioni, strade, muro del cimitero, auto, cipressi): 3D semplicissimo, senza collisioni;
- città lontana: blocchi semplici (in seguito sostituiti da uno sfondo).

Colori, riquadri dei graffiti e rete sono in scripts/assets/tombstoned.style.json, letto anche dallo
script che disegna le immagini (scripts/assets/tombstoned-images.ts). La grafica esce già unita in poche
mesh, con i colori nei vertici: il gioco la carica così com'è. Collisioni e linee di grind non dipendono
dalla grafica: un test controlla che restino quelle su cui è tarata la pattinata.

Assi: X attraverso il park (-X = lato cimitero), Y lungo il park
(0 = ingresso principale, verso +Y l'ingresso secondario sotto la spalla del ponte), Z in alto.

Uso:
    blender -b --factory-startup --python scripts/blender/build_tombstoned.py -- <cartella-output>

Scrive <cartella-output>/tombstoned.blend e <cartella-output>/export/tombstoned.glb.
"""

import json
import math
import os
import random
import sys
from typing import Callable, NamedTuple

import bpy
from mathutils import Matrix

sys.path.append(os.path.dirname(__file__))
from export import export_glb  # noqa: E402
from finitura import WHITE, Batch, corners_of, linear_color, smooth, vertex_color_material  # noqa: E402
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
    material,
    mesh_object,
    prism,
    quarter_curve,
    reset_scene,
    revolve,
    run_of,
    smooth_quarter_curve,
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
HIGH_QUARTER = {"height": 1.6, "radius": 2.4, "deck_x": (6.0, 11.0), "deck_depth": 8.0, "corner_radius": 1.0}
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

# Dietro l'ingresso secondario, tra la recinzione di fondo e la spalla del ponte: prima un piazzale
# di mattoni, poi un rettangolo di brecciolino largo quanto il muro e attaccato al muro
# (foto altro-ingresso-skatepark-da-cimitero-).
BEHIND = {"bricks": 4.0, "gravel": 2.0}
ABUTMENT_Y = (SLAB["length"] + BEHIND["bricks"] + BEHIND["gravel"], SLAB["length"] + BEHIND["bricks"] + BEHIND["gravel"] + 8.0)
BRIDGE = {"width": 26.0, "underside": 8.0, "girder_x": 6.5, "girder_depth": 1.8, "y": (-260.0, ABUTMENT_Y[0])}
PIER_RADIUS = 0.9
# Ringhiere delle rampe, come quelle dei balconi: corrimano, traverso in basso e bacchette verticali (solo grafica).
RAILING = {"bar": 0.022, "spacing": 0.13, "bottom": 0.1}
PIER_ROWS = [-2.0 - 35.0 * k for k in range(8)]  # la prima fila poco davanti alla recinzione d'ingresso

ROAD = {"gravel": 3.0, "width": 7.0, "sidewalk": 2.0}  # dal bordo della platea verso l'esterno
# Isola di brecciolino attorno al park, chiusa da un cordolo di cemento basso. Davanti all'ingresso
# principale il cordolo curva a semicerchio (da `round_start`): la strada ci gira attorno per fare
# inversione e tornare alla rotatoria (foto ingresso-skatepark-da-lato-opposto-cimitero). Dall'altra parte
# il cordolo finisce contro il muro della spalla del ponte, che ha i fianchi sulla sua stessa linea
# (foto altro-ingresso-skatepark-da-lato-opposto-cimitero).
ISLAND = {"half_width": SLAB["x"] + ROAD["gravel"], "round_start": 0.0, "curb_width": 0.6, "curb_height": 0.15, "far_y": ABUTMENT_Y[0]}
# Davanti all'ingresso principale, oltre la punta dell'isola (foto esterno-avanti-ingresso-1 e -2, separatore):
# la strada d'inversione gira attorno alla punta; poi uno spartitraffico di brecciolino a "osso" che va da
# una strada laterale all'altra (estremità larghe e piatte con gli angoli arrotondati, lati lunghi curvi
# verso l'interno, stretto in mezzo, speculare a destra e a sinistra); poi una seconda strada d'inversione
# uguale alla prima, attorno alla punta tonda dell'isola dei due mezzi campi da basket recintati.
FRONT = {"road": 7.0, "separator": 4.5, "island_end": -76.0}
COURT = {"x": 11.0, "y": (-40.5, -57.0), "fence_height": 4.0, "hoop_x": 5.5}
# Suddivisioni delle curve. Quelle della grafica si possono cambiare; quelle di collisioni e grind no.
SEGMENTS = {"visual": 20, "wall_visual": 12, "collision": 8, "wall_collision": 6, "corner_visual": 12, "corner_collision": 4, "corner_grind": 6, "pier": 32}

with open(os.path.join(os.path.dirname(__file__), "../assets/tombstoned.style.json"), encoding="utf-8") as style_file:
    STYLE = json.load(style_file)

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
            pipe(f"{name}_coping", a, b, h, self.visual, self.mats["coping"])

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
            self.ramp(f"{name}_{key}", a, b, n, smooth_quarter_curve(height, radius, SEGMENTS["visual"]), quarter_curve(height, radius, SEGMENTS["collision"]), coping=False)

        # Angoli stondati: la curva del quarter ruotata attorno al centro dell'arco
        for i in range(4):
            if not rounded[i]:
                continue
            _, (a0, a1) = arc(i, 1)
            lo, hi = min(a0, a1), max(a0, a1)
            visual_curve = smooth_quarter_curve(height, radius, SEGMENTS["visual"])
            collision_curve = quarter_curve(height, radius, SEGMENTS["collision"])
            for target, profile, steps, prefix in ((self.visual, visual_curve, SEGMENTS["corner_visual"], ""), (self.collision, collision_curve, SEGMENTS["corner_collision"], "COL_")):
                curve = [(0.0, height)] + [(rc + s, z) for (s, z) in profile]
                obj = revolve(f"{prefix}{name}_corner_{i}", curve, center(i), lo, hi, steps, target, self.mats["ramp"] if not prefix else None)
                if prefix:
                    collider(obj, "concrete")

        # Coping: catene continue lungo i lati con quarter, attraverso gli angoli stondati
        start = next((i for i in range(4) if i in lips and not rounded[i - 1]), next(iter(lips)))

        def coping_chains(steps):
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
                    chain += arc(i, steps)[0][1:-1]
                else:
                    chains.append(chain)
                    chain = []
            if chain:
                chains.append(chain)
            return [[(x, y, height) for (x, y) in pts] for pts in chains]

        for j, pts in enumerate(coping_chains(SEGMENTS["corner_visual"])):
            tube(f"{name}_coping_{j}", pts, 0.03, self.visual, self.mats["coping"])
        self.copings += coping_chains(SEGMENTS["corner_grind"])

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
                self.ramp(f"back_quarter_{i + 1}", (xa, lip), (xb, lip), (0, -1), wall_quarter_curve(SEGMENTS["wall_visual"]), wall_quarter_curve(SEGMENTS["wall_collision"]), coping=True)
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
        """Ringhiera a bacchette lungo una spezzata di tratti paralleli agli assi (anche ad angolo), alla quota z dei punti."""
        rl = RAILING
        post = 0
        for j, ((x0, y0, z), (x1, y1, _)) in enumerate(zip(pts, pts[1:])):
            lo, hi = (min(x0, x1), min(y0, y1)), (max(x0, x1), max(y0, y1))
            box_between(f"{name}_top_{j}", (lo[0] - 0.03, lo[1] - 0.03, z + height - 0.05), (hi[0] + 0.03, hi[1] + 0.03, z + height), self.visual, self.mats["metal"])
            low = z + rl["bottom"]
            box_between(f"{name}_bottom_{j}", (lo[0] - 0.015, lo[1] - 0.015, low - 0.03), (hi[0] + 0.015, hi[1] + 0.015, low), self.visual, self.mats["metal"])
            length = math.hypot(x1 - x0, y1 - y0)
            n = max(2, int(length / 1.5) + 1)
            # bacchette a passo uguale tra un montante e l'altro
            per_gap = max(1, round(length / (n - 1) / rl["spacing"]))
            bars = per_gap * (n - 1)
            for i in range(1, bars):
                if i % per_gap == 0:
                    continue  # qui c'è il montante
                t = i / bars
                top = z + height - 0.05
                box(f"{name}_bar_{j}_{i}", (rl["bar"], rl["bar"], top - low), (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, (low + top) / 2), self.visual, self.mats["metal"])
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
    # Terreno e isola di brecciolino con il cordolo
    # quote leggermente diverse per evitare lo z-fighting con la platea (in cima a z = 0)
    box_between("ground", (-400, -400, -0.3), (400, 400, -0.06), col, mats["asphalt"])
    isl = ISLAND
    inside = isl["half_width"] - isl["curb_width"]
    extrude_up("gravel", island_outline(inside, far=length), -0.1, -0.03, col, mats["gravel"])
    bricks_end = length + BEHIND["bricks"]
    box_between("bricks_behind", (-inside, length, -0.1), (inside, bricks_end, -0.01), col, mats["bricks"])
    box_between("gravel_behind", (-inside, bricks_end, -0.1), (inside, ABUTMENT_Y[0], -0.03), col, mats["gravel"])
    outer, inner = island_outline(isl["half_width"]), island_outline(inside)
    extrude_up("island_curb", outer + inner[::-1], -0.1, isl["curb_height"], col, mats["ledge"])
    # Davanti all'ingresso principale (zoom-ingresso-principale): guardando l'ingresso da fuori, la panchina
    # a sinistra è parallela all'ingresso, quella a destra perpendicolare, tutte e due su un rettangolo
    # di mattoni che parte dalla recinzione e finisce subito dopo le panchine. Un bidone tondo è attaccato
    # alla recinzione, dal lato della panchina sinistra.
    bench_y = -2.0
    box_between("bricks_benches", (-4.5, bench_y - 1.2, -0.1), (4.5, 0.0, -0.01), col, mats["bricks"])
    bench("bench_left", (-3.0, bench_y), along_x=True, col=col, mat=mats["ledge"])
    bench("bench_right", (3.0, bench_y), along_x=False, col=col, mat=mats["ledge"])
    bin_outline = [(-3.6 + 0.3 * math.cos(2 * math.pi * k / 16), -0.35 + 0.3 * math.sin(2 * math.pi * k / 16)) for k in range(16)]
    trash_bin = extrude_up("trash_bin", bin_outline, 0.0, 0.9, col, mats["bin"])
    for poly in trash_bin.data.polygons[2:]:  # fianco liscio, coperchio e fondo piatti
        poly.use_smooth = True

    # Due strade lungo il park (Via Nazariantz Hrand), marciapiedi, auto parcheggiate
    for side in (-1, 1):
        edge = x + ROAD["gravel"]
        walk_in, walk_out = edge + ROAD["width"], edge + ROAD["width"] + ROAD["sidewalk"]
        lo, hi = sorted((side * walk_in, side * walk_out))
        box_between(f"sidewalk_{side}", (lo, -300, 0), (hi, 300, 0.15), col, mats["sidewalk"])
        car_x = side * (walk_in - 1.1)
        y = -280.0
        while y < 280:
            if rng.random() < 0.8:
                car(f"car_{side}_{int(y)}", (car_x, y), col, mats, forward=side)  # nel senso di marcia (si guida a destra)
            y += 5.0 + rng.random() * 1.5

    wall_x = -(x + ROAD["gravel"] + ROAD["width"] + ROAD["sidewalk"])
    cemetery(wall_x, col, mats)
    city_side(-wall_x, col, mats)
    front_of_entrance(col, mats)
    bridge(col, mats)


def inset(poly, d):
    """Poligono rientrato di d verso l'interno (spigoli a punta di lancia: ok per offset piccoli)."""
    n = len(poly)
    area = sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))
    sign = 1 if area > 0 else -1

    def normal(p, q):
        dx, dy = q[0] - p[0], q[1] - p[1]
        length = math.hypot(dx, dy) or 1.0
        return (-dy * sign / length, dx * sign / length)

    out = []
    for i in range(n):
        n0, n1 = normal(poly[i - 1], poly[i]), normal(poly[i], poly[(i + 1) % n])
        k = d / max(1 + n0[0] * n1[0] + n0[1] * n1[1], 1e-3)
        out.append((poly[i][0] + (n0[0] + n1[0]) * k, poly[i][1] + (n0[1] + n1[1]) * k))
    # vicino alle punte i vertici rientrati possono scavalcarsi: si tolgono quelli che invertono un lato
    pairs = list(zip(poly, out))
    changed = True
    while changed and len(pairs) > 3:
        changed = False
        for i in range(len(pairs)):
            (a, a2), (b, b2) = pairs[i], pairs[(i + 1) % len(pairs)]
            if (b[0] - a[0]) * (b2[0] - a2[0]) + (b[1] - a[1]) * (b2[1] - a2[1]) < 0:
                del pairs[(i + 1) % len(pairs)]
                changed = True
                break
    return [o for _, o in pairs]


def curbed_island(name, poly, col, mats, fill="gravel", inner=None):
    """Isola spartitraffico: cordolo di cemento lungo il bordo e riempimento (brecciolino) dentro.
    `inner` è il bordo del riempimento, se calcolato a parte (altrimenti il poligono rientrato)."""
    isl = ISLAND
    extrude_up(f"{name}_curb", poly, -0.1, isl["curb_height"], col, mats["ledge"])
    fill_poly = inner if inner is not None else inset(poly, isl["curb_width"])
    extrude_up(f"{name}_fill", fill_poly, 0.0, isl["curb_height"] + 0.01, col, mats[fill])


def fence_rect(name, x0, x1, y0, y1, height, col, mats, spacing=3.0):
    """Recinzione rettangolare: rete (pannelli semitrasparenti) su pali."""
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for i, (a, b) in enumerate(zip(corners, corners[1:] + corners[:1])):
        lo = (min(a[0], b[0]) - 0.01, min(a[1], b[1]) - 0.01, 0.0)
        hi = (max(a[0], b[0]) + 0.01, max(a[1], b[1]) + 0.01, height)
        box_between(f"{name}_mesh_{i}", lo, hi, col, mats["fence"])
        span = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, round(span / spacing))
        for k in range(n):
            t = k / n
            box(f"{name}_post_{i}_{k}", (0.08, 0.08, height), (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, height / 2), col, mats["fence_post"])


def circle_arc(center, r, a0, a1, steps=32):
    cx, cy = center
    return [(cx + r * math.cos(a0 + (a1 - a0) * k / steps), cy + r * math.sin(a0 + (a1 - a0) * k / steps)) for k in range(steps + 1)]


def subdivide(poly, max_len=1.0):
    """Spezza i lati lunghi di un poligono chiuso in tratti di al massimo max_len."""
    out = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        n = max(1, math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / max_len))
        out += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
    return out


def chaikin(poly, iterations=3):
    """Arrotonda gli spigoli di un poligono chiuso (taglio degli angoli di Chaikin)."""
    for _ in range(iterations):
        out = []
        for a, b in zip(poly, poly[1:] + poly[:1]):
            out += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]), (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
        poly = out
    return poly


def front_of_entrance(col, mats):
    """Strada d'inversione, spartitraffico a osso, seconda strada d'inversione e isola dei campi da basket."""
    f = FRONT
    w = ISLAND["half_width"]  # le strade laterali iniziano qui
    r1 = w + f["road"]  # bordo esterno delle due strade d'inversione
    y_court = -(2 * r1 + f["separator"])  # centro della punta tonda dell'isola dei campi

    def bone(r, half_width):
        """Contorno dello spartitraffico: archi attorno alle due punte (raggio r), estremità piatte a ±half_width."""
        a = math.acos(half_width / r)
        north = circle_arc((0.0, 0.0), r, math.pi + a, 2 * math.pi - a, 24)  # attorno alla punta del park
        south = circle_arc((0.0, y_court), r, a, math.pi - a, 24)  # attorno alla punta dell'isola dei campi
        return chaikin(subdivide(north + south, 1.5), 2)

    cw = ISLAND["curb_width"]
    curbed_island("separator", bone(r1, w), col, mats, inner=bone(r1 + cw, w - cw))

    tip = circle_arc((0.0, y_court), w, 0.0, math.pi)
    curbed_island("court_island", tip + [(-w, f["island_end"]), (w, f["island_end"])], col, mats)

    c = COURT
    (cy0, cy1), cx = c["y"], c["x"]
    box_between("court", (-cx, cy1, 0.0), (cx, cy0, ISLAND["curb_height"] + 0.03), col, mats["court"])
    fence_rect("court_fence", -cx, cx, cy1, cy0, c["fence_height"], col, mats)
    for hx in (-c["hoop_x"], c["hoop_x"]):  # due mezzi campi affiancati, canestri verso l'ingresso del park
        base = cy1 + 0.6
        box(f"hoop_post_{hx}", (0.15, 0.15, 3.3), (hx, base, 1.65), col, mats["hoop"])
        box(f"hoop_arm_{hx}", (0.1, 1.0, 0.1), (hx, base + 0.5, 3.2), col, mats["hoop"])
        box(f"hoop_board_{hx}", (1.8, 0.05, 1.05), (hx, base + 1.0, 3.35), col, mats["car_white"])


def bench(name, center, along_x, col, mat, length=1.8, depth=0.5, height=0.45, seat=0.1, leg=0.25):
    """Panchina di cemento vuota al centro (foto panchina): una lastra di seduta su due blocchi alle estremità."""
    cx, cy = center

    def part(suffix, offset, size_along, z0, z1):
        sx, sy = (size_along, depth) if along_x else (depth, size_along)
        ox, oy = (offset, 0.0) if along_x else (0.0, offset)
        box_between(f"{name}_{suffix}", (cx + ox - sx / 2, cy + oy - sy / 2, z0), (cx + ox + sx / 2, cy + oy + sy / 2, z1), col, mat)

    part("seat", 0.0, length, height - seat, height)
    for side, label in ((-1, "a"), (1, "b")):
        part(f"leg_{label}", side * (length - leg) / 2, leg, 0.0, height - seat)


def island_outline(half_width, far=None, steps=40):
    """Bordo dell'isola in pianta, a distanza `half_width` dall'asse: lungo il lato del cimitero
    fino all'inizio della curva, semicerchio davanti all'ingresso principale, poi lungo il lato città
    fino a `far` (di solito il muro della spalla)."""
    y0, far = ISLAND["round_start"], ISLAND["far_y"] if far is None else far
    arc = [
        (half_width * math.cos(math.pi * (1 + k / steps)), y0 + half_width * math.sin(math.pi * (1 + k / steps)))
        for k in range(steps + 1)
    ]
    return [(-half_width, far), *arc, (half_width, far)]


# Auto parcheggiate: tre sagome viste di lato (s dal retro al muso, z da terra). La carrozzeria arriva
# alla linea dei finestrini, sopra c'è l'abitacolo vetrato con il tetto; ruote tonde sotto.
CAR_MODELS = {
    "utilitaria": {
        "length": 3.9, "wheels": (0.65, 3.2), "wheel_radius": 0.3,
        "body": [(0.05, 0.22), (0.0, 0.4), (0.0, 0.95), (2.75, 0.95), (3.7, 0.82), (3.9, 0.68), (3.9, 0.38), (3.8, 0.22)],
        "glass": [(0.08, 0.94), (0.3, 1.42), (2.1, 1.45), (2.85, 0.94)],
    },
    "berlina": {
        "length": 4.5, "wheels": (0.8, 3.65), "wheel_radius": 0.31,
        "body": [(0.05, 0.22), (0.0, 0.4), (0.0, 0.8), (0.15, 0.9), (1.0, 0.93), (3.3, 0.95), (4.25, 0.84), (4.5, 0.7), (4.5, 0.38), (4.4, 0.22)],
        "glass": [(0.95, 0.92), (1.55, 1.4), (2.75, 1.42), (3.35, 0.94)],
    },
    "suv": {
        "length": 4.4, "wheels": (0.8, 3.55), "wheel_radius": 0.36,
        "body": [(0.05, 0.28), (0.0, 0.45), (0.0, 1.05), (3.3, 1.05), (4.2, 0.95), (4.4, 0.8), (4.4, 0.45), (4.3, 0.28)],
        "glass": [(0.05, 1.04), (0.2, 1.62), (2.6, 1.65), (3.35, 1.04)],
    },
}
CAR_WIDTH = {"body": 1.75, "glass": 1.6, "roof": 1.64, "wheel": 0.2}
car_rng = random.Random(7)  # generatore a parte: non cambia la disposizione casuale del resto del contesto


def car(name, pos, col, mats, forward=1):
    """Auto parcheggiata lungo Y, con il muso verso +Y (forward = 1) o verso -Y (forward = -1)."""
    x, y = pos
    color = mats[rng.choice(["car_white", "car_grey", "car_dark", "car_blue", "car_red"])]
    model = CAR_MODELS[car_rng.choice(list(CAR_MODELS))]
    rear = y - forward * model["length"] / 2
    normal = (0, forward)

    def across(width):
        return (x - width / 2, rear), (x + width / 2, rear)

    prism(f"{name}_body", model["body"], *across(CAR_WIDTH["body"]), normal, col, color)
    prism(f"{name}_glass", model["glass"], *across(CAR_WIDTH["glass"]), normal, col, mats["glass"])
    (s1, z1), (s2, z2) = model["glass"][1], model["glass"][2]
    roof = [(s1 + 0.05, z1 - 0.05), (s2 - 0.05, z2 - 0.05), (s2, z2 + 0.02), (s1, z1 + 0.02)]
    prism(f"{name}_roof", roof, *across(CAR_WIDTH["roof"]), normal, col, color)
    r, w = model["wheel_radius"], CAR_WIDTH["wheel"]
    for i, s in enumerate(model["wheels"]):
        for side in (-1, 1):
            wx = x + side * (CAR_WIDTH["body"] / 2 + 0.02 - w / 2)
            wheel(f"{name}_wheel_{i}_{side}", (wx, rear + forward * s, r), r, w, col, mats["tire"])


def wheel(name, center, radius, width, col, mat, sides=12):
    """Ruota: cilindro con l'asse lungo X, fianco liscio."""
    cx, cy, cz = center
    ring = [(cy + radius * math.cos(2 * math.pi * k / sides), cz + radius * math.sin(2 * math.pi * k / sides)) for k in range(sides)]
    verts = [(cx - width / 2, py, pz) for py, pz in ring] + [(cx + width / 2, py, pz) for py, pz in ring]
    sides_faces = [(k, (k + 1) % sides, sides + (k + 1) % sides, sides + k) for k in range(sides)]
    caps = [tuple(range(sides - 1, -1, -1)), tuple(range(sides, 2 * sides))]
    obj = fix_normals(mesh_object(name, verts, sides_faces + caps, col, mat=mat))
    for poly in obj.data.polygons[:sides]:
        poly.use_smooth = True
    return obj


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
    # i fianchi della spalla sono sulla linea esterna del cordolo, che finisce proprio contro il muro
    wall = ISLAND["half_width"]
    box_between("abutment", (-wall, a0, 0), (wall, a1, z + 0.6), col, mats["wall"])
    prism("embankment", [(0.0, 0.0), (0.0, z + 0.6), (120.0, 0.0)], (-wall, a1), (wall, a1), (0, 1), col, mats["wall"])
    # pilone strallato in lontananza (riferimento visivo verso sud)
    py = y0 - 20
    prism("pylon", [(-2.0, 0.0), (2.0, 0.0), (10.0, 85.0), (7.0, 85.0)], (-1.5, py), (1.5, py), (0, -1), col, mats["building_white"])
    box_between("bridge_far", (-half, py - 200, z), (half, y0, z + 0.6), col, mats["bridge"])


def pier(name, pos, top, col, mats):
    x, y = pos
    r, sides = PIER_RADIUS, SEGMENTS["pier"]
    verts = []
    for z in (0.0, top):
        for k in range(sides):
            a = 2 * math.pi * k / sides
            verts.append((x + math.cos(a) * r, y + math.sin(a) * r, z))
    faces = [(k, (k + 1) % sides, sides + (k + 1) % sides, sides + k) for k in range(sides)]
    faces.append(tuple(range(sides + sides - 1, sides - 1, -1)))
    obj = mesh_object(name, verts, faces, col, mat=mats["pier"])
    for poly in obj.data.polygons[:sides]:
        poly.use_smooth = True


# --- Grafica finita ----------------------------------------------------------------------
# Gruppi in cui si unisce la grafica: poche mesh, quindi poche draw call.
FAR = {"tomb", "building_white", "building_pink", "building_beige"}
GROUND = {"asphalt", "gravel", "bricks", "sidewalk", "dirt", "court"}
# L'esportatore ordina gli oggetti per nome e il gioco li disegna in quell'ordine: il numero nel nome mette
# prima le cose vicine, così la scheda grafica salta i pixel lontani che restano coperti.
DRAW_ORDER = ("park", "graffiti", "structure", "ground", "far", "fence")
SHADOWS = {"ground": "receive", "far": "none"}  # le altre mesh proiettano e ricevono ombra (ADR 0004)
SMOOTH_ANGLE = 10.0  # sotto questo angolo due facce del park sono la stessa curva (il funbox ha spigoli da 14°)


class Painted(NamedTuple):
    """Zona dipinta: i pezzi (nome esatto), le loro facce (normale n) e dove cade il punto p sul riquadro
    (0..1, dal basso a sinistra)."""

    pieces: tuple
    covers: Callable
    locate: Callable


FUNBOX_EDGE = FUNBOX["x0"] + FUNBOX["top_width"] + FUNBOX["bank"]  # base della rampa verso il centro
PAINTED = {
    "spalla": Painted(("abutment",), lambda n: n.y < -0.9, lambda p: (0.5 + p.x / (2 * ISLAND["half_width"]), p.z / (BRIDGE["underside"] + 0.6))),
    "parete": Painted(("back_bank_1", "back_bank_2", "back_bank_3", "back_quarter_4", "back_bank_5"), lambda n: n.y < -0.3 and n.z > 0.1, lambda p: (0.5 + p.x / (2 * INNER["x"]), (p.y - BACK_TOE) / WALL["bank_run"])),
    "funboxFronte": Painted(("funbox",), lambda n: n.y < -0.1 and n.z > 0.5, lambda p: ((p.x - FUNBOX["x0"]) / (FUNBOX_EDGE - FUNBOX["x0"]), (p.y - FUNBOX_Y) / FUNBOX["bank"])),
    "funboxLato": Painted(("funbox",), lambda n: n.x > 0.1 and n.z > 0.5, lambda p: ((p.y - FUNBOX_Y) / FUNBOX_LENGTH, (FUNBOX_EDGE - p.x) / FUNBOX["bank"])),
    "mini": Painted(("mini_a_-y", "mini_b_-y"), lambda n: n.y < -0.01 and n.z > 0.01, lambda p: ((p.x - MINI["x"][0]) / (MINI["x"][1] - MINI["x"][0]), p.z / MINI["height"])),
    "ingresso": Painted(("high_quarter_left_+y", "high_quarter_right_+y"), lambda n: n.y > 0.01 and n.z > 0.01, lambda p: ((HIGH_QUARTER["deck_x"][1] - abs(p.x)) / (HIGH_QUARTER["deck_x"][1] - HIGH_QUARTER["deck_x"][0]), p.z / HIGH_QUARTER["height"])),
    "pila": Painted((f"pier_{int(PIER_ROWS[0])}_-1", f"pier_{int(PIER_ROWS[0])}_1"), lambda n: abs(n.z) < 0.1, lambda p: (0.5 + (abs(p.x) - BRIDGE["girder_x"]) / (2 * PIER_RADIUS), p.z / (BRIDGE["underside"] - BRIDGE["girder_depth"]))),
}


def graffiti_uv(region, u, v):
    """Da un punto del riquadro (0..1) alle uv dell'immagine intera."""
    x, y, w, h = STYLE["graffiti"]["regions"][region]["rect"]
    size = STYLE["graffiti"]["size"]
    u, v = min(1.0, max(0.0, u)), min(1.0, max(0.0, v))
    return (x + u * w) / size, 1 - (y + (1 - v) * h) / size


def finish(visual, context) -> None:
    """Sostituisce gli oggetti di park e contesto con le mesh finite (in `visual`): tinte unite, graffiti, rete."""
    batches = {name: Batch() for name in DRAW_ORDER}
    park_objects, context_objects = list(visual.objects), list(context.objects)
    park = list(corners_of(park_objects))
    smooth(park, SMOOTH_ANGLE)
    tiles = STYLE["fence"]["tiles_per_meter"] * WORLD_SCALE

    for group, faces in (("park", park), ("structure", corners_of(context_objects))):
        for obj, poly, points, normals in faces:
            name = obj.data.materials[0].name
            region = next((k for k, zone in PAINTED.items() if obj.name in zone.pieces and zone.covers(poly.normal)), None)
            if region:
                locate = PAINTED[region].locate
                batches["graffiti"].add(points, normals, WHITE, [graffiti_uv(region, *locate(p)) for p in points])
                continue
            if name == "fence":
                uvs = [((p.x + p.y) * tiles, p.z * tiles) for p in points]
                batches["fence"].add(points, normals, linear_color(STYLE["colors"][name]), uvs)
                continue
            # il piano dei ledge ha un colore suo, che il gioco tiene chiaro anche in ombra
            tint = "ledge_top" if group == "park" and name == "ledge" and poly.normal.z > 0.6 else name
            batch = "far" if name in FAR else "ground" if name in GROUND else group
            batches[batch].add(points, normals, linear_color(STYLE["colors"][tint]), [(0.0, 0.0)] * len(points))

    flat = vertex_color_material("tinte")
    mats = {
        "graffiti": vertex_color_material("graffiti", image=STYLE["graffiti"]["image"]),
        "fence": vertex_color_material("rete", image=STYLE["fence"]["image"], alpha=STYLE["fence"]["alpha"], double_sided=True),
    }
    for obj in park_objects + context_objects:
        bpy.data.objects.remove(obj)
    for i, (name, batch) in enumerate(batches.items(), start=1):
        obj = batch.build(f"tombstoned_{i}_{name}", mats.get(name, flat), visual)
        if name in SHADOWS:
            obj["shadows"] = SHADOWS[name]


# --- Main ----------------------------------------------------------------------------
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
    # durante la costruzione il materiale dice solo di che cosa è fatto un pezzo: i colori arrivano con `finish`
    mats = {name: material(name, linear_color(code)) for name, code in STYLE["colors"].items()}
    Park(cols, mats).build()
    build_context(cols[4], mats)
    finish(cols[0], cols[4])
    scale_world(WORLD_SCALE)

    blend_path = os.path.join(out_dir, "tombstoned.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[build] salvato {blend_path}")
    export_glb(os.path.join(out_dir, "export", "tombstoned.glb"))


if __name__ == "__main__":
    main()
