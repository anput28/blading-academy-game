"""Costruisce il modello di Angelo dalle foto, tutte le fasi in fila (ADR 0013, fase 1).

Va lanciato con un Python che ha mediapipe (e il modello face_landmarker.task di MediaPipe):
    python scripts/blender/crea_angelo.py <face_landmarker.task> [blender.exe]

Usa le foto e i dati in assets-src/characters/angelo/ (solo in locale):
- viso-avanti.jpeg, viso-lato.jpeg: primi piani;
- punti/viso-avanti.json: punti del viso della foto (punti_viso.py);
- punti/profilo.json: linea del profilo (profilo_viso.py);
le mappe della barba (maschera_barba.py) si rifanno a ogni costruzione.
Scrive i file intermedi in assets-src/characters/angelo/lavoro/ e il risultato in
assets-src/characters/angelo/angelo.blend.
"""

import os
import subprocess
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
RADICE = os.path.abspath(os.path.join(QUI, "..", ".."))
ANGELO = os.path.join(RADICE, "assets-src", "characters", "angelo")
LAVORO = os.path.join(ANGELO, "lavoro")
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"


def run(cmd):
    print(">", " ".join(os.path.basename(c) if os.path.isabs(c) else c for c in cmd))
    res = subprocess.run(cmd, capture_output=True, text=True)
    for line in (res.stdout + res.stderr).splitlines():
        if any(k in line for k in ("salvato", "punti", "barba", "viso adattato", "distanza", "profilo:", "spostamento",
                                   "Error", "Traceback", "File \"", "raise", "Exception")):
            print("   ", line)
    if res.returncode != 0:
        raise SystemExit(f"fallito: {cmd[0]}")


def main():
    model = sys.argv[1]
    blender = sys.argv[2] if len(sys.argv) > 2 else BLENDER
    os.makedirs(LAVORO, exist_ok=True)
    corpo = os.path.join(QUI, "angelo_corpo.py")
    base = os.path.join(LAVORO, "angelo_base.blend")
    run([blender, "-b", "--python", corpo, "--", LAVORO, "base"])
    run([sys.executable, os.path.join(QUI, "punti_viso.py"), os.path.join(LAVORO, "viso_modello.png"), model,
         os.path.join(LAVORO, "punti_modello.json"), os.path.join(LAVORO, "viso_modello_punti.jpg")])
    run([blender, "-b", base, "--python", corpo, "--", LAVORO, "punti3d"])
    run([sys.executable, os.path.join(QUI, "bersagli_viso.py"), os.path.join(ANGELO, "punti", "viso-avanti.json"),
         os.path.join(ANGELO, "punti", "profilo.json"), os.path.join(LAVORO, "modello_3d.json"),
         os.path.join(LAVORO, "bersagli_viso.json")])
    run([sys.executable, os.path.join(QUI, "maschera_barba.py"), ANGELO, os.path.join(ANGELO, "punti")])
    run([blender, "-b", base, "--python", corpo, "--", LAVORO, "finale", os.path.join(ANGELO, "angelo.blend")])


if __name__ == "__main__":
    main()
