import type { Scene } from "@babylonjs/core/scene";
import { DirectionalLight } from "@babylonjs/core/Lights/directionalLight";
import { HemisphericLight } from "@babylonjs/core/Lights/hemisphericLight";
import { ShadowGenerator } from "@babylonjs/core/Lights/Shadows/shadowGenerator";
import "@babylonjs/core/Lights/Shadows/shadowGeneratorSceneComponent";
import { Color3 } from "@babylonjs/core/Maths/math.color";
import { Matrix, Vector3 } from "@babylonjs/core/Maths/math.vector";
import { Effect } from "@babylonjs/core/Materials/effect";
import type { Material } from "@babylonjs/core/Materials/material";
import { MaterialPluginBase } from "@babylonjs/core/Materials/materialPluginBase";
import { PBRMaterial } from "@babylonjs/core/Materials/PBR/pbrMaterial";
import { ShaderMaterial } from "@babylonjs/core/Materials/shaderMaterial";
import { StandardMaterial } from "@babylonjs/core/Materials/standardMaterial";
import type { AbstractMesh } from "@babylonjs/core/Meshes/abstractMesh";
import { MeshBuilder } from "@babylonjs/core/Meshes/meshBuilder";
import { GOLDEN_HOUR as LOOK } from "./goldenHour";

const SHADOW_SIZE = 2048;
const SHADOW_HEIGHT = 4; // altezza sopra il suolo in cui le ombre devono cadere giuste (m)
const SUN_DISTANCE = 140; // distanza del sole dal centro dell'area in ombra (m)

/** Zona del luogo coperta dalla mappa d'ombra (metri, assi di Babylon): più è piccola, più le ombre sono nitide. */
export interface ShadowArea {
  readonly x: readonly [min: number, max: number];
  readonly z: readonly [min: number, max: number];
}

export interface DressOptions {
  /** Colori per nome del materiale; dove manca vale il colore del file 3D. */
  colors?: Readonly<Record<string, string>>;
  /** Luce di bordo, per staccare il personaggio dallo sfondo. */
  rim?: boolean;
}

/**
 * L'ambiente "Ora d'oro", uguale per tutti i luoghi: sole basso con ombre, luce e volta del cielo,
 * foschia, vignettatura. Li gestisce il gioco, non si esportano da Blender (ADR 0004).
 * La foschia sta nei materiali: chi entra in scena li prende da qui (`dress` o `flatMaterial`).
 */
export class Environment {
  private readonly shadows: ShadowGenerator;

  constructor(
    private readonly scene: Scene,
    shadowArea: ShadowArea,
  ) {
    scene.clearColor = Color3.FromHexString(LOOK.dome.horizon).toColor4(1);
    addSkyLight(scene);
    this.shadows = addSun(scene, shadowArea);
    addDome(scene);
    addVignette(scene);
  }

  /** Materiale opaco a tinta unita, con la foschia. */
  flatMaterial(name: string, rim = false): StandardMaterial {
    const material = new StandardMaterial(name, this.scene);
    material.specularColor = Color3.Black();
    material.maxSimultaneousLights = 2;
    new LookPlugin(material, rim);
    return material;
  }

  /** Sostituisce i materiali caricati dal file 3D con quelli dello stile; le mesh opache fanno e ricevono ombra, se il file non dice altro. */
  dress(meshes: readonly AbstractMesh[], { colors = {}, rim = false }: DressOptions = {}): void {
    const made = new Map<Material, StandardMaterial>();
    const casters: AbstractMesh[] = [];
    for (const mesh of meshes) {
      const source = mesh.material;
      if (!source) continue;
      let material = made.get(source);
      if (!material) {
        material = this.flatMaterial(source.name, rim);
        material.backFaceCulling = source.backFaceCulling;
        if (source instanceof PBRMaterial) {
          material.diffuseColor = source.albedoColor.toGammaSpace();
          material.diffuseTexture = source.albedoTexture;
          if (source.needAlphaBlending()) {
            material.alpha = source.alpha;
            material.useAlphaFromDiffuseTexture = source.albedoTexture !== null;
            if (material.diffuseTexture) material.diffuseTexture.hasAlpha = true;
          }
        }
        const color = colors[source.name];
        if (color) material.diffuseColor = Color3.FromHexString(color);
        made.set(source, material);
      }
      mesh.material = material;
      // `shadows` è una proprietà del file (ADR 0004): "receive" = non proietta, "none" = fuori dalle ombre
      const shadows: unknown = mesh.metadata?.gltf?.extras?.shadows;
      mesh.receiveShadows = shadows !== "none" && material.alpha === 1; // le reti trasparenti no: in ombra si noterebbero troppo
      if (shadows !== "none" && shadows !== "receive") casters.push(mesh);
    }
    this.castShadows(casters);
  }

