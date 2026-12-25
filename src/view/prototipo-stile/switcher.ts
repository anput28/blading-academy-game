import type { Engine } from "@babylonjs/core/Engines/engine";
import { type Variant, VARIANTS } from "./variants";

/** PROTOTIPO: variante dall'indirizzo; `?variant=0` = il gioco com'è oggi. */
export function currentVariant(): Variant | null {
  const key = new URLSearchParams(window.location.search).get("variant") ?? "D";
  return key === "0" ? null : (VARIANTS.find((v) => v.key === key.toUpperCase()) ?? VARIANTS[0]);
}

/**
 * Barra in basso per passare da una variante all'altra. Le frecce della tastiera guidano lo skater,
 * quindi qui si usano i tasti 1, 2, 3, 4 (e 0 per il gioco com'è oggi).
 */
export function mountSwitcher(engine: Engine, current: Variant | null): void {
  if (!import.meta.env.DEV) return;
  const keys = VARIANTS.map((v) => v.key);
  const go = (key: string) => {
    const url = new URL(window.location.href);
    url.searchParams.set("variant", key);
    window.location.replace(url);
  };
  const index = current ? keys.indexOf(current.key) : -1;
  const bar = document.createElement("div");
  bar.id = "prototipo-barra";
  bar.style.cssText =
    "position:fixed;left:50%;bottom:16px;transform:translateX(-50%);display:flex;gap:14px;align-items:center;padding:8px 14px;border-radius:999px;background:#111;color:#fff;font:600 14px system-ui;box-shadow:0 4px 18px #0008;z-index:10";
  const button = (text: string, label: string, step: number) => {
    const b = document.createElement("button");
    b.textContent = text;
    b.ariaLabel = label;
    b.style.cssText = "background:#fff;color:#111;border:0;border-radius:999px;width:30px;height:30px;font:700 16px system-ui;cursor:pointer";
    b.onclick = () => go(keys[(Math.max(index, 0) + step + keys.length) % keys.length]);
    return b;
  };
  const label = document.createElement("span");
  const name = current ? `${current.key} · ${current.name}` : "0 · Com'è oggi";
  setInterval(() => (label.textContent = `${name} · ${engine.getFps().toFixed(0)} fps`), 500);
  label.textContent = name;
  bar.append(button("←", "Variante precedente", -1), label, button("→", "Variante successiva", 1));
  document.body.append(bar);
  window.addEventListener("keydown", (e) => {
    if (e.target instanceof HTMLInputElement || e.repeat) return;
    const n = ["Digit0", "Digit1", "Digit2", "Digit3", "Digit4"].indexOf(e.code);
    if (n >= 0) go(n === 0 ? "0" : keys[n - 1]);
  });
}
