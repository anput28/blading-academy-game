import type { EventBus } from "../core/events";
import type { GameModule } from "../core/module";
import type { SkaterEvents } from "../sim/skater/events";
import type { Skater } from "../sim/skater/Skater";

/** Per quanto resta a schermo il nome del trick dopo la fine del grind (s). */
const LINGER = 1.5;

/**
 * HUD di gioco del trick (ADR 0007): nome del grind in corso al centro in basso e barra
 * dell'equilibrio con l'indicatore che si sposta verso il lato in cui si pende.
 */
export class TrickHud implements GameModule {
  readonly name = "trick-hud";
  private readonly root: HTMLElement;
  private readonly title: HTMLElement;
  private readonly bar: HTMLElement;
  private readonly marker: HTMLElement;
  private remaining = 0;

  constructor(
    parent: HTMLElement,
    private readonly skater: Skater,
    events: EventBus<SkaterEvents>,
  ) {
    this.root = element("div", "trick-hud", parent);
    this.title = element("div", "trick-hud__name", this.root);
    this.bar = element("div", "trick-hud__balance", this.root);
    this.marker = element("div", "trick-hud__marker", this.bar);
    this.root.hidden = true;

    events.on("skater:grind-start", (e) => {
      this.title.textContent = e.trick;
      this.title.classList.remove("trick-hud__name--failed");
      this.remaining = Number.POSITIVE_INFINITY;
    });
    events.on("skater:grind-end", (e) => {
      if (e.cause === "balance") this.title.classList.add("trick-hud__name--failed");
      this.remaining = LINGER;
    });
  }

  render(dt: number): void {
    const grind = this.skater.grind;
    if (!grind) this.remaining -= dt;
    this.root.hidden = this.remaining <= 0;
    this.bar.hidden = !grind;
    if (grind) {
      const value = Math.max(-1, Math.min(1, grind.balance.value));
      this.marker.style.left = `${50 + value * 50}%`;
      this.marker.classList.toggle("trick-hud__marker--danger", Math.abs(value) > 0.7);
    }
  }
}

function element(tag: string, className: string, parent: HTMLElement): HTMLElement {
  const el = document.createElement(tag);
  el.className = className;
  parent.appendChild(el);
  return el;
}
