import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

/**
 * Regole delle dipendenze (ADR 0006): ogni cartella di src/ può importare solo da quelle
 * elencate. Un import che le viola fa fallire i test, così l'architettura resta quella decisa.
 */
const ALLOWED: Record<string, string[]> = {
  core: ["core"],
  sim: ["core", "sim"],
  world: ["core", "world"],
  platform: ["core", "sim", "platform"],
  view: ["core", "sim", "world", "view"],
  ui: ["core", "sim", "platform", "ui"],
  app: ["core", "sim", "world", "platform", "view", "ui", "app"],
};

/** Si lavora con URL di file: funzionano allo stesso modo su Windows, macOS e Linux. */
const SRC = new URL("./", import.meta.url);
const IMPORT = /^\s*(?:import|export)\s[^"']*?from\s+["'](\.[^"']+)["']/gm;

function sourceFiles(dir: URL): URL[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    if (entry.isDirectory()) return sourceFiles(new URL(`${entry.name}/`, dir));
    return entry.name.endsWith(".ts") && !entry.name.endsWith(".test.ts") ? [new URL(entry.name, dir)] : [];
  });
}

/** Prima cartella sotto src/ di un file, o null se il file è fuori da una cartella di src/ (es. main.ts, content/). */
function area(file: URL): string | null {
  if (!file.href.startsWith(SRC.href)) return null;
  const parts = file.href.slice(SRC.href.length).split("/");
  return parts.length > 1 ? parts[0] : null;
}

describe("architettura", () => {
  it("trova i file sorgente", () => {
    expect(sourceFiles(SRC).filter((f) => area(f) === "sim").length).toBeGreaterThan(3);
  });

  it("ogni cartella importa solo dalle cartelle consentite", () => {
    const violations: string[] = [];
    for (const file of sourceFiles(SRC)) {
      const from = area(file);
      if (!from) continue; // main.ts: punto d'ingresso
      const allowed = ALLOWED[from];
      expect(allowed, `cartella senza regole: ${from}`).toBeDefined();
      for (const [, spec] of readFileSync(file, "utf8").matchAll(IMPORT)) {
        const to = area(new URL(spec, file));
        if (to && !allowed.includes(to)) violations.push(`${file.href.slice(SRC.href.length)} → ${spec}`);
      }
    }
    expect(violations).toEqual([]);
  });
});
