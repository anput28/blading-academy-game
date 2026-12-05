import type { EventBus } from "../core/events";
import type { SkaterEvents } from "../sim/skater/events";
import type { Skater } from "../sim/skater/Skater";
import type { HudLines } from "./debugHud";

const STANCE = { forward: "in avanti", fakie: "fakie" } as const;
const BAIL_CAUSE = { landing: "atterraggio", wall: "urto", balance: "equilibrio" } as const;
const GRIND_END = { jump: "salto", end: "fine", stall: "fermo", balance: "equilibrio" } as const;

/** Righe dell'HUD sullo skater: stato, velocità e ultimo evento (ascoltato dal bus). */
export function skaterHudLines(skater: Skater, events: EventBus<SkaterEvents>): HudLines {
  let last = "-";
  events.on("skater:land", (e) => {
    last = `atterraggio ${STANCE[e.stance]}${e.clean ? " pulito" : " sporco"} (${(e.speed * 3.6).toFixed(0)} km/h)`;
  });
  events.on("skater:grind-start", (e) => {
    last = `${e.trick} su ${e.surface}`;
  });
  events.on("skater:grind-end", (e) => {
    last = `${e.trick}: ${e.distance.toFixed(1)} m in ${e.time.toFixed(1)} s (${GRIND_END[e.cause]})`;
  });
  events.on("skater:bail", (e) => {
    last = `caduta (${BAIL_CAUSE[e.cause]})`;
  });
  return () => [
    `Stato: ${skater.state}${skater.fakie ? " (fakie)" : ""}`,
    `Velocità: ${(skater.speed * 3.6).toFixed(1)} km/h`,
    skater.grind ? `Equilibrio: ${skater.grind.balance.value.toFixed(2)}` : "Equilibrio: -",
    `Ultimo: ${last}`,
  ];
}
