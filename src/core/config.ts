/** Frequenza della simulazione: logica di gioco e fisica avanzano a passi fissi di 1/60 s. */
export const SIMULATION_HZ = 60;
export const FIXED_DT = 1 / SIMULATION_HZ;

/**
 * Passi massimi recuperabili in un singolo frame. Se il browser rallenta
 * (o la scheda torna in primo piano), la simulazione rallenta invece di
 * "esplodere" cercando di recuperare tutto il tempo perso.
 */
export const MAX_STEPS_PER_FRAME = 4;

/** Accelerazione di gravità (m/s²), unica per fisica e logica di gioco. */
export const GRAVITY_ACCELERATION = 9.81;

/**
 * Gruppo di collisione dei pezzi del corpo inerte durante la caduta: urtano il livello ma
 * restano invisibili alle collisioni dello skater (che altrimenti inciamperebbe su sé stesso).
 */
export const RAGDOLL_COLLISION_GROUP = 1 << 5;
