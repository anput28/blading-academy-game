# ADR 0004 — Convenzioni degli asset e pipeline Blender → gioco

- **Stato:** Accettato
- **Data:** 2026-12-03
- **Decisore:** Angelo (Project Manager / Design Architect)

## Contesto

I luoghi vengono modellati in Blender e caricati nel gioco come file GLB (ADR 0001). Oltre alla grafica, il gioco deve sapere quali superfici sono collisioni, quali sono grindabili e con quale materiale, e da dove parte lo skater. Il formato glTF trasporta i nomi degli oggetti e le proprietà personalizzate (custom properties, esportate come `extras`), ma **non le curve di Blender**.

## Decisione

### Convenzioni di nomi e proprietà

| Prefisso | Cos'è | Proprietà personalizzate | Nel gioco |
|---|---|---|---|
| *(nessuno)* | Geometria visibile | `shadows` (facoltativa): `receive` \| `none` | Solo grafica, nessuna collisione. Di base fa e riceve ombra; con `receive` la riceve soltanto, con `none` resta fuori dalle ombre |
| `COL_` | Mesh di collisione semplificata | `surface`: `concrete` \| `metal` \| `wood` | Invisibile, corpo fisico statico |
| `GRIND_` | Polilinea di grind: **solo vertici e spigoli, nessuna faccia** | `surface` (obbligatoria): `metal` \| `concrete` \| `wood`; `kind` (facoltativa): `rail` \| `ledge` \| `coping` | Invisibile, superficie grindabile |
| `SPAWN_` | Empty | — | Posizione e orientamento di partenza dello skater |

Regole:
- **Grafica e collisioni sono separate:** le collisioni sono forme semplificate e indipendenti dal dettaglio grafico.
- **1 unità di Blender = 1 metro**, trasformazioni applicate (scala 1) prima dell'esportazione.
- **Collezioni:** `visual`, `collision`, `grind`, `markers`.
- **Una polilinea `GRIND_` è una catena continua**: un oggetto può contenerne più di una, ma senza biforcazioni.
- **Immagini esterne** (Angelo, 2026-12-25, branch `alternative-dev`): un materiale con la proprietà `image` (es. `graffiti.png`) prende l'immagine da un file accanto al GLB, che si sostituisce senza toccare la geometria. `npm run assets` controlla che il file ci sia.
- **Colori nei vertici:** la grafica può avere le tinte unite nei vertici (`COLOR_0`) invece che in tanti materiali, così si unisce in poche mesh.
- **File in minuscolo con trattini:** `public/assets/locations/<luogo>/<luogo>.glb`.

### Pipeline

1. **Esportazione** con lo script versionato `scripts/blender/export.py` (impostazioni sempre uguali: GLB, Y in alto, proprietà personalizzate, spigoli liberi, modificatori applicati, senza camere e luci). L'output va in `assets-src/…/export/` (solo locale).
2. **Controllo e ottimizzazione** con `npm run assets`: verifica le convenzioni e i limiti di peso, poi ottimizza (rimozione dei dati inutilizzati e dei duplicati, quantizzazione e compressione della geometria con meshopt, texture WebP) e scrive in `public/assets/`.
3. **Caricamento nel gioco:** `src/world/` interpreta i prefissi e crea collisioni, linee di grind e punto di partenza.

## Conseguenze

- Per aggiungere o modificare un luogo non serve toccare il codice: basta rispettare le convenzioni ed esportare.
- Un file che non rispetta le convenzioni viene **bloccato** prima di entrare nel repository.
- Le linee di grind vanno tracciate a mano: è un lavoro in più, ma dà il controllo esatto su dove si può grindare.
- **Compressione meshopt con decoder servito in locale.** Di default Babylon scarica il decoder dal proprio CDN in fase di esecuzione. Noi invece copiamo il decoder (`meshopt_decoder.js`, circa 29 KB, WebAssembly incorporato) dal pacchetto npm `meshoptimizer` in `public/vendor/`, tramite `scripts/copy-vendor.ts` prima di `dev` e `build`. Babylon è configurato per usarlo (`src/core/loaders.ts`). Il gioco non dipende da server esterni, ed encoder e decoder hanno sempre la stessa versione. Draco è scartato perché il suo decoder è molto più pesante.
- Il formato di texture KTX2 (più efficiente per la memoria della GPU) è rimandato a quando arriveranno le texture vere, perché richiede un tool esterno.
