import { defineConfig } from "vite";

export default defineConfig({
  // Percorsi relativi: il sito funziona anche sotto /<nome-repo>/ su GitHub Pages.
  base: "./",
  // Havok carica il proprio file .wasm: non va pre-ottimizzato da Vite.
  optimizeDeps: { exclude: ["@babylonjs/havok"] },
  build: {
    target: "es2022",
    // Babylon.js da solo supera la soglia predefinita di 500 KB: alziamo il limite
    // dell'avviso per tenere pulito il log, senza nascondere crescite anomale.
    chunkSizeWarningLimit: 2000,
  },
});
