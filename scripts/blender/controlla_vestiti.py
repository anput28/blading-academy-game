"""Misura quanto i pezzi di un personaggio si attraversano in tutte le sue animazioni.

    blender -b assets-src/characters/angelo/angelo-stilizzato.blend --python scripts/blender/controlla_vestiti.py [-- push idle ...]

Dopo `--` si possono indicare solo alcune animazioni, anche per dividere il lavoro in più processi.
Per ogni animazione stampa la profondità massima (mm) e quanti vertici superano la tolleranza:
- jeans: parte coperta dalla felpa a riposo che ne esce;
- pattino: parte del pattino (gambale e scarpa) coperta dai jeans a riposo che ne esce;
- orlo: vertici dei jeans coperti a riposo da felpa e orlo che restano scoperti (solo il numero);
- braccia: mani, polsiere e maniche che entrano nei jeans.
"""

import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

TOLERANCE = 0.006
STEP = 4  # un fotogramma ogni quattro
COVERED = 0.02  # quanto un punto dev'essere coperto a riposo per contare: sull'orlo è normale che il tessuto si sposti
DIRECTIONS = [Vector(d).normalized() for d in ((0.31, 0.87, 0.38), (-0.71, 0.25, 0.66), (0.52, -0.6, -0.61))]


def posed(name):
    return [o.evaluated_get(bpy.context.evaluated_depsgraph_get()) for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(name)]


def points(name):
    return [v.co.copy() for obj in posed(name) for v in obj.data.vertices]


def boot_points():
    return points("gambale") + points("scarpa")


def tree(name):
    verts, faces = [], []
    for obj in posed(name):
        start = len(verts)
        verts += [v.co.copy() for v in obj.data.vertices]
        faces += [[start + i for i in p.vertices] for p in obj.data.polygons]
    return BVHTree.FromPolygons(verts, faces)


def crossings(surface, origin, direction):
    count = 0
    while (hit := surface.ray_cast(origin, direction)[0]) is not None and count < 50:
        count += 1
        origin = hit + direction * 1e-5
    return count


def depth(surface, p):
    """Distanza dalla superficie: positiva dentro, negativa fuori. Tre raggi votano: uno solo può sfiorare uno spigolo."""
    inside = sum(crossings(surface, p, d) % 2 for d in DIRECTIONS) >= 2
    distance = surface.find_nearest(p)[3]
    return distance if inside else -distance


def uncovered(cloth, jeans, chosen):
    """I vertici dei jeans che, guardando verso l'esterno, non hanno più il tessuto della felpa davanti."""
    mesh = jeans.data
    return [i for i in chosen if cloth.ray_cast(mesh.vertices[i].co, mesh.vertices[i].normal, 0.08)[0] is None]


def main():
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    torso, jeans = tree("felpa"), tree("jeans")
    hidden_jeans = [i for i, p in enumerate(points("jeans")) if depth(torso, p) > COVERED]
    hidden_boot = [i for i, p in enumerate(boot_points()) if depth(jeans, p) > COVERED]
    legs = posed("jeans")[0]
    low = min(p.z for p in points("orlo")) + 0.008
    waist = [v.index for v in legs.data.vertices if v.co.z > low and abs(v.normal.z) < 0.7]
    exposed = set(uncovered(tree(("felpa", "orlo")), legs, waist))
    waist = [i for i in waist if i not in exposed]
    sleeve = [i for i, v in enumerate(bpy.data.objects["felpa"].data.vertices) if abs(v.co.x) > 0.27]
    wanted = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [a.name for a in bpy.data.actions]
    for action in sorted((bpy.data.actions[name] for name in wanted), key=lambda a: a.name):
        rig.animation_data.action = action
        rig.animation_data.action_slot = action.slots[0]
        worst = {"jeans": (0.0, 0, 0), "pattino": (0.0, 0, 0), "braccia": (0.0, 0, 0)}
        hem = (0, 0)
        for frame in range(0, int(action.frame_end) + 1, STEP):
            bpy.context.scene.frame_set(frame)
            torso, jeans = tree("felpa"), tree("jeans")
            now, boot, cloth = points("jeans"), boot_points(), points("felpa")
            hem = max(hem, (len(uncovered(tree(("felpa", "orlo")), posed("jeans")[0], waist)), frame))
            arms = points("mani") + points("polsiera") + [cloth[i] for i in sleeve]
            for name, depths in (("jeans", [-depth(torso, now[i]) for i in hidden_jeans]), ("pattino", [-depth(jeans, boot[i]) for i in hidden_boot]),
                                 ("braccia", [depth(jeans, p) for p in arms])):
                found = (max(depths), sum(d > TOLERANCE for d in depths), frame)
                worst[name] = max(worst[name], found)
        print(f"[vestiti] {action.name:18}", "  ".join(f"{k} {d * 1000:5.0f} mm ({n:3} vertici, f{f})" for k, (d, n, f) in worst.items()), f"  orlo {hem[0]:3} vertici (f{hem[1]})")


if __name__ == "__main__":
    main()
