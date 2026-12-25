import type { Scene } from "@babylonjs/core/scene";
import { Color3 } from "@babylonjs/core/Maths/math.color";
import { Effect } from "@babylonjs/core/Materials/effect";
import { ShaderMaterial } from "@babylonjs/core/Materials/shaderMaterial";
import { Mesh } from "@babylonjs/core/Meshes/mesh";
import { VertexData } from "@babylonjs/core/Meshes/mesh.vertexData";
import { GOLDEN_HOUR } from "./goldenHour";

/**
 * Polvere sospesa nell'aria: granelli chiari che vagano piano attorno alla camera. Li muove la scheda
 * grafica: ogni granello ha un posto fisso nel mondo e, quando la camera si allontana, ricompare
 * dall'altro lato del volume. Un solo disegno, nessun lavoro per il processore.
 */
export function addDust(scene: Scene, seconds: () => number): void {
  const { color, count, box, height, size, opacity } = GOLDEN_HOUR.dust;
  Effect.ShadersStore.dustVertexShader = `precision highp float;
attribute vec3 position;
uniform mat4 viewProjection; uniform vec3 eye; uniform float time; uniform float pixels;
varying float vAlpha;
const vec3 BOX = vec3(${box.toFixed(1)}, ${height.toFixed(1)}, ${box.toFixed(1)});
void main() {
  float phase = position.x * 40.0;
  vec3 wander = vec3(sin(time * 0.31 + phase), sin(time * 0.23 + phase * 1.7), cos(time * 0.27 + phase * 2.3)) * 0.35;
  vec3 p = position * BOX + wander + vec3(0.22, 0.03, 0.12) * time;
  p.xz = eye.xz + mod(p.xz - eye.xz + BOX.xz * 0.5, BOX.xz) - BOX.xz * 0.5;
  p.y = mod(p.y, BOX.y);
  float away = distance(p, eye);
  gl_Position = viewProjection * vec4(p, 1.0);
  float grain = 0.6 + 0.8 * fract(position.y * 91.7);
  gl_PointSize = max(1.5, pixels * ${size.toFixed(4)} * grain / away);
  // si spegne vicino alla camera, ai bordi del volume e, piano, girando nella luce
  vAlpha = ${opacity.toFixed(2)} * smoothstep(1.0, 3.0, away) * (1.0 - smoothstep(BOX.x * 0.3, BOX.x * 0.5, away))
    * smoothstep(0.0, 0.4, p.y) * (1.0 - smoothstep(BOX.y - 1.0, BOX.y, p.y)) * (0.55 + 0.45 * sin(time * 0.9 + phase * 3.1));
}`;
  Effect.ShadersStore.dustFragmentShader = `precision highp float; varying float vAlpha; uniform vec3 tint;
void main() { gl_FragColor = vec4(tint, vAlpha * (1.0 - smoothstep(0.2, 0.5, length(gl_PointCoord - 0.5)))); }`;

  const material = new ShaderMaterial("dust", scene, "dust", {
    attributes: ["position"],
    uniforms: ["viewProjection", "eye", "time", "pixels", "tint"],
    needAlphaBlending: true,
  });
  material.pointsCloud = true;
  material.disableDepthWrite = true;
  material.backFaceCulling = false;
  material.setColor3("tint", Color3.FromHexString(color));
  material.onBindObservable.add(() => {
    const camera = scene.activeCamera!;
    material.setVector3("eye", camera.globalPosition);
    material.setFloat("time", seconds());
    material.setFloat("pixels", scene.getEngine().getRenderHeight() / (2 * Math.tan(camera.fov / 2)));
  });

  // posizioni 0..1 sparse in modo regolare e ripetibile (sequenza R3)
  const data = new VertexData();
  data.positions = Array.from({ length: count }, (_, i) => [0.8191725, 0.6710436, 0.5497005].map((k) => (0.5 + k * (i + 1)) % 1)).flat();
  data.indices = Array.from({ length: count }, (_, i) => i);
  const mesh = new Mesh("dust", scene);
  data.applyToMesh(mesh);
  mesh.material = material;
  mesh.alwaysSelectAsActiveMesh = true;
  mesh.isPickable = false;
}
