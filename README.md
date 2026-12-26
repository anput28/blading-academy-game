# Blading Game

Simulatore di pattinaggio aggressive nel browser, ambientato in luoghi reali della Puglia. Realizzato con [Babylon.js](https://www.babylonjs.com/) e Havok Physics.

## Avvio in locale

Requisiti: Node.js 24 o superiore (gli script in `scripts/` sono TypeScript eseguito direttamente da Node).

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
| `npm run scatti` | Immagini dalla camera di gioco e misura degli fps (vedi sotto) |
| `npm run assets` | Controlla e ottimizza i GLB esportati da Blender (vedi sotto) |
| `npm run graffiti` | Ridisegna i graffiti e la rete del Tombstoned (vedi sotto) |

Il deploy su GitHub Pages avviene in automatico a ogni push su `main` o `alternative-dev` (vedi `.github/workflows/deploy.yml`): `main` in `/`, `alternative-dev` in `/alternative/`.

## Comandi di gioco (provvisori)

| Azione | Tastiera | Gamepad |
|---|---|---|
| Spinta in avanti / in fakie (il comando opposto frena) | W / S, frecce | Stick sinistro / croce direzionale |
| Curve a terra, spin in aria | A / D, frecce | Stick sinistro / croce direzionale |
| Salto (tieni premuto per caricarlo) | Spazio | A / Croce |
| Grind Soul (in aria vicino a rail, ledge o coping; A / D tengono l'equilibrio, salto per uscire) | V | X / Quadrato |
| Famiglia groove | K | B / Cerchio |
| Grab | I | Y / Triangolo |
| Pagina 2 | Shift | RB / R1 |
| Stile | L | LB / L1 |
| Ricomincia dall'ultimo punto sicuro | R | |
| Inspector (solo sviluppo) | F2 | |
| Debug livello: collisioni, linee di grind, partenza | F3 | |
| Parametri di pattinata, grind, superfici e camera (anche nella versione pubblicata) | F4 | |

Lo schema completo è in [docs/input-system.md](docs/input-system.md).

## Pipeline degli asset

Le convenzioni per Blender (prefissi `COL_`, `GRIND_`, `SPAWN_` e proprietà `surface`/`kind`) sono descritte in [ADR 0004](docs/adr/0004-convenzioni-asset-e-pipeline.md).

1. Esporta da Blender con le impostazioni della pipeline:
   ```bash
   blender -b assets-src/locations/<luogo>/<luogo>.blend --python scripts/blender/export.py
   ```
   Il file viene scritto in `assets-src/locations/<luogo>/export/<luogo>.glb`.
2. Controlla e ottimizza: `npm run assets` → `public/assets/locations/<luogo>/<luogo>.glb`. Con `npm run assets -- <luogo>` lavora solo su quel file.

I luoghi generati da script si rigenerano da zero con:
```bash
blender -b --factory-startup --python scripts/blender/build_tombstoned.py -- assets-src/locations/tombstoned
blender -b --factory-startup --python scripts/blender/build_test_park.py -- assets-src/locations/test-park
```

Angelo si rigenera con (serve l'estensione gratuita MPFB di Blender, quindi senza `--factory-startup`):
```bash
blender -b --python scripts/blender/build_angelo.py -- assets-src/characters/angelo
npm run assets -- angelo
```
Lo script scrive anche `angelo-stilizzato.blend`, con i pezzi separati. Su quel file `controlla_vestiti.py` misura quanto vestiti, braccia e pattini si attraversano in ogni animazione:
```bash
blender -b assets-src/characters/angelo/angelo-stilizzato.blend --python scripts/blender/controlla_vestiti.py
```
Aggiungendo `-- push idle` controlla solo quelle animazioni.

**Controllo dei personaggi:** `npm run assets` rifiuta un personaggio a cui mancano le ossa del corpo inerte o un'animazione usata dal gioco, oppure che supera 40.000 triangoli o 2 MB.

Il gioco parte sul Tombstoned Skatepark ([ADR 0008](docs/adr/0008-scena-tombstoned.md)); lo skatepark di prova si apre aggiungendo `?luogo=test-park` all'indirizzo. `?personaggio=capsula` mette la capsula di prova al posto del personaggio.

### Graffiti del Tombstoned

I graffiti stanno in `public/assets/locations/tombstoned/graffiti.png`, separati dal file 3D. Per cambiarli basta sostituire l'immagine e ricaricare la pagina.

- **Riquadri:** ogni zona dipinta del park prende un riquadro dell'immagine. Posizione e misura (`[x, y, larghezza, altezza]`, in pixel su 2048×2048, dall'alto a sinistra) sono in [scripts/assets/tombstoned.style.json](scripts/assets/tombstoned.style.json). Un'immagine quadrata più grande va bene, se mantiene le proporzioni.
- **Fondo:** ogni riquadro va riempito fino ai bordi con il colore della rampa o del muro, altrimenti si vede lo stacco. L'immagine non ha trasparenza.
- **`npm run graffiti`** ridisegna quelli attuali e sovrascrive l'immagine: non va usato dopo averla sostituita.

## Immagini e fps

Con `npm run dev` acceso in un altro terminale:

```bash
npm run scatti -- foto <cartella>         # le inquadrature fisse del gioco, sempre uguali a ogni esecuzione
npm run scatti -- personaggio <cartella>  # il personaggio da vicino: mezzo busto, polsiere, pattini e pose; le 6 pose estreme anche in foglio-pose.jpg
npm run scatti -- animazioni <cartella>   # ogni animazione in una sequenza di immagini, passaggi compresi: un foglio per animazione; per le cadute anche quanto il corpo affonda o galleggia
npm run scatti -- grind <cartella>        # un foglio per grind (foglio-soul.jpg): la posa da più lati e l'inclinazione, su ledge e rail del park di prova
npm run scatti -- fps <cartella>          # fps in 1920×1080 a 60 Hz: è la misura da riportare nei ticket
npm run scatti -- fps-libero <cartella>   # senza limite di fotogrammi: quanto margine resta
```

- **Opzioni:** `--luogo test-park` (`grind` usa sempre il park di prova; `animazioni` lì fa solo le cadute dal rail), `--personaggio capsula`, `--solo <nome>` (solo gli scatti del personaggio o le animazioni che cominciano così, per esempio `sole` o `spinta`, o i grind), `--indirizzo <url>` (di base `http://localhost:5173`).
- **Chrome:** lo strumento ne avvia uno suo, senza finestra. Se non è nella cartella solita di Windows, il percorso va nella variabile `CHROME`.
- **Fps:** durante la misura il computer non deve fare altro. Lo strumento chiede la scheda grafica integrata; quella usata è scritta nel risultato (`gpu`).
- **`persi`:** fotogrammi durati più di 25 ms; `primi_persi` dice quando.

## Struttura

```
docs/           game design, sistema di input, decisioni architetturali (adr/), piani
assets-src/     materiale sorgente degli asset, solo in locale (non versionato)
public/assets/  asset finali caricati dal gioco (GLB, texture, audio)
content/        dati dei contenuti (JSON): parametri (tuning/), trick (tricks/), superfici (surfaces/); in futuro personaggi, pattini
scripts/
  blender/      esportazione da Blender, costruzione dei luoghi (Tombstoned, park di prova) e di Angelo
  mocap/        dai dati di FreeMoCap alle animazioni (ADR 0013), quando arriva la prima
  assets/       controllo e ottimizzazione dei GLB, colori e immagini del Tombstoned
src/
  app/          composizione del gioco: registra i moduli (ADR 0006)
  core/         game loop, eventi, azioni astratte, schemi dei parametri
  platform/     Babylon, Havok, loader, dispositivi di input, tasti di servizio
  sim/          logica pura testabile senza browser (skater, grind, catalogo dei trick)
  world/        convenzioni degli asset e caricamento dei luoghi
  view/         rappresentazione 3D: skater, camera, ambiente, debug del livello
  ui/           HUD di debug, HUD del trick, pannello dei parametri
```

## Documentazione

- [Game design document](docs/game-design-document.md)
- [Sistema di input](docs/input-system.md)
- [Piano del primo traguardo](docs/piano-primo-traguardo.md)
- [Materiale di riferimento per gli skatepark](docs/riferimenti-skatepark.md)
- [Modo di lavorare](docs/modo-di-lavorare.md)
- [Decisioni architetturali](docs/adr/)

## Licenze

- **Codice:** [MIT](LICENSE).
- **Asset propri** (`public/assets/`, `content/`): **tutti i diritti riservati**. Non è consentito riutilizzarli o ridistribuirli senza autorizzazione.
- **Asset di terzi:** ognuno con la propria licenza, elencata in [CREDITS.md](CREDITS.md).
