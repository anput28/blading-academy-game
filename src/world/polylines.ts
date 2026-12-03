/**
 * Ricostruisce le polilinee di grind a partire dagli spigoli di una mesh
 * (coppie di indici di vertice, come nelle primitive glTF di tipo LINES).
 * Logica pura, senza dipendenze da Babylon: usata dal gioco e dallo script di controllo.
 */

export interface Polyline {
  /** Indici dei vertici nell'ordine di percorrenza. */
  vertices: number[];
  /** True se la linea si chiude su se stessa (es. il bordo di una bowl). */
  closed: boolean;
}

// Niente "parameter properties" qui: il file è eseguito anche da Node (scripts/assets),
// che accetta solo sintassi TypeScript rimovibile.
export class BranchingPolylineError extends Error {
  readonly vertex: number;
  constructor(vertex: number) {
    super(`la linea si biforca nel vertice ${vertex}: ogni vertice può avere al massimo 2 spigoli`);
    this.vertex = vertex;
  }
}

/**
 * @param edges indici a coppie [a0, b0, a1, b1, …]
 * @throws BranchingPolylineError se un vertice ha più di due spigoli
 */
export function buildPolylines(edges: ArrayLike<number>): Polyline[] {
  const neighbors = new Map<number, number[]>();
  const link = (a: number, b: number) => {
    const list = neighbors.get(a) ?? [];
    list.push(b);
    neighbors.set(a, list);
  };
  for (let i = 0; i + 1 < edges.length; i += 2) {
    const a = edges[i];
    const b = edges[i + 1];
    if (a === b) continue; // spigolo degenere
    link(a, b);
    link(b, a);
  }
  for (const [vertex, list] of neighbors) {
    if (list.length > 2) throw new BranchingPolylineError(vertex);
  }

  const visited = new Set<number>();
  const walk = (start: number): number[] => {
    const chain = [start];
    visited.add(start);
    let current = start;
    for (;;) {
      const next = neighbors.get(current)!.find((n) => !visited.has(n));
      if (next === undefined) return chain;
      chain.push(next);
      visited.add(next);
      current = next;
    }
  };

  const result: Polyline[] = [];
  // Prima le catene aperte, partendo dagli estremi (vertici con un solo spigolo)…
  for (const [vertex, list] of neighbors) {
    if (list.length === 1 && !visited.has(vertex)) {
      result.push({ vertices: walk(vertex), closed: false });
    }
  }
  // …poi gli anelli chiusi rimasti.
  for (const vertex of neighbors.keys()) {
    if (!visited.has(vertex)) {
      result.push({ vertices: walk(vertex), closed: true });
    }
  }
  return result;
}