  castShadows(meshes: readonly AbstractMesh[]): void {
    for (const mesh of meshes) this.shadows.addShadowCaster(mesh, false);
  }
}

// --- Materiali ------------------------------------------------------------------------------

function glslVector(v: Vector3): string {
  return `vec3(${v.x.toFixed(4)}, ${v.y.toFixed(4)}, ${v.z.toFixed(4)})`;
}

function glslColor(hex: string, scale = 1): string {
  const c = Color3.FromHexString(hex).scale(scale);
  return glslVector(new Vector3(c.r, c.g, c.b));
}

function sunTravel(): Vector3 {
  return new Vector3(...LOOK.sunDirection).normalize();
}

/** Colore della foschia e del cielo all'orizzonte in una direzione: più caldo verso il sole. */
function hazeCode(): string {
  const toSun = sunTravel().scale(-1);
  return `
vec3 lookHaze(vec3 d) {
  float g = max(0.0, dot(normalize(vec3(d.x, 0.0, d.z) + 1e-5), ${glslVector(new Vector3(toSun.x, 0, toSun.z).normalize())}));
  return mix(${glslColor(LOOK.dome.horizon)}, ${glslColor(LOOK.dome.glow)}, g * g * g);
}`;
}

/** I colori dei vertici sono lineari nel file glTF; i materiali dello stile lavorano con i colori sRGB. */
const VERTEX_COLOR_CODE = `
#ifdef VERTEXCOLOR
vColor.rgb = mix(12.92 * vColor.rgb, 1.055 * pow(vColor.rgb, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, vColor.rgb));
#endif`;

/** Tinte vivaci e ledge accesi anche in ombra, luce di bordo, foschia secondo distanza e direzione del sole. */
class LookPlugin extends MaterialPluginBase {
  constructor(
    material: Material,
    private readonly rim: boolean,
  ) {
    super(material, "Look", 200, undefined, false);
    this._pluginManager._addPlugin(this); // dopo il costruttore base: getCustomCode usa il campo qui sopra
    this._enable(true);
  }

  override getClassName(): string {
    return "LookPlugin";
  }

  override getCustomCode(type: string): { [point: string]: string } | null {
    if (type === "vertex") return { CUSTOM_VERTEX_MAIN_END: VERTEX_COLOR_CODE };
    if (type !== "fragment") return null;
    const { fog, rim } = LOOK;
    return {
      CUSTOM_FRAGMENT_DEFINITIONS: hazeCode(),
      CUSTOM_FRAGMENT_BEFORE_FRAGCOLOR: `
vec3 lookTint = baseColor.rgb * diffuseColor;
float lookSaturation = max(lookTint.r, max(lookTint.g, lookTint.b)) - min(lookTint.r, min(lookTint.g, lookTint.b));
color.rgb = mix(color.rgb, max(color.rgb, lookTint), ${LOOK.glow.toFixed(2)} * smoothstep(0.28, 0.7, lookSaturation));
color.rgb = mix(color.rgb, max(color.rgb, lookTint), ${LOOK.ledgeGlow.toFixed(2)} * (1.0 - step(0.01, distance(lookTint, ${glslColor(LOOK.ledgeTop)}))));
vec3 lookRay = vPositionW - vEyePosition.xyz;
float lookDistance = length(lookRay);
${this.rim ? `float lookEdge = 1.0 - max(0.0, dot(normalW, -lookRay / lookDistance));
color.rgb += ${glslColor(rim.color, rim.strength)} * lookEdge * lookEdge * lookEdge;` : ""}
float lookFog = ${fog.max.toFixed(3)} * (1.0 - exp(-max(0.0, lookDistance - ${fog.start.toFixed(1)}) * ${fog.density.toFixed(5)}));
color.rgb = mix(color.rgb, lookHaze(lookRay), lookFog);`,
    };
  }
}

