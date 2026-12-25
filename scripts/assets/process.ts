/**
 * Pipeline degli asset (ADR 0004): per ogni GLB esportato in `assets-src/<categoria>/<nome>/export/`
 * controlla le convenzioni, ottimizza e scrive il risultato in `public/assets/`.
 *
 *   assets-src/locations/test-park/export/test-park.glb
 *     → public/assets/locations/test-park/test-park.glb
 *
 * Uso: npm run assets                 tutti gli asset
 *      npm run assets -- tombstoned   solo quelli indicati
 */
import { readdir, mkdir, stat, writeFile } from "node:fs/promises";
import { existsSync } from "node:fs";
import path from "node:path";
import { dedup, meshopt, prune, textureCompress } from "@gltf-transform/functions";
import { MeshoptEncoder } from "meshoptimizer";
import sharp from "sharp";
import { createIO } from "./io.ts";
import { type AssetKind, externalImages, fileSizeError, validateDocument } from "./validate.ts";

const ROOT = path.resolve(import.meta.dirname, "../..");
const SOURCE_DIR = path.join(ROOT, "assets-src");
const OUTPUT_DIR = path.join(ROOT, "public", "assets");

async function findExports(dir: string): Promise<string[]> {
  const entries = await readdir(dir, { withFileTypes: true }).catch(() => []);
  const found: string[] = [];
  for (const entry of entries) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) found.push(...(await findExports(full)));
    else if (entry.name.endsWith(".glb") && path.basename(dir) === "export") found.push(full);
  }
  return found;
}

/** assets-src/<categoria>/<nome>/export/<file>.glb → public/assets/<categoria>/<nome>/<file>.glb */
function outputPathFor(source: string): string {
  const relative = path.relative(SOURCE_DIR, source).split(path.sep).filter((part) => part !== "export");
  return path.join(OUTPUT_DIR, ...relative);
}

const KINDS: Record<string, AssetKind> = { locations: "location", characters: "character" };

const kb = (bytes: number) => `${(bytes / 1024).toFixed(1)} KB`;

async function main(): Promise<void> {
  const io = await createIO();
  const wanted = process.argv.slice(2);
  const sources = (await findExports(SOURCE_DIR)).filter((file) => wanted.length === 0 || wanted.includes(path.basename(file, ".glb")));
  if (sources.length === 0) {
    console.log(`Nessun file trovato in assets-src/**/export/*.glb${wanted.length > 0 ? ` per: ${wanted.join(", ")}` : ""}`);
    return;
  }

  let failed = 0;
  for (const source of sources) {
    const label = path.relative(ROOT, source);
    const kind = KINDS[path.relative(SOURCE_DIR, source).split(path.sep)[0]] ?? "other";
    const doc = await io.read(source);

    const { errors, triangles } = validateDocument(doc, kind);
    const output = outputPathFor(source);
    const images = externalImages(doc);
    for (const image of images) {
      if (!existsSync(path.join(path.dirname(output), image))) errors.push(`manca l'immagine ${image} accanto a ${path.relative(ROOT, output)}`);
    }
    if (errors.length > 0) {
      failed++;
      console.error(`✗ ${label}`);
      for (const error of errors) console.error(`    - ${error}`);
      continue;
    }

    await doc.transform(
      dedup(),
      // keepLeaves: gli Empty SPAWN_ non hanno mesh ma vanno conservati.
      // keepAttributes: le uv di un'immagine esterna sembrano inutilizzate, ma servono al gioco.
      prune({ keepLeaves: true, keepExtras: true, keepAttributes: images.length > 0 }),
      // Quantizzazione + compressione meshopt (EXT_meshopt_compression): decodificata
      // nel browser dal decoder servito in locale (src/core/loaders.ts).
      // 16 bit: una mesh unita è lunga quanto tutto il contesto, con meno si perderebbero i centimetri.
      meshopt({ encoder: MeshoptEncoder, level: "high", quantizePosition: 16 }),
      textureCompress({ encoder: sharp, targetFormat: "webp" }),
    );

    // un file troppo pesante non si scrive: nel gioco resta quello di prima
    const result = await io.writeBinary(doc);
    const tooBig = fileSizeError(result.byteLength, kind);
    if (tooBig) {
      failed++;
      console.error(`✗ ${label}\n    - ${tooBig}`);
      continue;
    }
    await mkdir(path.dirname(output), { recursive: true });
    await writeFile(output, result);
    console.log(`✓ ${label} → ${path.relative(ROOT, output)}  ${kb((await stat(source)).size)} → ${kb(result.byteLength)}, ${triangles} triangoli`);
  }

  if (failed > 0) {
    console.error(`\n${failed} file con errori: correggili in Blender e riesporta.`);
    process.exitCode = 1;
  }
}

await main();
