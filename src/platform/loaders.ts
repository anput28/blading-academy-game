import { MeshoptCompression } from "@babylonjs/core/Meshes/Compression/meshoptCompression";
import { SceneLoader } from "@babylonjs/core/Loading/sceneLoader";
import { registerBuiltInLoaders } from "@babylonjs/loaders/dynamic";
import type { GLTFFileLoader } from "@babylonjs/loaders/glTF/glTFFileLoader";

/**
 * Registra i loader di Babylon (glTF/GLB compreso) in modalità dinamica: il codice di ogni
 * loader e di ogni estensione glTF viene scaricato solo quando un file lo usa davvero.
 * Importare "@babylonjs/loaders/glTF" invece includerebbe nel bundle tutte le estensioni
 * (interattività, audio, gaussian splatting…), raddoppiando il JavaScript iniziale.
 */
export function registerLoaders(): void {
  registerBuiltInLoaders();
  // I materiali dello stile (view/environment.ts) leggono i colori delle texture così come sono:
  // con i buffer sRGB la scheda grafica li convertirebbe in lineare, e apparirebbero più scuri.
  SceneLoader.OnPluginActivatedObservable.add((plugin) => {
    if (plugin.name === "gltf") (plugin as GLTFFileLoader).useSRGBBuffers = false;
  });
}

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
