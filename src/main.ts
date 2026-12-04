import { createEngine } from "./core/engine";
import { Game } from "./core/Game";
import { configureMeshoptDecoder, registerLoaders } from "./core/loaders";

async function main(): Promise<void> {
  const canvas = document.getElementById("game-canvas") as HTMLCanvasElement;
  const hud = document.getElementById("hud") as HTMLElement;

  registerLoaders();
  configureMeshoptDecoder();
  const engine = createEngine(canvas);
  const game = await Game.create(engine, hud);
  game.start();
  canvas.focus();

  // Inspector di Babylon solo in sviluppo: non finisce nella build pubblicata.
  if (import.meta.env.DEV) {
    // Accesso dalla console del browser per il debug: window.game.scene
    (window as unknown as { game: Game }).game = game;
    window.addEventListener("keydown", async (e) => {
      if (e.code !== "F2") return;
      const { ShowInspector } = await import("@babylonjs/inspector");
      ShowInspector(game.scene);
    });
  }
}

main().catch((error: unknown) => {
  console.error(error);
  document.body.insertAdjacentHTML("beforeend", `<pre style="color:#f66;padding:1em">Errore di avvio: ${String(error)}</pre>`);
});
