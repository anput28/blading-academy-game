import { describe, expect, it } from "vitest";
import { EventBus } from "./events";

interface TestEvents {
  ping: { n: number };
  pong: Record<string, never>;
}

describe("bus di eventi", () => {
  it("consegna l'evento solo a chi è iscritto a quel tipo", () => {
    const bus = new EventBus<TestEvents>();
    const pings: number[] = [];
    let pongs = 0;
    bus.on("ping", (e) => pings.push(e.n));
    bus.on("pong", () => pongs++);
    bus.emit("ping", { n: 1 });
    bus.emit("ping", { n: 2 });
    expect(pings).toEqual([1, 2]);
    expect(pongs).toBe(0);
  });

  it("dopo la disiscrizione non consegna più", () => {
    const bus = new EventBus<TestEvents>();
    let count = 0;
    const off = bus.on("ping", () => count++);
    bus.emit("ping", { n: 1 });
    off();
    bus.emit("ping", { n: 2 });
    expect(count).toBe(1);
  });
});
