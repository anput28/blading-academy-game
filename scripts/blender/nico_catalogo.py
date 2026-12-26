"""Il catalogo delle animazioni (ADR 0012) per Nico: tutte le voci che nico_pose.py non fa già.

Pose scritte a mano come in nico_pose.py (stesse convenzioni: gradi, assi del personaggio,
X verso la sua sinistra, Y indietro, Z in alto; caviglie dello scheletro di riferimento).
Sono una prima stesura da rifinire una alla volta. Le chiama nico_pose.build_animations
passando le pose che ha già definito.
"""

import math

from nico_pose import FAKIE_GAZE, FAKIE_SHOULDERS, feet, make_action, merge, mirror_pose


def arms(l, r):
    """Braccia scritte tutte e due nella convenzione del sinistro: (alza avanti, abbassa, ruota, gomito).
    Il destro si specchia da solo."""
    lx, ly, lz, lf = l
    rx, ry, rz, rf = r
    return {"upper_arm.L": (lx, ly, lz), "forearm.L": (lf, 0, 0),
            "upper_arm.R": (rx, -ry, -rz), "forearm.R": (rf, 0, 0)}


def hips(x=0.0, y=0.0, z=-0.06, pitch=0.0, roll=0.0, yaw=0.0):
    """Bacino: spostamento (m) e rotazione (gradi: avanti, verso sinistra, girato a sinistra)."""
    return {"hips": {"loc": (x, y, z), "rot": (pitch, roll, yaw)}}


def back(spine, chest=0.0, neck=0.0, head=0.0):
    return {"spine": (spine, 0, 0), "chest": (chest, 0, 0), "neck": (neck, 0, 0), "head": (head, 0, 0)}


def turned(pose, angle):
    """La posa ruotata sul posto di `angle` gradi attorno alla verticale (bacino e pattini)."""
    a = math.radians(angle)
    c, s = math.cos(a), math.sin(a)
    out = dict(pose)
    h = pose["hips"]
    hx, hy, hz = h["loc"]
    rx, ry, rz = h["rot"]
    out["hips"] = {"loc": (hx * c - hy * s, hx * s + hy * c, hz), "rot": (rx, ry, rz + angle)}
    for k in ("foot_ik.L", "foot_ik.R"):
        x, y, z = pose[k]["loc"]
        px, py, pz = pose[k]["rot"]
        out[k] = {"loc": (x * c - y * s, x * s + y * c, z), "rot": (px, py, pz + angle)}
    return out


