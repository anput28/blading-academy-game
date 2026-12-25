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
import { Environment } from "../view/environment";
import { FollowCamera } from "../view/FollowCamera";
import { PROTOTYPE_CHARACTER_COLORS } from "../view/goldenHour";
import { LevelDebugView } from "../view/levelDebug";
import { Avatar } from "../view/avatar";
import { CharacterView } from "../view/CharacterView";
import { SkaterView } from "../view/SkaterView";
import type { ShadowArea } from "../view/sunShadows";
import { type Level, loadLevel } from "../world/level";

/** Luoghi disponibili, con l'area coperta dalle ombre. */
const LOCATIONS = {
  tombstoned: { x: [-27, 27], z: [-70, 8] },
  "test-park": { x: [-15, 15], z: [-15, 15] },
} as const satisfies Record<string, ShadowArea>;
type LocationName = keyof typeof LOCATIONS;

/** Si parte dal Tombstoned; `?luogo=<nome>` nell'indirizzo ne sceglie un altro. */
function requestedLocation(): LocationName {
  const requested = new URLSearchParams(window.location.search).get("luogo");
  return requested !== null && Object.hasOwn(LOCATIONS, requested) ? (requested as LocationName) : "tombstoned";
}

/** Altezza del centro del corpo dello skater sopra i piedi (m). */
const BODY_CENTER = 0.9;

function assetUrl(kind: "locations" | "characters", name: string): string {
  return `${import.meta.env.BASE_URL}assets/${kind}/${name}/${name}.glb`;
}

/** `?personaggio=capsula` mette la capsula di prova al posto del personaggio. */
function capsuleRequested(): boolean {
  return new URLSearchParams(window.location.search).get("personaggio") === "capsula";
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
    const location = requestedLocation();
    const level = await loadLevel(scene, assetUrl("locations", location));
    const environment = new Environment(scene, LOCATIONS[location]);
    environment.dress(level.visuals);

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
    let character: CharacterView | null = null;
    if (capsuleRequested()) {
      const capsule = loop.add(new SkaterView(scene, skater));
      environment.castSkaterShadow(capsule.meshes);
    } else {
      const avatar = await Avatar.load(scene, assetUrl("characters", "angelo-prototipo"));
      environment.dress(avatar.root.getChildMeshes(), { colors: PROTOTYPE_CHARACTER_COLORS, skater: true });
      character = loop.add(new CharacterView(scene, skater, avatar, events));
    }
    environment.followSkater(() => character?.focus ?? skater.feet.add(skater.up.scale(BODY_CENTER)));
    loop.add(new FollowCamera(scene, skater, cameraTuning.values.follow, () => character?.focus ?? null));
    const hud = loop.add(new DebugHud(hudElement, engine, input, serviceKeys));
    hud.addLines(skaterHudLines(skater, events));
    loop.add(new TrickHud(document.body, skater, events));

    // Strumenti di debug e tasti di servizio
    const levelDebug = new LevelDebugView(scene, level);
    levelDebug.visible = false;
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

    return new Game(scene, loop, events, level, skater, tuningSets);
  }

  start(): void {
    this.loop.start();
  }
}
