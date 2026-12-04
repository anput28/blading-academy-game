# ADR 0001 — Stack tecnologico

- **Stato:** Accettato
- **Data:** 2026-12-03
- **Decisore:** Angelo (Project Manager / Design Architect)

## Contesto

Il gioco è un simulatore 3D in terza persona di pattinaggio aggressive, da eseguire nei browser moderni e da pubblicare su itch.io o GitHub Pages (vedi `game-design-document.md`). Servono: fisica per il movimento su rampe, bowl e grind; animazioni dello skater con blending tra stati e condivise tra personaggi; audio legato alle superfici; buone prestazioni; una code base manutenibile nel tempo.

## Opzioni valutate

1. **Three.js + Rapier**: libreria di rendering leggera e molto diffusa. Fisica, animazioni avanzate, audio e strumenti di debug vanno integrati a mano.
2. **Babylon.js + Havok**: motore di gioco web completo, scritto in TypeScript, con fisica Havok, Inspector, blending e retargeting delle animazioni, motore audio e attenzione alla retrocompatibilità.
3. **Unity / Godot con export web**: scartati per il peso delle build web, il supporto debole su mobile e il distacco dal web development.

## Decisione

**Babylon.js + Havok Physics + TypeScript + Vite.**

- Il movimento dello skater è un **controller su misura con macchina a stati** (rolling, airborne, grinding, bailing). Havok serve per le collisioni e le interrogazioni della scena (raycast e shape cast), non per simulare lo skater come corpo rigido.
- La simulazione gira a **passo fisso di 60 Hz**.
- Asset in **glTF/GLB** esportati da Blender, ottimizzati con gltf-transform (Draco/meshopt, KTX2).
- Menu e HUD in **HTML/CSS** sopra il canvas.

## Conseguenze

- **Positive:** meno codice infrastrutturale da scrivere e mantenere. L'Inspector permette di regolare la fisica a gioco avviato, il retargeting permette di condividere le animazioni tra i personaggi, i tipi TypeScript sono nativi e le API stabili nel tempo.
- **Negative:** il bundle iniziale è più pesante di quello di Three.js e ci sono meno esempi e tutorial della community.
- **Neutre:** la pipeline Blender → GLB e le convenzioni sugli asset non dipendono dal motore.
