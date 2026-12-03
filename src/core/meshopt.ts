import { MeshoptCompression } from "@babylonjs/core/Meshes/Compression/meshoptCompression";

/**
 * Babylon decodifica i GLB compressi con meshopt caricando il decoder come script.
 * Di default lo prende dal CDN di Babylon: qui lo facciamo puntare alla copia servita
 * dal nostro sito (public/vendor/, generata da scripts/copy-vendor.ts), così il gioco
 * non dipende da server esterni (ADR 0004).
 */
export function configureMeshoptDecoder(): void {
  MeshoptCompression.Configuration = {
    decoder: { url: new URL(`${import.meta.env.BASE_URL}vendor/meshopt_decoder.js`, document.baseURI).href },
  };
}
