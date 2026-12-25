import type { Engine } from "@babylonjs/core/Engines/engine";
import { Scene } from "@babylonjs/core/scene";
import { EventBus } from "../core/events";
import { GameLoop } from "../core/GameLoop";
import type { TuningSet } from "../core/tuning";
import { HavokCollisionWorld } from "../platform/havokCollisionWorld";
import { InputManager } from "../platform/input/InputManager";
import { ServiceKeys } from "../platform/input/serviceKeys";
import { enablePhysics } from "../platform/physics";
import { RailNetwork } from "../sim/grind/rails";
import { createSurfaceTuningSet } from "../sim/grind/surfaces";
import type { SkaterEvents } from "../sim/skater/events";
import { Skater } from "../sim/skater/Skater";
import { createSkatingTuningSet } from "../sim/skater/tuning";
import { loadGrindCatalog } from "../sim/tricks/catalog";
import { DebugHud } from "../ui/debugHud";
import { skaterHudLines } from "../ui/skaterHud";
import { TrickHud } from "../ui/trickHud";
import { TuningPanel } from "../ui/tuningPanel";
import { createCameraTuningSet } from "../view/cameraTuning";
import { setupEnvironment } from "../view/environment";
import { FollowCamera } from "../view/FollowCamera";
import { LevelDebugView } from "../view/levelDebug";
import { Avatar } from "../view/avatar";
import { CharacterView } from "../view/CharacterView";
import { SkaterView } from "../view/SkaterView";
// PROTOTIPO (branch prototype/stile): tre varianti di colore e luce, ?variant=A|B|C
import { applyStyle } from "../view/prototipo-stile/style";
import { currentVariant, mountSwitcher } from "../view/prototipo-stile/switcher";
import { type Level, loadLevel } from "../world/level";

/** Luoghi disponibili; il primo è quello di partenza. Si sceglie con `?luogo=<nome>` nell'indirizzo. */
const LOCATIONS = ["tombstoned", "test-park"] as const;

function levelUrl(): string {
  const requested = new URLSearchParams(window.location.search).get("luogo");
  const name = LOCATIONS.find((l) => l === requested) ?? LOCATIONS[0];
  return `${import.meta.env.BASE_URL}assets/locations/${name}/${name}.glb`;
}

/** Personaggio di prova (scripts/blender/crea_nico.py); `?personaggio=capsula` torna alla capsula. */
function characterUrl(name: string): string | null {
  if (new URLSearchParams(window.location.search).get("personaggio") === "capsula") return null;
  return `${import.meta.env.BASE_URL}assets/characters/${name}/${name}.glb`;
}

/** Tutti gli eventi del gioco: l'unione di quelli dei moduli di simulazione. */
export type GameEvents = SkaterEvents;

/**
 * Composizione del gioco (ADR 0006): crea i servizi condivisi (scena, eventi, input,
 * parametri, tasti di servizio) e registra i moduli nell'ordine in cui girano.
 * È l'unico punto che conosce tutti i moduli: aggiungere una funzionalità significa
 * scrivere un modulo e registrarlo qui.
 */
export class Game {
  private constructor(
    readonly scene: Scene,
    readonly loop: GameLoop,
    readonly events: EventBus<GameEvents>,
    readonly level: Level,
    readonly skater: Skater,
    readonly tuningSets: readonly TuningSet[],
  ) {}

  static async create(engine: Engine, hudElement: HTMLElement): Promise<Game> {
    const scene = new Scene(engine);
    const physics = await enablePhysics(scene);
    const variant = currentVariant();
    if (!variant) setupEnvironment(scene);
    const level = await loadLevel(scene, levelUrl());
    const style = variant ? applyStyle(scene, variant) : null;

    // Servizi condivisi
    const events = new EventBus<GameEvents>();
    const input = new InputManager();
    const serviceKeys = new ServiceKeys();
    const loop = new GameLoop(engine, scene, input);
    const skatingTuning = createSkatingTuningSet();
    const cameraTuning = createCameraTuningSet();
    const surfaceTuning = createSurfaceTuningSet();
    const tuningSets = [skatingTuning, surfaceTuning, cameraTuning];

    // Moduli, nell'ordine in cui girano
    const skater = loop.add(
      new Skater(new HavokCollisionWorld(scene, physics), skatingTuning.values, level.spawn, events, {
        rails: new RailNetwork(level.grindLines),
        catalog: loadGrindCatalog(),
        surfaces: surfaceTuning.values,
        random: Math.random,
      }),
    );
    const avatarUrl = characterUrl(style ? "angelo-prototipo" : "nico");
    const avatar = avatarUrl ? await Avatar.load(scene, avatarUrl) : null;
    if (avatar) style?.dress(avatar.root.getChildMeshes());
    const character = avatar ? new CharacterView(scene, skater, avatar, events) : null;
    loop.add(character ?? new SkaterView(scene, skater));
    loop.add(new FollowCamera(scene, skater, cameraTuning.values.follow, () => character?.focus ?? null));
    const hud = loop.add(new DebugHud(hudElement, engine, input, serviceKeys));
    hud.addLines(skaterHudLines(skater, events));
    loop.add(new TrickHud(document.body, skater, events));

    // Strumenti di debug e tasti di servizio
    const levelDebug = new LevelDebugView(scene, level);
    levelDebug.visible = import.meta.env.DEV && !variant;
    const tuningPanel = new TuningPanel(tuningSets);
    serviceKeys.register("F3", "debug livello", () => (levelDebug.visible = !levelDebug.visible));
    serviceKeys.register("F4", "parametri", () => tuningPanel.toggle());
    serviceKeys.register("KeyR", "ricomincia", () => skater.respawn());
    if (import.meta.env.DEV) {
      serviceKeys.register("F2", "Inspector", async () => {
        const { ShowInspector } = await import("@babylonjs/inspector");
        ShowInspector(scene);
      });
    }

    mountSwitcher(engine, variant);

    return new Game(scene, loop, events, level, skater, tuningSets);
  }

  start(): void {
    this.loop.start();
  }
}
