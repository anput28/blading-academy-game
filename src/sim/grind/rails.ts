import { Vector3 } from "@babylonjs/core/Maths/math.vector";

/**
 * Una curva di grind come la vede la simulazione (ADR 0007). Ha la stessa forma delle
 * curve caricate dai luoghi (world/level.ts), ma la simulazione non dipende da `world`.
 */
export interface GrindRail {
  readonly name: string;
  /** Valore `surface` della convenzione degli asset (metal, concrete, wood). */
  readonly surface: string;
  readonly kind: string | null;
  readonly points: readonly Vector3[];
  readonly closed: boolean;
}

/** Punto su una curva, individuato dalla distanza percorsa lungo la curva (`s`, in metri). */
export interface RailPoint {
  readonly rail: PreparedRail;
  readonly s: number;
  readonly point: Vector3;
  /** Direzione della curva in quel punto (verso crescente di `s`), normalizzata. */
  readonly tangent: Vector3;
}

export interface RailQuery extends RailPoint {
  /** Distanza tra il punto cercato e la curva (m). */
  readonly distance: number;
}

/** Curva preparata per le interrogazioni: lunghezze cumulative dei segmenti. */
export class PreparedRail {
  readonly points: readonly Vector3[];
  /** cumulative[i] = distanza lungo la curva del punto i. */
  private readonly cumulative: number[] = [0];

  constructor(readonly source: GrindRail) {
    this.points = source.closed ? [...source.points, source.points[0]] : source.points;
    for (let i = 1; i < this.points.length; i++) {
      this.cumulative.push(this.cumulative[i - 1] + Vector3.Distance(this.points[i - 1], this.points[i]));
    }
  }

  get length(): number {
    return this.cumulative[this.cumulative.length - 1];
  }

  get closed(): boolean {
    return this.source.closed;
  }

  get surface(): string {
    return this.source.surface;
  }

  /** Punto a distanza `s` lungo la curva (limitato agli estremi, o ripetuto se la curva è chiusa). */
  at(s: number): RailPoint {
    const length = this.length;
    const d = this.closed ? ((s % length) + length) % length : Math.min(Math.max(s, 0), length);
    let i = 1;
    while (i < this.points.length - 1 && this.cumulative[i] < d) i++;
    const a = this.points[i - 1];
    const b = this.points[i];
    const segment = this.cumulative[i] - this.cumulative[i - 1];
    const t = segment > 0 ? (d - this.cumulative[i - 1]) / segment : 0;
    return { rail: this, s: d, point: Vector3.Lerp(a, b, t), tangent: b.subtract(a).normalize() };
  }

  /** Punto della curva più vicino a `p`. */
  nearest(p: Vector3): RailQuery {
    let best: RailQuery | null = null;
    for (let i = 1; i < this.points.length; i++) {
      const a = this.points[i - 1];
      const b = this.points[i];
      const ab = b.subtract(a);
      const lengthSq = ab.lengthSquared();
      if (lengthSq < 1e-12) continue;
      const t = Math.min(1, Math.max(0, Vector3.Dot(p.subtract(a), ab) / lengthSq));
      const point = a.add(ab.scale(t));
      const distance = Vector3.Distance(p, point);
      if (!best || distance < best.distance) {
        const s = this.cumulative[i - 1] + t * Math.sqrt(lengthSq);
        best = { rail: this, s, point, tangent: ab.normalize(), distance };
      }
    }
    if (!best) throw new Error(`Curva di grind senza segmenti: ${this.source.name}`);
    return best;
  }

  /** True se `s` è oltre un estremo di una curva aperta. */
  isPastEnd(s: number): boolean {
    return !this.closed && (s < 0 || s > this.length);
  }
}

/** Tutte le curve di grind di un luogo. */
export class RailNetwork {
  readonly rails: readonly PreparedRail[];

  constructor(rails: readonly GrindRail[]) {
    this.rails = rails.filter((r) => r.points.length >= 2).map((r) => new PreparedRail(r));
  }

  /** Punto di curva più vicino a `p` entro `maxDistance`, o null. */
  nearest(p: Vector3, maxDistance: number): RailQuery | null {
    let best: RailQuery | null = null;
    for (const rail of this.rails) {
      const q = rail.nearest(p);
      if (q.distance <= maxDistance && (!best || q.distance < best.distance)) best = q;
    }
    return best;
  }
}

export const NO_RAILS = new RailNetwork([]);
