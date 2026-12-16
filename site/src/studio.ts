import * as T from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

const { cos, sin, PI } = Math;
function sculpture() {
  const geometry = new RoundedBoxGeometry(1.86, 1.6, 0.102, 2, 0.042);
  const metal = new T.MeshStandardMaterial({ metalness: 1, roughness: 0.2 });
  const fins = new T.InstancedMesh(geometry, metal, 116);
  const tool = new T.Object3D();
  tool.up.set(0, 1, 0);
  const point = (t: number) =>
    new T.Vector3(
      2.65 * cos(t) + 0.36 * sin(2 * t),
      1.58 * sin(t) + 0.93 * cos(2 * t + 0.7),
      -1.05 * sin(2 * t + 0.6),
    );
  const plates = Array.from({ length: 116 }, (_, i) => {
    const t = (i * 2 * PI) / 116;
    const fault = i >= 45 && i <= 55;
    fins.setColorAt(
      i,
      new T.Color(fault ? 0xff501e : i >= 92 && i <= 103 ? 0x262837 : 0xd3d9eb),
    );
    tool.position.copy(point(t));
    tool.lookAt(point(t + 0.005));
    tool.rotateZ(t * 2.5 + 0.5);
    return {
      fault,
      position: tool.position.clone(),
      rotation: tool.quaternion.clone(),
    };
  });
  fins.frustumCulled = false;
  function spread(amount: number) {
    plates.forEach(({ fault, position, rotation }, i) => {
      tool.position.copy(position).multiplyScalar(1 + amount * 0.33);
      tool.quaternion.copy(rotation);
      if (fault) {
        tool.position.z += amount * 3 + 0.12 * cos(i);
        tool.quaternion.slerp(new T.Quaternion(), amount * 0.85);
      }
      tool.updateMatrix();
      fins.setMatrixAt(i, tool.matrix);
    });
    fins.instanceMatrix.needsUpdate = true;
  }
  spread(0);
  return { fins, spread };
}
function flightCase() {
  const root = new T.Group(),
    lid = new T.Group();
  root.add(lid);
  lid.position.set(0, 0.88, -1.05);
  const yellow = new T.MeshStandardMaterial({
    color: 0xe5970d,
    roughness: 0.37,
    metalness: 0.14,
  });
  const black = new T.MeshStandardMaterial({
    color: 0x19171a,
    roughness: 0.35,
    metalness: 0.25,
  });
  const steel = new T.MeshStandardMaterial({
    color: 0x999999,
    metalness: 0.95,
    roughness: 0.27,
  });
  function box(
    x: number,
    y: number,
    z: number,
    w: number,
    h: number,
    d: number,
    m: T.Material,
    r: number,
    top = false,
  ) {
    const part = new T.Mesh(new RoundedBoxGeometry(w, h, d, 2, r), m);
    part.position.set(x, y, z);
    if (top) part.position.sub(lid.position);
    (top ? lid : root).add(part);
    return part;
  }
  box(0, -0.46, 0, 5.04, 2.54, 2.1, yellow, 0.18);
  box(0, 0.83, 0, 5.12, 0.14, 2.16, black, 0.045);
  box(0, 1.32, 0, 5.14, 0.84, 2.2, yellow, 0.12, true);
  const seam = new T.MeshBasicMaterial({ color: 0x78caff });
  box(0, 0.916, 0, 5, 0.04, 2.12, seam, 0.01);
  box(0, 0.95, 0, 4.94, 0.05, 2.04, black, 0.02);
  box(0, 0.89, 0, 4.72, 0.07, 1.88, black, 0.03, true);
  for (let i = 0; i < 13; i++)
    box(
      0,
      0.98,
      -0.85 + i * 0.14,
      4.55,
      0.04,
      0.045,
      i % 4 === 0 ? yellow : seam,
      0.02,
    );
  for (const x of [-2.22, -1.91, 1.91, 2.22]) {
    box(x, -0.47, 0, 0.23, 2.52, 2.31, yellow, 0.06);
    box(x, 1.33, 0, 0.23, 0.92, 2.29, yellow, 0.06, true);
  }
  for (const x of [-1.48, 1.48]) {
    box(x, 0.73, 1.14, 0.48, 1.08, 0.164, black, 0.06, true);
    box(x, 0.61, 1.24, 0.376, 0.52, 0.112, steel, 0.04, true);
    box(x, 0.66, 1.32, 0.32, 0.32, 0.06, black, 0.04, true);
    for (const y of [0.32, 1.13])
      box(x, y, 1.24, 0.12, 0.07, 0.05, steel, 0.015, true);
  }
  box(0, 1.3, 1.13, 2.06, 0.33, 0.18, black, 0.07, true);
  box(0, 1.19, 1.33, 1.84, 0.216, 0.24, black, 0.08, true);
  for (const x of [-0.84, 0.84])
    box(x, 1.26, 1.22, 0.236, 0.29, 0.46, black, 0.05, true);
  for (const z of [-0.71, -0.42, 0.42, 0.71])
    box(0, 1.735, z, 3.3, 0.11, 0.132, yellow, 0.033, true);
  for (let i = 0; i < 9; i++)
    box(2.524, -0.42, -0.68 + i * 0.17, 0.11, 2.04, 0.08, yellow, 0.039);
  box(0, -0.55, 1.066, 3.22, 1.21, 0.044, black, 0.02);
  const label = document.createElement("canvas");
  label.width = 1024;
  label.height = 384;
  const ctx = label.getContext("2d")!;
  ctx.textAlign = "center";
  ctx.font = "1000 246px Inter, sans-serif";
  ctx.fillStyle = "#ffd13e";
  ctx.fillText("SHIP IT?", 512, 250, 960);
  ctx.font = "bold 38px monospace";
  ctx.fillStyle = "white";
  ctx.fillText("AGENT READY    /    FRAGILE    /    001", 512, 336);
  const map = new T.CanvasTexture(label);
  map.colorSpace = T.SRGBColorSpace;
  const face = new T.Mesh(
    new T.PlaneGeometry(3.19, 1.18),
    new T.MeshBasicMaterial({ map, transparent: true }),
  );
  face.position.set(0, -0.55, 1.095);
  root.add(face);
  return { root, lid, map, seam };
}
export function mount(reduced: MediaQueryList) {
  const canvas = document.createElement("canvas");
  const context = canvas.getContext("webgl2", { alpha: true, antialias: true });
  if (!context) return;
  const renderer = new T.WebGLRenderer({
    canvas,
    context,
    alpha: true,
    antialias: true,
  });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  const scene = new T.Scene(),
    room = new RoomEnvironment(),
    pmrem = new T.PMREMGenerator(renderer);
  const env = pmrem.fromScene(room, 0.015);
  scene.environment = env.texture;
  room.dispose();
  pmrem.dispose();
  const sun = new T.DirectionalLight(0xfff6ec, 2.2);
  sun.position.set(-4, 6, 3);
  const rim = new T.DirectionalLight(0xdeeaff, 3);
  rim.position.set(5, 2, -3);
  const { fins, spread } = sculpture(),
    { root, lid, map, seam } = flightCase();
  scene.add(fins, root, sun, rim);
  const ortho = new T.OrthographicCamera(-6.35, 6.35, 3.969, -3.969, 0.1, 60);
  ortho.position.z = 16;
  const camera = new T.PerspectiveCamera(29.3, 1.6, 0.1, 60);
  camera.position.set(4, 5, 13);
  camera.lookAt(0, 0.15, 0);
  const slots = Array.from(document.querySelectorAll<HTMLElement>(".art"));
  const wipe = document.querySelector<HTMLElement>(".wipe")!;
  let x = 0,
    y = 0,
    open = 0,
    frame = 0,
    active = -1;
  function request() {
    if (!frame) frame = requestAnimationFrame(render);
  }
  function render() {
    frame = 0;
    const rects = slots.map((slot) =>
      slot.parentElement!.getBoundingClientRect(),
    );
    const hero = Math.min(1, Math.max(0, -rects[0].top / rects[0].height));
    wipe.style.clipPath = `circle(${Math.max(0, hero - 0.31) * 200}% at 23% 55%)`;
    const index = rects.findIndex(
      (rect, i) =>
        rect.top < innerHeight * 0.92 &&
        rect.bottom > 0 &&
        (i !== 0 || hero < 0.8),
    );
    if (index < 0 || document.hidden) return;
    const slot = slots[index];
    if (slot.getBoundingClientRect().bottom < 0) return;
    if (active !== index) {
      slots[active]?.classList.remove("live");
      slot.append(canvas);
      active = index;
    }
    const width = Math.min(1750, slot.clientWidth);
    if (canvas.width !== Math.floor(width * renderer.getPixelRatio()))
      renderer.setSize(width, width / 1.6, false);
    const isCase = index === 1;
    root.visible = isCase;
    fins.visible = !isCase;
    if (isCase) {
      const exit = Math.max(
        0,
        Math.min(1, 1 - (rects[1].bottom / rects[1].height) * 1.5),
      );
      const goal = document.querySelector<HTMLElement>("#answer")!.hidden
        ? exit
        : 1;
      open += (goal - open) * 0.12;
      if (Math.abs(goal - open) > 0.002) request();
      root.rotation.set(0.14 + y * 0.09, 0.19 + x * 0.18, 0.32, "ZXY");
      lid.rotation.x = -open * 1.36;
      seam.color.setRGB(0.1, 0.45 + open * 0.5, 1);
      root.position.z = exit * 3;
    } else {
      const amount =
        index === 0 ? hero : Math.max(0, rects[2].top / innerHeight) * 0.64;
      spread(amount);
      fins.rotation.set(y * 0.14, x * 0.22 + amount * 0.45, amount * 0.18);
    }
    renderer.render(scene, isCase ? camera : ortho);
    slot.classList.add("live");
  }
  const abort = new AbortController(),
    options = { signal: abort.signal };
  window.addEventListener(
    "pointermove",
    (e) => {
      x = e.clientX / innerWidth - 0.5;
      y = e.clientY / innerHeight - 0.5;
      request();
    },
    options,
  );
  for (const type of ["scroll", "resize", "casechange", "pageshow"])
    window.addEventListener(type, request, options);
  function dispose() {
    abort.abort();
    cancelAnimationFrame(frame);
    slots.forEach((s) => {
      s.classList.remove("live");
    });
    wipe.style.clipPath = "";
    canvas.remove();
    scene.traverse((obj) => {
      if (obj instanceof T.Mesh) {
        obj.geometry.dispose();
        obj.material.dispose();
      }
    });
    fins.dispose();
    map.dispose();
    env.dispose();
    renderer.dispose();
  }
  canvas.addEventListener("webglcontextlost", dispose, options);
  reduced.addEventListener("change", dispose, options);
  window.addEventListener(
    "pagehide",
    (e) => {
      if (!e.persisted) dispose();
    },
    options,
  );
  request();
}
