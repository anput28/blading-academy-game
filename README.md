# Blading Game

Simulatore di pattinaggio aggressive nel browser, ambientato in luoghi reali della Puglia. Realizzato con [Babylon.js](https://www.babylonjs.com/) e Havok Physics.

## Avvio in locale

Requisiti: Node.js 22 o superiore.

```bash
npm install
npm run dev
```

| Comando | Cosa fa |
|---|---|
| `npm run dev` | Server di sviluppo con ricaricamento automatico |
| `npm test` | Test automatici (Vitest) |
| `npm run typecheck` | Controllo dei tipi TypeScript |
| `npm run build` | Build di produzione in `dist/` |
| `npm run preview` | Serve la build di produzione in locale |

Il deploy su GitHub Pages avviene in automatico a ogni push sul branch `main` (vedi `.github/workflows/deploy.yml`).

## Comandi di gioco (provvisori)

| Azione | Tastiera | Gamepad |
|---|---|---|
| Movimento | W A S D / frecce | Stick sinistro / croce direzionale |
| Salto | Spazio | A / Croce |
| Famiglia soul | J | X / Quadrato |
| Famiglia groove | K | B / Cerchio |
| Grab | I | Y / Triangolo |
| Pagina 2 | Shift | RB / R1 |
| Stile | L | LB / L1 |
| Camera | Trascina con il mouse, rotellina per lo zoom | |
| Inspector (solo sviluppo) | F2 | |

Lo schema completo è in [docs/input_system.md](docs/input_system.md).

## Struttura

```
docs/           game design, sistema di input, decisioni architetturali (adr/), piani
assets-src/     materiale sorgente degli asset, solo in locale (non versionato)
public/assets/  asset finali caricati dal gioco (GLB, texture, audio)
content/        dati dei contenuti: personaggi, pattini, luoghi, trick (JSON)
scripts/        pipeline degli asset
src/
  core/         engine, game loop a passo fisso, fisica
  input/        azioni astratte e sorgenti (tastiera, gamepad)
  skater/       controllo dello skater
  world/        caricamento e costruzione dei luoghi
  ui/           HUD e menu
```

## Documentazione

- [Game design document](docs/game_design_document.md)
- [Sistema di input](docs/input_system.md)
- [Piano del primo traguardo](docs/piano-primo-traguardo.md)
- [Decisioni architetturali](docs/adr/)

## Licenze

- **Codice:** [MIT](LICENSE).
- **Asset propri** (`public/assets/`, `content/`): **tutti i diritti riservati**. Non è consentito riutilizzarli o ridistribuirli senza autorizzazione.
- **Asset di terzi:** ognuno con la propria licenza, elencata in [CREDITS.md](CREDITS.md).