// --- Luci, cielo, vignettatura -----------------------------------------------------------------

function addSkyLight(scene: Scene): void {
  const sky = new HemisphericLight("sky", Vector3.Up(), scene);
  sky.diffuse = Color3.FromHexString(LOOK.sky.up);
  sky.groundColor = Color3.FromHexString(LOOK.sky.down);
  sky.specular = Color3.Black();
  sky.intensity = LOOK.sky.intensity;
}

/** Il sole e la sua unica mappa d'ombra, inquadrata sull'area del luogo in cui si pattina. */
function addSun(scene: Scene, area: ShadowArea): ShadowGenerator {
  const direction = sunTravel();
  const sun = new DirectionalLight("sun", direction, scene);
  sun.diffuse = Color3.FromHexString(LOOK.sun.color);
  sun.specular = Color3.Black();
  sun.intensity = LOOK.sun.intensity;
  const center = new Vector3((area.x[0] + area.x[1]) / 2, 0, (area.z[0] + area.z[1]) / 2);
  sun.position = center.subtract(direction.scale(SUN_DISTANCE));
  sun.autoUpdateExtends = false;
  sun.autoCalcShadowZBounds = false;
  const view = Matrix.LookAtLH(sun.position, sun.position.add(direction), Vector3.Up());
  const corners = area.x.flatMap((x) =>
    [0, SHADOW_HEIGHT].flatMap((y) => area.z.map((z) => Vector3.TransformCoordinates(new Vector3(x, y, z), view))),
  );
  sun.orthoLeft = Math.min(...corners.map((c) => c.x));
  sun.orthoRight = Math.max(...corners.map((c) => c.x));
  sun.orthoBottom = Math.min(...corners.map((c) => c.y));
  sun.orthoTop = Math.max(...corners.map((c) => c.y));
  sun.shadowMinZ = 20;
  sun.shadowMaxZ = 260;
  const shadows = new ShadowGenerator(SHADOW_SIZE, sun);
  shadows.usePercentageCloserFiltering = true;
  shadows.filteringQuality = ShadowGenerator.QUALITY_MEDIUM;
  shadows.bias = 0.0012;
  shadows.normalBias = 0.02;
  return shadows;
}

/** Volta del cielo sfumata, con il disco del sole. */
function addDome(scene: Scene): void {
  Effect.ShadersStore.skyDomeVertexShader = `precision highp float; attribute vec3 position; uniform mat4 worldViewProjection; varying vec3 vDir;
void main() { vDir = position; gl_Position = worldViewProjection * vec4(position, 1.0); }`;
  Effect.ShadersStore.skyDomeFragmentShader = `precision highp float; varying vec3 vDir; ${hazeCode()}
void main() {
  vec3 d = normalize(vDir);
  float h = max(0.0, d.y);
  vec3 c = mix(${glslColor(LOOK.dome.low)}, lookHaze(d), ${LOOK.dome.haze.toFixed(2)} * (1.0 - smoothstep(0.0, 0.07, h)));
  c = mix(c, ${glslColor(LOOK.dome.middle)}, smoothstep(0.04, 0.2, h));
  c = mix(c, ${glslColor(LOOK.dome.top)}, smoothstep(0.15, 0.7, h));
  float a = dot(d, ${glslVector(sunTravel().scale(-1))});
  c = mix(c, ${glslColor(LOOK.dome.sun)}, min(1.0, 0.6 * pow(max(0.0, a), 24.0) + smoothstep(0.9975, 0.9985, a)));
  gl_FragColor = vec4(min(c, 1.0), 1.0);
}`;
  const material = new ShaderMaterial("sky-dome", scene, "skyDome", { attributes: ["position"], uniforms: ["worldViewProjection"] });
  material.backFaceCulling = false;
  material.disableDepthWrite = true;
  const dome = MeshBuilder.CreateSphere("sky-dome", { diameter: 1500, segments: 16 }, scene);
  dome.material = material;
  dome.infiniteDistance = true;
  dome.isPickable = false;
}

/** Bordi più scuri: un velo sopra il canvas e sotto l'HUD, che non costa nulla alla scena. */
function addVignette(scene: Scene): void {
  const veil = document.createElement("div");
  veil.className = "vignette";
  veil.style.setProperty("--strength", String(LOOK.vignette));
  scene.getEngine().getRenderingCanvas()?.after(veil);
}
