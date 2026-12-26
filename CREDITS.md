# Crediti e licenze degli asset di terzi

Ogni asset di terzi (musica, suoni, texture, font, modelli…) presente nel repository deve essere registrato qui, con la sua licenza (vedi `docs/adr/0003-licenze.md`). Un asset non registrato non può essere aggiunto.

| File | Autore | Fonte | Licenza |
|---|---|---|---|
| `public/assets/characters/angelo/angelo.glb`: corpo di partenza (testa, mani), scheletro e pesi delle ossa; semplificati e ricolorati da script. Vestiti, barba, capelli, casco, polsiere e pattini sono originali | Comunità MakeHuman | [MakeHuman](https://static.makehumancommunity.org/) tramite l'estensione MPFB di Blender | CC0 |

## Dipendenze software

| Libreria | Licenza |
|---|---|
| [Babylon.js](https://github.com/BabylonJS/Babylon.js) | Apache 2.0 |
| [Havok Physics per Babylon.js](https://www.npmjs.com/package/@babylonjs/havok) | MIT |
| [meshoptimizer](https://github.com/zeux/meshoptimizer), decoder distribuito in `vendor/meshopt_decoder.js` | MIT |
| [glTF Transform](https://gltf-transform.dev/) (solo pipeline degli asset) | MIT |
| [sharp](https://sharp.pixelplumbing.com/) (solo pipeline degli asset) | Apache 2.0 |
