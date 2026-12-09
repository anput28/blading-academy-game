# Crediti e licenze degli asset di terzi

Ogni asset di terzi (musica, suoni, texture, font, modelli…) presente nel repository deve essere registrato qui, con la sua licenza (vedi `docs/adr/0003-licenze.md`). Un asset non registrato non può essere aggiunto.

| File | Autore | Fonte | Licenza |
|---|---|---|---|
| `public/assets/characters/angelo/angelo.glb`: corpo, pelle, occhi, sopracciglia, completo `male_casualsuit04` (ridipinto e allargato; i jeans diventano cargo con tasche laterali); le scarpe `shoes03` servono solo a misurare il piede e non sono nel file | Comunità di MakeHuman | Asset di sistema di [MakeHuman](http://www.makehumancommunity.org/), caricati con MPFB (ADR 0009) | CC0 |

## Dipendenze software

| Libreria | Licenza |
|---|---|
| [Babylon.js](https://github.com/BabylonJS/Babylon.js) | Apache 2.0 |
| [Havok Physics per Babylon.js](https://www.npmjs.com/package/@babylonjs/havok) | MIT |
| [meshoptimizer](https://github.com/zeux/meshoptimizer), decoder distribuito in `vendor/meshopt_decoder.js` | MIT |
| [glTF Transform](https://gltf-transform.dev/) (solo pipeline degli asset) | MIT |
| [sharp](https://sharp.pixelplumbing.com/) (solo pipeline degli asset) | Apache 2.0 |
| [MPFB](https://github.com/makehumancommunity/mpfb2), estensione di Blender (solo per generare l'avatar, non distribuita) | GPL 3.0 |
