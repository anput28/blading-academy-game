/**
 * Copia in public/vendor/ i file di terze parti che il browser carica come script
 * separati, prendendoli dai pacchetti npm installati (stessa versione delle dipendenze).
 * Eseguito automaticamente prima di `npm run dev` e `npm run build`.
 *
 * - meshopt_decoder.js: decoder meshopt usato da Babylon per i GLB compressi (ADR 0004).
 *   È un file UMD con il WebAssembly incorporato: caricato come script definisce
 *   il globale `MeshoptDecoder` che Babylon si aspetta.
 */
import { copyFile, mkdir } from "node:fs/promises";
import { createRequire } from "node:module";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..");
const VENDOR_DIR = path.join(ROOT, "public", "vendor");
const require = createRequire(import.meta.url);

const files = [{ from: require.resolve("meshoptimizer/decoder.cjs"), to: "meshopt_decoder.js" }];

await mkdir(VENDOR_DIR, { recursive: true });
for (const { from, to } of files) {
  await copyFile(from, path.join(VENDOR_DIR, to));
  console.log(`[vendor] ${path.relative(ROOT, from)} → public/vendor/${to}`);
}