def build(arm, ns):
    base = ns["base"]
    add, torso, look_back = ns["add"], ns["torso"], ns["look_back"]
    idle_pose, glide_pose = ns["idle_pose"], ns["glide_pose"]
    crouch_pose, air_pose, soul_pose = ns["crouch_pose"], ns["air_pose"], ns["soul_pose"]
    push_half, fakie_half = ns["push_half"], ns["fakie_half"]
    land1 = ns["land1"]
    b0, b1, b2, b3 = ns["b0"], ns["b1"], ns["b2"], ns["b3"]

    def P(*parts):
        return merge(base, *parts)

    def fakie(pose, amount=1.0):
        """Variante in fakie: busto e testa girati a guardare oltre la spalla sinistra."""
        lb = {k: tuple(v * amount for v in rot) for k, rot in look_back.items()}
        return add(pose, lb)

    glide0 = glide_pose(0)
    stand = idle_pose(0, 0, 0, 0)

    # ------------------------------------------------------------------ A terra
    # idle_shift: porta il peso sul sinistro, alleggerisce il destro, poi torna
    def shift(w):
        return merge(idle_pose(0, w, 0, 0.3 * w), feet(0.12, -0.05, -0.13, 0.06, 10, -18, rz=0.17 + 0.025 * max(w, 0),
                                                      rrot=(0, 0, -18 - 8 * max(w, 0))))
    make_action(arm, "idle_shift", [(0, stand), (20, shift(1.4)), (40, shift(1.3)), (60, shift(1.45)), (80, shift(-0.4)),
                                    (100, stand)])

    # idle_look: si guarda intorno, prima a sinistra poi a destra (testa e collo girano davvero)
    def look(d, up=0.0):
        return add(idle_pose(0.5, 0.2 * d, 0, 0.2 * d), {"chest": (0, 0, 10 * d), "neck": (-4 * up, 0, 28 * d),
                                                          "head": (-6 * up, -4 * d, 34 * d)})
    make_action(arm, "idle_look", [(0, stand), (22, look(1)), (45, look(1.1, 1)), (70, look(-0.2)), (90, look(-1)),
                                   (112, look(-1.05, -0.6)), (135, stand)])

    # idle_gear: si china a stringere il cinturino del pattino sinistro
    def gear(j):
        return P(hips(0.03, 0.12, -0.40, 18, 4), back(48, 18, -6, -10),
                 arms((-78, 24 + 3 * j, -12, -18 - 6 * j), (-36, 30, 10, -64)),
                 {"hand.L": (10 * j, 0, 20), "hand.R": (0, 0, -10)}, feet(0.13, -0.08, -0.13, 0.08, 10, -14))
    make_action(arm, "idle_gear", [(0, stand), (25, gear(0)), (38, gear(1)), (48, gear(-0.5)), (58, gear(1)),
                                   (70, gear(0)), (95, idle_pose(1, 0, 0.3, 0)), (120, stand)])

    # idle_rock: avanti e indietro sui pattini, a forbice, sul posto
    def rock(s):
        return add(merge(idle_pose(0, 0, 0, 0.6 * s), hips(0, 0.02 * s, -0.08, 4 * s),
                         feet(0.12, -0.05 - 0.09 * s, -0.12, 0.05 + 0.09 * s, 10, -14)), torso(0, 3 * s))
    make_action(arm, "idle_rock", [(0, stand), (15, rock(1)), (35, rock(-1)), (55, rock(1)), (75, rock(-0.8)),
                                   (90, stand)])

    # glide_slow / glide_fast: rilassato e alto quando va piano, basso e raccolto quando va veloce
    def glide_slow(b, a=0.0):
        return add(merge(glide_pose(b, 0.3 * a, a), hips(0.012 * b, 0.01, -0.08, 8, -2 * b, 3 * b), back(8, 4, -6, -7),
                         arms((-14 - 6 * a, 28 + 3 * b, -4, -34), (-12 + 6 * a, 28 - 3 * b, -4, -32))), torso(6 * a))
    make_action(arm, "glide_slow", [(0, glide_slow(0)), (30, glide_slow(1, 0.6)), (60, glide_slow(0, 0.1)),
                                    (90, glide_slow(-1, -0.6))], 120)

    def glide_fast(b, a=0.0):
        return add(merge(glide_pose(b, 0, a), hips(0.01 * b, 0.05, -0.24, 22, -2 * b, 2 * b), back(22, 10, -18, -20),
                         arms((-34 - 4 * a, 26, -14, -72), (-30 + 4 * a, 26, -14, -70)),
                         feet(0.11, -0.13, -0.11, 0.12, 6, -8)), torso(5 * a))
    make_action(arm, "glide_fast", [(0, glide_fast(0)), (30, glide_fast(1, 0.5)), (60, glide_fast(0)),
                                    (90, glide_fast(-1, -0.5))], 120)

    # push_start: la stessa spinta da fermo, più lenta e più carica in avanti
    keys = []
    for f, p in push_half():
        keys.append((f * 1.6, add(p, {"spine": (6, 0, 0), "hips": {"rot": (4, 0, 0)}})))
    keys = keys + [(f + 32, mirror_pose(p)) for f, p in keys]
    make_action(arm, "push_start", keys, 64)

    # push_fakie_start: si gira a guardare dietro, poi parte con la prima spinta a C
    half = fakie_half()
    start = [(0, stand), (14, fakie(merge(stand, {"spine": (10, 0, 8)}))), (22, half[0][1])]
    make_action(arm, "push_fakie_start", start + [(22 + f, p) for f, p in half[1:]] + [(44, half[0][1])])

    # turn_around: mezzo giro sul posto, da fermo, ruotando sulle rotelle con un piccolo slancio delle braccia
    def turn(angle, c):
        return add(turned(merge(stand, hips(0, 0, -0.10 - 0.06 * c)), angle),
                   {"spine": (8 * c, 0, 0)}, arms((-20 * c, -10 * c, 0, -20 * c), (10 * c, 10 * c, 0, -10 * c)),
                   torso(25 * c))
    make_action(arm, "turn_around", [(0, stand), (8, turn(-10, 1)), (18, turn(70, 0.6)), (28, turn(150, 0.2)),
                                     (38, turn(180, 0))])

    # carve: curva in appoggio. Ginocchia verso l'interno, pattini sullo spigolo, bacino spostato dentro,
    # spalle girate nella curva; braccio interno basso dietro, esterno avanti. Il corpo non si inclina tutto.
    def carve_left(b):
        return add(merge(glide_pose(b), hips(0.05, 0.02, -0.20, 14, 6, 8), back(16, 6, -12, -14),
                         arms((10, 34, 6, -40), (-38, 18, -10, -56)),
                         feet(0.14, -0.10, -0.08, 0.10, 14, -2, lrot=(0, 16, 14), rrot=(0, 16, -2))),
                   torso(14 + 2 * b, 0, 4 + b))
    make_action(arm, "carve_left", [(0, carve_left(0)), (20, carve_left(1)), (40, carve_left(-1))], 60)
    make_action(arm, "carve_right", [(0, mirror_pose(carve_left(0))), (20, mirror_pose(carve_left(1))),
                                     (40, mirror_pose(carve_left(-1)))], 60)
    make_action(arm, "carve_fakie_left", [(0, fakie(carve_left(0))), (20, fakie(carve_left(1))),
                                          (40, fakie(carve_left(-1)))], 60)
    make_action(arm, "carve_fakie_right", [(0, mirror_pose(fakie(carve_left(0)))), (20, mirror_pose(fakie(carve_left(1)))),
                                           (40, mirror_pose(fakie(carve_left(-1))))], 60)

    # crossover: curva a sinistra stretta. Il destro (esterno) passa sopra il sinistro e appoggia;
    # il sinistro spinge di sotto verso l'esterno e torna avanti. Sul posto.
    lean = merge(hips(0.05, 0.03, -0.22, 16, 6, 6), back(18, 8, -14, -16))

    def xo(lf, rf, sw):
        return add(merge(base, lean, lf, rf, arms((-20 + 16 * sw, 26, -6, -46), (-30 - 16 * sw, 22, -10, -50))),
                   torso(12 + 6 * sw))
    L0 = {"foot_ik.L": {"loc": (0.13, -0.05, 0.17), "rot": (0, 16, 12)}}
    R0 = {"foot_ik.R": {"loc": (-0.10, 0.08, 0.17), "rot": (0, 16, -4)}}
    R_up = {"foot_ik.R": {"loc": (0.04, -0.06, 0.29), "rot": (-6, 6, 8)}}
    R_cross = {"foot_ik.R": {"loc": (0.20, -0.12, 0.17), "rot": (0, 16, 14)}}
    L_under = {"foot_ik.L": {"loc": (-0.02, 0.12, 0.17), "rot": (0, -14, 4)}}
    L_up = {"foot_ik.L": {"loc": (0.08, 0.10, 0.27), "rot": (6, 0, 8)}}
    keys = [(0, xo(L0, R0, 0)), (6, xo(L0, R_up, 0.6)), (12, xo(L_under, R_cross, 1)), (18, xo(L_up, R_cross, 0.3)),
            (24, xo(L0, {"foot_ik.R": {"loc": (-0.04, 0.02, 0.17), "rot": (0, 16, 4)}}, -0.4))]
    make_action(arm, "crossover_left", keys, 30)
    make_action(arm, "crossover_right", [(f, mirror_pose(p)) for f, p in keys], 30)

    # stumble: un pattino si impunta, il corpo va avanti, le braccia si agitano, il destro fa un passo e si riprende
    s1 = add(merge(glide0, hips(0.02, -0.04, -0.12, 26, -4, 6), back(28, 10, -24, -20),
                   arms((-70, -20, -20, -40), (-50, 10, 10, -60))), torso(-10))
    s2 = add(merge(glide0, hips(-0.04, 0.02, -0.22, 10, 8, -6), back(6, -6, -4, -8),
                   arms((-20, -60, 10, -30), (-90, -40, -10, -50)),
                   feet(0.12, -0.02, -0.20, -0.22, 8, -24, rz=0.24, rrot=(-10, 0, -24))), torso(14))
    s3 = add(merge(glide0, hips(-0.02, 0.0, -0.20, 14, 4, 0), back(14, 4, -10, -12),
                   arms((-40, 0, -10, -50), (-30, 6, 0, -44)), feet(0.12, -0.04, -0.17, -0.14, 8, -14)), torso(-6))
    make_action(arm, "stumble", [(0, glide0), (5, s1), (12, s2), (20, s3), (34, glide0)])

    # ------------------------------------------------------------------ Salti e spin
    # hop: saltello: piccola carica, piedi su, ammortizza
    hop_up = add(merge(air_pose(0), hips(0, 0, -0.06, 8), feet(0.12, -0.05, -0.12, 0.05, 8, -10, lz=0.30, rz=0.29,
                                                               lrot=(-6, 0, 8), rrot=(-6, 0, -10))))
    make_action(arm, "hop", [(0, glide0), (4, merge(crouch_pose(0), hips(0, 0.04, -0.22, 14))), (9, hop_up),
                             (14, merge(land1, hips(0, 0.03, -0.24, 14))), (24, glide0)])

    # Il salto: carica, stacco, volo (air in nico_pose.py), impatto e ritorno. Ogni animazione finisce nella posa in cui
    # comincia la seguente, e ci resta il tempo che serve alle braccia, sempre in ritardo, per arrivarci.
    # jump_charge: accosciato a fondo, busto avanti, braccia dietro pronte a slanciare (fusione secondo la carica)
    def charge(c):
        return merge(crouch_pose(0), hips(0, 0.07, -0.34 - 0.008 * c, 20), arms((20 + 4 * c, 24, 6, -34), (20 + 4 * c, 24, 6, -34)))

    # jump_takeoff: le gambe si distendono di colpo e le braccia slanciano in avanti; le punte lasciano terra per ultime,
    # poi le ginocchia si raccolgono
    push_off = merge(crouch_pose(0), hips(0, 0.02, -0.10, 12), back(16, 6, -12, -14), arms((-26, 22, -4, -36), (-26, 22, -4, -36)),
                     feet(0.13, -0.02, -0.13, 0.02, 6, -6, lz=0.195, rz=0.195, lrot=(8, 0, 6), rrot=(8, 0, -6)))
    stretched = merge(crouch_pose(0), hips(0, 0.0, 0.035, 4), back(6, 2, -6, -8), arms((-74, 6, -8, -34), (-70, 8, -8, -38)),
                      feet(0.125, 0.0, -0.125, 0.03, 6, -6, lz=0.245, rz=0.245, lrot=(20, 0, 6), rrot=(20, 0, -6)))
    takeoff = [(0, charge(0)), (2, push_off), (6, stretched), (14, air_pose(0)), (20, air_pose(0))]

    # land_impact / land_recover: i pattini toccano, le gambe assorbono fino in fondo, poi si torna alla posa di corsa
    land_hit = merge(air_pose(0), feet(0.13, -0.05, -0.13, 0.05, 8, -10), hips(0, 0, -0.1, 12))
    landed = merge(land1, hips(0, 0.03, -0.38, 18))

    def impact(hit, deep):
        return [(0, hit), (5, deep), (12, deep)]

    def recover(deep, rising, end):
        return [(0, deep), (6, rising), (14, end)]
    make_action(arm, "jump_charge", [(0, charge(0)), (20, charge(1))], 40, flow=True)
    make_action(arm, "jump_takeoff", takeoff, flow=True)
    make_action(arm, "land_impact", impact(land_hit, landed), flow=True)
    make_action(arm, "land_recover", recover(landed, ns["land2"], glide0), flow=True)

    # land_sloppy: pattini storti all'atterraggio, sbilancio di lato, le braccia recuperano a mulinello
    sl1 = add(merge(land1, hips(-0.05, 0.02, -0.30, 14, -8, 10), arms((-40, -50, 10, -30), (-70, 30, -10, -60)),
                    feet(0.12, -0.08, -0.16, 0.10, 30, 10, rrot=(0, -10, 10))), torso(-14, 0, -6))
    sl2 = add(merge(land1, hips(0.04, 0.02, -0.26, 12, 6, -4), arms((-60, 20, -10, -50), (-20, -60, 10, -30)),
                    feet(0.13, -0.07, -0.13, 0.08, 14, -6)), torso(12, 0, 6))
    sl3 = add(merge(ns["land2"], arms((-30, 16, -6, -44), (-30, 14, -6, -46))), torso(-4))
    make_action(arm, "land_sloppy", [(0, land_hit), (6, sl1), (14, sl2), (22, sl3), (36, glide0)])

    # varianti in fakie: le stesse, con busto e testa oltre la spalla
    def fakie_keys(keys):
        return [(f, fakie(pose)) for f, pose in keys]

    def charge_fakie(c):  # con il busto girato il braccio destro sta davanti alle cosce: resta largo
        return merge(charge(c), arms((20 + 4 * c, 20, 6, -34), (20 + 4 * c, -32, 6, -34)))
    looking_back = {"shoulders": FAKIE_SHOULDERS, "gaze": FAKIE_GAZE}
    make_action(arm, "jump_charge_fakie", fakie_keys([(0, charge_fakie(0)), (20, charge_fakie(1))]), 40, flow=True, **looking_back)
    make_action(arm, "jump_takeoff_fakie", fakie_keys([(0, charge_fakie(0)), *takeoff[1:]]), flow=True, **looking_back)
    make_action(arm, "air_fakie", fakie_keys([(0, air_pose(0)), (20, air_pose(1)), (40, air_pose(0)), (60, air_pose(-1))]), 80,
                flow=True, **looking_back)

    def right_arm_out(pose, angle):  # anche qui davanti alle cosce
        return add(pose, {"upper_arm.R": (0, angle, 0)})
    landed_fakie = right_arm_out(fakie(landed), 42)
    make_action(arm, "land_impact_fakie", impact(fakie(land_hit), landed_fakie), flow=True, **looking_back)
    make_action(arm, "land_recover_fakie", recover(landed_fakie, right_arm_out(fakie(ns["land2"]), 24), ns["glide_fakie_pose"](0)), flow=True,
                **looking_back)
    make_action(arm, "land_sloppy_fakie", [(0, fakie(land_hit)), (6, fakie(sl1)), (14, fakie(sl2)), (22, fakie(sl3)),
                                           (36, fakie(glide0))], shoulders=FAKIE_SHOULDERS)

    # drop: giù da un gradino senza saltare: le punte scendono, braccia larghe, ammortizza
    d1 = add(merge(glide0, hips(0, 0.02, -0.12, 12), arms((-30, -20, -10, -40), (-26, -20, -10, -44)),
                   feet(0.12, -0.06, -0.12, 0.06, 8, -10, lz=0.24, rz=0.23, lrot=(14, 0, 8), rrot=(14, 0, -10))))
    d2 = merge(d1, hips(0, 0.02, -0.08, 8), feet(0.12, -0.06, -0.12, 0.06, 8, -10, lz=0.30, rz=0.29,
                                                   lrot=(8, 0, 8), rrot=(8, 0, -10)))
    make_action(arm, "drop", [(0, glide0), (6, d1), (14, d2), (20, land_hit), (26, land1), (40, glide0)])

    # spin_windup: carica dello spin a sinistra: busto torto a destra, braccia caricate dal lato opposto
    def windup(c):
        return add(merge(crouch_pose(c), arms((-50, 20, 30, -90), (10, 30, -10, -30))),
                   {"spine": (0, 0, -14), "chest": (0, 0, -22), "neck": (0, 0, 16), "head": (0, 0, 16)})
    make_action(arm, "spin_windup", [(0, windup(0)), (20, windup(1))], 40)

    # spin_rotate: raccolto: ginocchia su, braccia strette al petto, testa che guida la rotazione
    def spin(b):
        return add(merge(air_pose(b), hips(0, 0, -0.04, 6), back(10, 4, -8, -10),
                         arms((-40, 46, 30, -110), (-40, 46, 30, -110)),
                         feet(0.11, -0.02, -0.11, 0.02, 4, -4, lz=0.48, rz=0.47, lrot=(-12, 0, 4), rrot=(-12, 0, -4))),
                   {"chest": (0, 0, 10), "neck": (0, 0, 16), "head": (0, 0, 18)})
    make_action(arm, "spin_rotate", [(0, spin(0)), (20, spin(1)), (40, spin(-1))], 60)

    # spin_land: atterra e ferma la rotazione aprendo le braccia di colpo
    sp1 = add(merge(land1, arms((-20, -40, 0, -30), (-16, -40, 0, -30))), torso(-16))
    sp2 = add(merge(ns["land2"], arms((-24, -10, -6, -40), (-20, -8, -6, -40))), torso(6))
    make_action(arm, "spin_land", [(0, land_hit), (5, sp1), (12, sp2), (24, glide0)])
    make_action(arm, "spin_land_fakie", [(0, fakie(land_hit)), (5, fakie(sp1)), (12, fakie(sp2)), (24, fakie(glide0))])

    # ------------------------------------------------------------------ Rampe
    def ramp_down(b):
        return add(merge(glide0, hips(0, -0.02, -0.20, 20, 0, 2 * b), back(18, 8, -16, -18),
                         arms((-40, 22, -10, -54), (-34, 22, -10, -50)), feet(0.12, -0.15, -0.12, 0.13, 8, -10)),
                   torso(4 * b))
    make_action(arm, "ramp_down", [(0, ramp_down(0)), (30, ramp_down(1)), (60, ramp_down(-1))], 90)

    # pump: raccolto in fondo alla rampa (0), esteso in salita (20)
    pump_low = merge(glide0, hips(0, 0.05, -0.33, 22), back(26, 10, -20, -22), arms((-10, 30, -4, -40), (-8, 30, -4, -40)))
    pump_high = merge(glide0, hips(0, 0.0, -0.07, 8), back(8, 4, -6, -8), arms((-50, 18, -10, -50), (-46, 18, -10, -50)))
    make_action(arm, "pump", [(0, pump_low), (20, pump_high)], 40)

    # drop_in: dal deck, saltello oltre il coping e giù accovacciato in avanti
    di1 = merge(stand, hips(0, 0.02, -0.14, 10), back(14, 4), arms((-30, 20, 0, -40), (-30, 20, 0, -40)))
    di2 = merge(di1, hips(0, -0.04, -0.08, 20), back(26, 10, -18, -20), arms((-60, 0, -10, -40), (-60, 0, -10, -40)),
                feet(0.12, -0.08, -0.12, 0.08, 8, -10, lz=0.27, rz=0.25, lrot=(24, 0, 8), rrot=(24, 0, -10)))
    make_action(arm, "drop_in", [(0, stand), (8, di1), (16, di2), (24, add(ramp_down(0), hips(0, 0, -0.26, 24))),
                                 (40, ramp_down(0))])

    # ramp_to_deck_air: vola oltre il coping e atterra sul deck con tutti e due i pattini
    make_action(arm, "ramp_to_deck_air", [(0, air_pose(0)), (10, d2), (14, land_hit), (19, land1), (36, glide0)])

    # ramp_step_up: arriva a stento al coping: il sinistro sale sul deck, fa leva, il destro lo raggiunge.
    # Alla fine tutto è più alto di 0.38 m (il deck); la simulazione dovrà portare su il corpo.
    deck = 0.38
    su0 = ramp_down(0)
    su1 = add(merge(su0, hips(0, 0.06, -0.24, 26), back(30, 12, -20, -22), arms((-60, 20, -10, -40), (-40, 24, -10, -60)),
                    {"foot_ik.L": {"loc": (0.12, -0.32, 0.17 + deck + 0.06), "rot": (-10, 0, 8)}}))
    su2 = merge(su1, hips(0.02, -0.12, -0.20 + deck * 0.6, 30), back(34, 14, -22, -24),
                arms((-20, 34, -4, -80), (-30, 30, -6, -60)),
                {"foot_ik.L": {"loc": (0.12, -0.30, 0.17 + deck), "rot": (0, 0, 8)}})
    su3 = merge(su2, hips(0, -0.20, -0.14 + deck, 20), back(20, 8),
                {"foot_ik.R": {"loc": (-0.12, -0.16, 0.17 + deck + 0.12), "rot": (-14, 0, -10)}})
    su4 = merge(stand, hips(0, -0.25, -0.06 + deck), feet(0.12, -0.30, -0.12, -0.20, 10, -14, lz=0.17 + deck, rz=0.17 + deck))
    make_action(arm, "ramp_step_up", [(0, su0), (12, su1), (28, su2), (42, su3), (60, su4)])

    # ------------------------------------------------------------------ Grind (Soul)
    soul0 = soul_pose(0)
    # entrata: le gambe si raccolgono, il busto gira verso l'ostacolo, il sinistro va avanti e di traverso
    ge1 = add(merge(air_pose(0), hips(0.04, 0.05, -0.20, 10, 0, -20),
                    feet(0.11, -0.28, -0.02, 0.04, lz=0.32, rz=0.30, lrot=(-14, -20, -45), rrot=(-4, 0, -3))),
              {"spine": (0, 0, 2), "chest": (0, 0, 2)})
    soul_hover = merge(soul0, {foot: {**soul0[foot], "loc": tuple(c + d for c, d in zip(soul0[foot]["loc"], (0, 0, 0.06)))}
                               for foot in ("foot_ik.L", "foot_ik.R")})
    make_action(arm, "grind_entry", [(0, glide0), (6, ge1), (14, soul_hover)])

    def soul_lean(d, b):
        """d > 0: sbilanciato verso l'ostacolo, davanti al petto; d < 0 dalla parte opposta. Le braccia compensano."""
        return add(soul_pose(b), {"hips": {"rot": (0, -14 * d, 0)}, "spine": (0, -12 * d, 0), "head": (0, 8 * d, 0)},
                   arms((-30 * -d + 6 * b, -10 + 10 * d, 0, -10), (-20 * -d - 6 * b, -10 + 10 * d, 0, -10)))
    make_action(arm, "soul_lean_front", [(0, soul_lean(1, 0)), (20, soul_lean(1, 1)), (40, soul_lean(1, -1))], 60)
    make_action(arm, "soul_lean_back", [(0, soul_lean(-1, 0)), (20, soul_lean(-1, 1)), (40, soul_lean(-1, -1))], 60)

    # soul_danger: equilibrio al limite: braccia che mulinano, busto che corregge di continuo
    def danger(p):
        a = math.radians(p)
        return add(soul0, arms((-60 * math.sin(a), -40 - 40 * math.cos(a), 10, -40),
                               (-60 * math.sin(a + 2.4), -40 - 40 * math.cos(a + 2.4), 10, -40)),
                   torso(14 * math.sin(a * 2)), {"spine": (6 * math.cos(a), 8 * math.sin(a), 0), "hips": {"rot": (0, 4 * math.sin(a), 0)}})
    make_action(arm, "soul_danger", [(f, danger(f * 12)) for f in range(0, 30, 5)], 30)

    # alley_oop_soul: stessi piedi, ma corpo e sguardo girati dall'altra parte (verso il destro)
    # alley_oop_soul: stessi piedi, ma anche e busto girati dalla parte opposta alla marcia;
    # la testa guarda oltre la spalla sinistra, lungo il rail, verso dove si va. Prima stesura, tarata sul Soul di allora: da rifare
    def alley(b):
        return add(soul_pose(b), {"hips": {"rot": (0, 0, -95)}, "spine": (0, 0, -26), "chest": (0, 0, -24),
                                  "neck": (0, 0, 34), "head": (4, 0, 40)},
                   arms((10, -10 + 4 * b, 10, -20), (16, -8 - 4 * b, -10, -20)))
    make_action(arm, "alley_oop_soul", [(0, alley(0)), (20, alley(1)), (40, alley(0)), (60, alley(-1))], 80)

    # grind_exit_jump: piccola carica sul rail e salto via, i pattini tornano dritti in aria
    gx1 = add(soul0, hips(0.07, 0.11, -0.46, 6, 0, 10), arms((16, 10, 0, -20), (16, 10, 0, -20)))
    make_action(arm, "grind_exit_jump", [(0, soul0), (5, gx1), (11, ge1), (20, air_pose(0))])

    # grind_exit_end: scivola via a fine rail: pattini che si raddrizzano, piccola caduta, ammortizza
    ge2 = merge(ge1, feet(0.14, -0.04, -0.14, 0.04, 4, -20, lz=0.26, rz=0.27))
    make_action(arm, "grind_exit_end", [(0, soul0), (6, ge2), (12, land_hit), (17, land1), (30, glide0)])

    # ------------------------------------------------------------------ Cadute e rialzi
    # Le tre cadute del gioco: l'altezza da terra la corregge rest_on_ground (personaggio.py), misurando il corpo.
    # bail_knees: le ginocchia vanno giù in avanti, si scivola sulle ginocchiere con il busto indietro e le braccia larghe,
    # poi rallentando ci si siede sui talloni e una mano tocca terra
    def kneeling(back_foot, ankle, pitch):
        return feet(0.14, back_foot, -0.14, back_foot + 0.02, lz=ankle, rz=ankle, lrot=(pitch, 0, 5), rrot=(pitch, 0, -5))
    kn0 = merge(crouch_pose(0), hips(0, 0.03, -0.32, 16), arms((-40, 10, -10, -44), (-36, 10, -10, -48)))
    kn1 = merge(base, hips(0, -0.05, -0.40, 6), back(24, 10, -14, -16), arms((-70, -14, -8, -30), (-62, -8, -8, -36)), kneeling(0.16, 0.22, 42))
    kn2 = merge(base, hips(0, -0.08, -0.44, 0), back(24, 12, -16, -18), arms((-56, 2, -8, -34), (-48, 6, -8, -40)), kneeling(0.31, 0.25, 88))
    kn3 = merge(base, hips(0, 0.0, -0.46, -14), back(10, 6, -4, -6), arms((-30, -18, -4, -30), (-22, -14, -4, -34)), kneeling(0.32, 0.225, 98))
    knees_end = add(merge(base, hips(0.01, 0.13, -0.60, 14), back(34, 14, -14, -14), arms((-62, 18, 0, -12), (-30, 30, 6, -46)),
                          {"hand.L": (30, 0, 0)}, kneeling(0.27, 0.16, 108)), torso(-10))
    make_action(arm, "bail_knees", [(0, kn0), (5, kn1), (9, kn2), (17, kn3), (30, knees_end), (44, knees_end)], flow=True)

    # bail_back: in fakie i pattini restano indietro rispetto al corpo, che cade seduto; rotola appena sulla schiena e torna su,
    # con le mani dietro
    def sitting(ahead, ankle, pitch):
        return feet(0.13, -ahead, -0.14, 0.05 - ahead, lz=ankle, rz=ankle, lrot=(pitch, 0, 12), rrot=(pitch, 0, -14))
    bk0 = fakie(merge(glide0, hips(0, 0.05, -0.26, 8)))
    bk1 = fakie(merge(base, hips(0, 0.14, -0.42, -12), back(16, 6, -4, -4), arms((-50, -30, 0, -30), (-40, -26, 0, -34)), sitting(0.24, 0.20, -22)), 0.6)
    bk2 = merge(base, hips(0, 0.24, -0.80, -16), back(20, 10, 4, 6), arms((26, 10, 0, -20), (28, 12, 0, -20)), sitting(0.44, 0.24, -34))
    bk3 = merge(base, hips(0, 0.26, -0.82, -34), back(20, 12, 10, 10), arms((30, 0, 0, -26), (32, 4, 0, -26)), sitting(0.36, 0.40, -44))
    sat = merge(base, hips(0, 0.24, -0.84, -14), back(22, 10, -4, -2), arms((44, 20, 0, -14), (46, 22, 0, -14)),
                {"hand.L": (-50, 0, 0), "hand.R": (-50, 0, 0)}, sitting(0.36, 0.17, 0))
    make_action(arm, "bail_back", [(0, bk0), (5, bk1), (10, bk2), (15, bk3), (27, sat), (44, sat)], flow=True)

    # bail_grind: perde il rail alla propria sinistra. I pattini scappano a destra, il corpo cade di fianco parando con il braccio
    # e finisce seduto sull'anca, con le gambe dalla parte del rail. Il fotogramma 9 è il contatto con terra (fallContact nel gioco)
    def aside(x, z, roll, y=0.0):
        return feet(x + 0.09, -0.16 + y, x - 0.09, 0.10 + y, lz=z, rz=z + 0.03, lrot=(0, roll, 4), rrot=(0, roll, -8))
    gr0 = merge(crouch_pose(0), hips(0.05, 0.06, -0.32, 8, 10), arms((-30, -40, 0, -24), (-40, -50, 0, -30)), aside(0, 0.17, 0))
    gr1 = merge(base, hips(0.12, 0.05, -0.34, 4, 24), back(10, 6, -4, -6), arms((-20, -20, 0, -20), (-50, -70, 0, -26)), aside(-0.06, 0.20, -20))
    gr2 = merge(base, hips(0.22, 0.05, -0.54, 2, 40), {"spine": (12, -8, 0), "chest": (6, -6, 0), "neck": (-4, -6, 0), "head": (-4, -8, 0)},
                arms((0, -10, 0, -20), (-50, -40, 0, -40)), aside(-0.12, 0.20, -34))
    gr3 = merge(base, hips(0.32, 0.06, -0.82, 0, 46), {"spine": (14, -14, 0), "chest": (8, -12, 0), "neck": (-4, -8, 0), "head": (-4, -10, 0)},
                arms((10, -24, 0, -26), (-40, 0, 0, -50)), {"hand.L": (-20, 0, 0)}, aside(-0.18, 0.13, -44))
    fallen = merge(base, hips(0.30, 0.08, -0.85, -4, 26), {"spine": (22, -10, -4), "chest": (10, -8, -4), "neck": (-8, -2, 0), "head": (-8, -2, 0)},
                   arms((20, -6, 0, -26), (-64, 2, -6, -34)), {"hand.L": (-40, 0, 0)}, aside(-0.12, 0.115, -30, -0.18))
    slipping = [(0, gr0), (4, gr1), (9, gr2), (13, gr3), (26, fallen), (44, fallen)]
    make_action(arm, "bail_grind", slipping, flow=True)
    make_action(arm, "bail_grind_mirror", [(f, mirror_pose(p)) for f, p in slipping], flow=True)

    # stesura prima di queste, da cui partono bail_side e i rialzi
    bb1 = merge(base, hips(0, 0.10, -0.30, -14), back(-6, -4, 10, 6), arms((-60, 0, 0, -30), (-50, 0, 0, -30)),
                feet(0.12, -0.20, -0.12, -0.12, 8, -10, lz=0.22, rz=0.20, lrot=(-30, 0, 8), rrot=(-30, 0, -10)))
    bb2 = merge(base, hips(0, 0.22, -0.72, -6), back(18, 8, -10, -8), arms((40, 30, 10, -10), (40, 30, 10, -10)),
                {"hand.L": (-50, 0, 0), "hand.R": (-50, 0, 0)},
                feet(0.14, -0.52, -0.14, -0.46, 10, -10, lz=0.13, rz=0.13, lrot=(-40, 0, 10), rrot=(-40, 0, -10)))
    back_end = merge(bb2, hips(0, 0.24, -0.76, -10), back(24, 10, -14, -10))

    # bail_side_left: i pattini scappano a destra, si cade sul fianco sinistro parando con il braccio
    bs1 = merge(base, hips(0.10, 0.02, -0.24, 4, 22, 0), back(4, 0, 0, -4), arms((-20, -60, 0, -20), (-60, 20, 0, -60)),
                feet(0.06, -0.04, -0.24, 0.04, 6, -10, lz=0.19, rz=0.24, lrot=(0, -30, 6), rrot=(0, -30, -10)))
    bs2 = merge(base, hips(0.32, 0.02, -0.72, 0, 70, 0), back(8, 0, -4, 10), arms((-20, -30, 0, -14), (-40, 40, 0, -70)),
                {"spine": (8, 10, 0)},
                feet(0.0, -0.06, -0.24, 0.08, 6, -10, lz=0.14, rz=0.20, lrot=(0, -70, 6), rrot=(0, -70, -10)))
    side_end = merge(bs2, hips(0.36, 0.02, -0.78, 0, 78, 0))
    make_action(arm, "bail_side_left", [(0, glide0), (7, bs1), (15, bs2), (22, side_end), (40, side_end)])
    make_action(arm, "bail_side_right", [(f, mirror_pose(p)) for f, p in
                                         [(0, glide0), (7, bs1), (15, bs2), (22, side_end), (40, side_end)]])

    # stesura prima della caduta dal grind, da cui parte getup_grind: seduto a terra con le gambe ancora sopra il rail
    grind_end = merge(bb2, hips(0, 0.30, -0.74, -8),
                      feet(0.18, -0.28, -0.18, -0.24, 0, -60, lz=0.34, rz=0.34, lrot=(-20, 0, 0), rrot=(-20, -20, -60)))

    # bail_wall: urto contro un muro davanti: braccia a parare, testa girata, poi scivola giù in ginocchio
    bw1 = add(merge(glide0, hips(0, 0.10, -0.16, -6), back(-4, -4, 6, 8), arms((-84, 20, -20, -100), (-80, 20, -20, -96)),
                    {"hand.L": (30, 0, 0), "hand.R": (30, 0, 0)}), {"neck": (0, 0, 20), "head": (0, 0, 24)})
    wall_end = merge(b3, hips(0, -0.04, -0.58), back(10, 4, -10, -8), arms((-100, 10, -10, -60), (-96, 10, -10, -60)))
    make_action(arm, "bail_wall", [(0, glide0), (4, bw1), (12, add(bw1, hips(0, 0.06, -0.34, -2))), (24, wall_end),
                                   (40, wall_end)])

    # getup_*: un rialzo per ogni caduta, dalla posizione in cui si è finiti
    kneel = merge(base, hips(0, -0.06, -0.50, 10), back(14, 4, -6, -6), arms((-20, 30, 0, -40), (-20, 30, 0, -40)),
                  feet(0.13, 0.24, -0.13, 0.24, 4, -4, lz=0.12, rz=0.12, lrot=(70, 0, 4), rrot=(70, 0, -4)))
    one_knee = merge(kneel, hips(0.02, -0.02, -0.42, 18), back(24, 8, -12, -12), arms((-30, 34, 0, -60), (-10, 30, 0, -40)),
                     {"foot_ik.L": {"loc": (0.13, -0.18, 0.17), "rot": (0, 0, 8)}})
    rising = merge(base, hips(0, 0.06, -0.30, 22), back(30, 10, -16, -14), arms((-40, 30, -6, -60), (-30, 30, -6, -50)),
                   feet(0.13, -0.10, -0.13, 0.08, 8, -10))
    make_action(arm, "getup_knees", [(0, knees_end), (14, kneel), (28, one_knee), (42, rising), (60, stand)])

    sit_tuck = merge(back_end, hips(0, 0.18, -0.70, 6), back(34, 12, -16, -12),
                     feet(0.13, -0.22, -0.13, -0.18, 8, -10, lz=0.14, rz=0.14, lrot=(0, 0, 8), rrot=(0, 0, -10)))
    make_action(arm, "getup_back", [(0, back_end), (14, sit_tuck), (28, merge(sit_tuck, hips(0.04, 0.04, -0.54, 30))),
                                    (40, kneel), (52, one_knee), (66, rising), (84, stand)])

    side_push = merge(side_end, hips(0.24, 0.0, -0.62, 10, 46, 0), arms((-10, 40, 0, -20), (-50, 30, 0, -60)))
    getup_side = [(0, side_end), (12, side_push), (26, kneel), (40, one_knee), (54, rising), (72, stand)]
    make_action(arm, "getup_side_left", getup_side)
    make_action(arm, "getup_side_right", [(f, mirror_pose(p)) for f, p in getup_side])

    make_action(arm, "getup_grind", [(0, grind_end), (14, sit_tuck), (28, merge(sit_tuck, hips(0.04, 0.04, -0.54, 30))),
                                     (40, kneel), (52, one_knee), (66, rising), (84, stand)])

    wall_push = merge(wall_end, arms((-110, 6, -10, -40), (-104, 6, -10, -40)), hips(0, -0.04, -0.50, 6))
    make_action(arm, "getup_wall", [(0, wall_end), (12, wall_push), (28, one_knee), (44, rising), (60, stand)])
