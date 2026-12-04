import type { Vector3 } from "@babylonjs/core/Maths/math.vector";

/** Risultato di uno spostamento di sfera che ha toccato qualcosa. */
export interface SphereHit {
  /** Centro della sfera nel punto di contatto. */
  center: Vector3;
  /** Punto toccato sulla superficie. */
  point: Vector3;
  /** Normale della superficie toccata (verso l'esterno). */
  normal: Vector3;
  /** Frazione del percorso percorsa prima del contatto (0-1). */
  fraction: number;
}

/**
 * Interrogazioni fisiche di cui ha bisogno il controller. Nel gioco sono implementate
 * con Havok (havokCollisionWorld.ts); nei test con geometrie analitiche.
 */
export interface CollisionWorld {
  /** Sposta una sfera da `from` a `to` e restituisce il primo contatto, o null. */
  castSphere(from: Vector3, to: Vector3, radius: number): SphereHit | null;
}
