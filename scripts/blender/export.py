"""Esporta la scena Blender corrente in GLB con le impostazioni della pipeline (ADR 0004).

Uso da riga di comando:
    blender -b <file.blend> --python scripts/blender/export.py -- <output.glb>

Senza argomento, il file viene scritto in ``export/<nome-file>.glb`` accanto al .blend.
Può essere eseguito anche dentro Blender (es. via MCP) chiamando ``export_glb(path)``.
"""

import os
import sys

import bpy

def default_output_path() -> str:
    blend_path = bpy.data.filepath
    if not blend_path:
        raise RuntimeError("Il file .blend non è salvato: indica il percorso di output.")
    folder, filename = os.path.split(blend_path)
    name = os.path.splitext(filename)[0]
    return os.path.join(folder, "export", f"{name}.glb")


def export_glb(output_path: str) -> str:
    output_path = os.path.abspath(output_path)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=output_path,
        export_format="GLB",
        export_yup=True,          # glTF usa Y in alto
        export_apply=True,        # applica i modificatori
        export_extras=True,       # proprietà personalizzate -> extras (surface, kind…)
        use_mesh_edges=True,      # spigoli liberi: servono per le polilinee GRIND_
        use_mesh_vertices=False,
        export_cameras=False,
        export_lights=False,      # le luci sono gestite dal gioco
        use_visible=False,        # esporta anche gli oggetti nascosti (COL_, GRIND_)
        export_materials="EXPORT",
        export_image_format="AUTO",
    )
    print(f"[export] scritto {output_path}")
    return output_path


def main() -> None:
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    export_glb(args[0] if args else default_output_path())


if __name__ == "__main__":
    main()
