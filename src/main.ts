import { Game } from "./app/Game";
import { createEngine } from "./platform/engine";
import { configureMeshoptDecoder, registerLoaders } from "./platform/loaders";

async function main(): Promise<void> {
  const canvas = document.getElementById("game-canvas") as HTMLCanvasElement;
  const hud = document.getElementById("hud") as HTMLElement;

  registerLoaders();
  configureMeshoptDecoder();
  const engine = createEngine(canvas);
  const game = await Game.create(engine, hud);
  game.start();
  canvas.focus();

  // Accesso dalla console del browser per il debug, solo in sviluppo: window.game.skater
  if (import.meta.env.DEV) (window as unknown as { game: Game }).game = game;
}

main().catch((error: unknown) => {
  console.error(error);
  document.body.insertAdjacentHTML("beforeend", `<pre style="color:#f66;padding:1em">Errore di avvio: ${String(error)}</pre>`);
});
