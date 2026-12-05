import { Vector3 } from "@babylonjs/core/Maths/math.vector";

/** Costanti interne del controller: non sono parametri da regolare nei playtest. */

export const WORLD_UP: Readonly<Vector3> = Vector3.Up();
/** Sotto questa velocità non si aggiorna lo stato fakie (m/s). */
export const FAKIE_MIN_SPEED = 0.5;
/** Distacco minimo dopo un contatto: evita che la sfera resti "incollata" alla superficie (m). */
export const SKIN = 0.005;
/** Tentativi di scivolamento per passo quando si urtano più superfici. */
export const MAX_SLIDES = 3;
/** Normale con componente verticale sotto questa soglia: superficie "quasi verticale". */
export const STEEP_NORMAL_Y = 0.5;
/** Normale con componente verticale sopra questa soglia: superficie piana, punto sicuro per rialzarsi. */
export const FLAT_NORMAL_Y = 0.95;
/** Sotto questo cambio di pendenza (gradi) non si considera uno spigolo. */
export const MIN_EDGE_ANGLE = 2;
/** Sotto questa quota (m) lo skater è uscito dal livello e si rialza. */
export const KILL_Y = -10;
