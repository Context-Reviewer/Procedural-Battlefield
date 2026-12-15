// The editor and the read-only Pages sample consume exactly the exported GLB.
import {
  Box3,
  DirectionalLight,
  GridHelper,
  Group,
  HemisphereLight,
  Mesh,
  MeshBasicMaterial,
  OrthographicCamera,
  PCFSoftShadowMap,
  PerspectiveCamera,
  Raycaster,
  Scene,
  SphereGeometry,
  Vector3,
  WebGLRenderer,
  BufferGeometry,
  Line,
  LineBasicMaterial,
  OrbitControls,
  GLTFLoader,
} from "./three-vendor.js";

const $ = (selector) => document.querySelector(selector);
const plan = $("#plan");
$("#viewer").innerHTML = `
<div class="tools">
<nav aria-label="Camera">
<button data-mode="orbit">Orbit</button>
<button data-mode="top">Overhead</button>
<button data-mode="ground">Ground</button>
${plan ? '<button data-mode="plan">2D plan</button>' : ""}
</nav>
<div class="layers">
<label><input type="checkbox" id="terrain" checked>Terrain</label>
<label><input type="checkbox" id="structures" checked>Structures</label>
<label><input type="checkbox" id="spawns" checked>Spawns</label>
<label><input type="checkbox" id="lanes">Lanes</label>
</div>
</div>
<div id="viewport"><canvas tabindex="0" aria-label="3D preview" aria-describedby="hint"></canvas></div>
<div id="hint"></div>
<div id="viewer-error" role="alert" hidden></div>
<div id="metrics"></div>`;

const scene = new Scene(),
  canvas = $("canvas"),
  frame = $("#viewport");
const perspective = new PerspectiveCamera(42, 1, 0.08, 5000);
const overhead = new OrthographicCamera(-1, 1, 1, -1, 0.1, 5000);
const keys = new Set();
const light = new DirectionalLight(0xffefd6, 2.45);
light.castShadow = true;
light.shadow.mapSize.set(1024, 1024);
light.shadow.bias = -0.00012;
light.shadow.normalBias = 0.06;
scene.add(light, light.target, new HemisphereLight(0xe5f4ff, 0xd9b993, 1.75));
let renderer,
  controls,
  camera,
  world,
  model,
  terrain,
  bounds,
  center,
  lanes,
  spawns,
  metadata;
let mode = "orbit",
  dirty = false,
  lastFrame = 0;

function draw() {
  dirty = false;
  if (!camera || mode === "plan") return;
  if (mode === "ground" && keys.size) {
    move(Math.min(0.08, (performance.now() - lastFrame) / 1000));
    lastFrame = performance.now();
    requestDraw();
  }
  renderer.render(scene, camera);
}
function requestDraw() {
  if (!dirty) {
    dirty = true;
    requestAnimationFrame(draw);
  }
}

function fit() {
  const { clientWidth: w, clientHeight: h } = frame;
  if (!model || !w || !h || !renderer) return;
  renderer.setSize(w, h, false);
  const aspect = w / h;
  perspective.aspect = aspect;
  perspective.updateProjectionMatrix();
  const size = bounds.getSize(new Vector3());
  const height = Math.max(size.z, size.x / aspect) * 0.55;
  Object.assign(overhead, {
    left: -height * aspect,
    right: height * aspect,
    top: height,
    bottom: -height,
  });
  overhead.updateProjectionMatrix();
  requestDraw();
}
new ResizeObserver(() => {
  if (mode === "orbit" && model) view(mode);
  else fit();
}).observe(frame);

function view(name) {
  mode = name;
  keys.clear();
  controls?.dispose();
  controls = null;
  for (const button of document.querySelectorAll("[data-mode]")) {
    button.setAttribute("aria-pressed", String(button.dataset.mode === mode));
  }
  if (plan) plan.hidden = mode !== "plan";
  frame.hidden = $(".layers").hidden = $("#hint").hidden = mode === "plan";
  if (mode === "plan" || !model) return;
  fit();
  camera = mode === "top" ? overhead : perspective;
  camera.zoom = 1;
  camera.updateProjectionMatrix();
  if (mode === "ground") {
    const line = metadata.lanes[Math.floor((metadata.lanes.length - 2) / 2)];
    const point = line[Math.floor(line.length / 3)];
    camera.position.set(point[0], point[1] + 1.65, point[2]);
    camera.rotation.set(-0.08, -Math.PI / 2, 0, "YXZ");
    $("#hint").textContent =
      "Drag to look · WASD or arrows to move · Inspection only, no wall collisions";
    canvas.focus({ preventScroll: true });
  } else {
    const size = bounds.getSize(new Vector3());
    if (mode === "top") {
      camera.position.copy(center).add(new Vector3(0, 900, 0.001));
    } else {
      // Frame every corner of the bounds in a perspective frustum.
      const back = new Vector3(0.35, 1, 1.1).normalize();
      const right = new Vector3().crossVectors(camera.up, back).normalize();
      const up = new Vector3().crossVectors(back, right);
      const tangent = Math.tan((camera.fov * Math.PI) / 360);
      let distance = 0;
      for (const x of [-1, 1])
        for (const y of [-1, 1])
          for (const z of [-1, 1]) {
            const p = new Vector3(x, y, z).multiply(size).multiplyScalar(0.5);
            const span = Math.max(
              Math.abs(p.dot(right)) / camera.aspect,
              Math.abs(p.dot(up)),
            );
            distance = Math.max(
              distance,
              p.dot(back) + (1.06 * span) / tangent,
            );
          }
      camera.position.copy(center).addScaledVector(back, distance);
    }
    camera.lookAt(center);
    controls = new OrbitControls(camera, canvas);
    controls.target.copy(center);
    controls.enableRotate = mode === "orbit";
    controls.minDistance = 3;
    controls.maxDistance = 3200;
    controls.maxPolarAngle = Math.PI * 0.49;
    controls.maxZoom = 40;
    controls.minZoom = 0.3;
    controls.update();
    controls.addEventListener("change", requestDraw);
    $("#hint").textContent =
      (mode === "orbit" ? "Drag to orbit · " : "") +
      "Right-drag to pan · Scroll to zoom · Select view again to reset";
  }
  requestDraw();
}
for (const button of document.querySelectorAll("[data-mode]")) {
  button.onclick = () => view(button.dataset.mode);
}

function move(seconds) {
  const active = (key, arrow) => Number(keys.has(key) || keys.has(arrow));
  const forward = active("KeyW", "ArrowUp") - active("KeyS", "ArrowDown");
  const right = active("KeyD", "ArrowRight") - active("KeyA", "ArrowLeft");
  const delta = new Vector3(right, 0, -forward)
    .normalize()
    .applyAxisAngle(new Vector3(0, 1, 0), camera.rotation.y);
  const test = camera.position.clone().addScaledVector(delta, seconds * 9);
  test.y = bounds.max.y + 10;
  const hit = new Raycaster(test, new Vector3(0, -1, 0)).intersectObject(
    terrain,
  )[0];
  if (hit) camera.position.copy(hit.point).y += 1.65;
}
canvas.onkeydown = (event) => {
  if (
    mode !== "ground" ||
    !/^(Key[WASD]|Arrow(Up|Down|Left|Right))$/.test(event.code)
  )
    return;
  event.preventDefault();
  if (!keys.size) lastFrame = performance.now();
  keys.add(event.code);
  requestDraw();
};
canvas.onkeyup = (event) => keys.delete(event.code);
canvas.onblur = () => keys.clear();
let last;
canvas.onpointerdown = (e) => {
  if (mode !== "ground") return;
  canvas.focus({ preventScroll: true });
  canvas.setPointerCapture(e.pointerId);
  last = e;
};
canvas.onlostpointercapture = () => (last = null);
canvas.onpointermove = (e) => {
  if (mode !== "ground" || !last) return;
  camera.rotation.y -= (e.clientX - last.clientX) * 0.005;
  camera.rotation.x = Math.max(
    -1.5,
    Math.min(1.5, camera.rotation.x - (e.clientY - last.clientY) * 0.005),
  );
  last = e;
  requestDraw();
};

function toggle() {
  if (!model) return;
  model.traverse((child) => {
    if (child.isMesh)
      child.visible = $(child === terrain ? "#terrain" : "#structures").checked;
  });
  spawns.visible = $("#spawns").checked;
  lanes.visible = $("#lanes").checked;
  renderer.shadowMap.needsUpdate = true;
  requestDraw();
}
for (const box of document.querySelectorAll(".layers input"))
  box.onchange = toggle;

function release() {
  if (!world) return;
  scene.remove(world);
  world.traverse((part) => {
    part.geometry?.dispose();
    part.material?.dispose();
  });
  model = null;
}
function overlays() {
  lanes = new Group();
  for (const points of metadata.lanes) {
    const geometry = new BufferGeometry().setFromPoints(
      points.map((p) => new Vector3(...p)),
    );
    const line = new Line(
      geometry,
      new LineBasicMaterial({ color: 0xdfff7d, depthTest: false }),
    );
    line.renderOrder = 1;
    lanes.add(line);
  }
  spawns = new Group();
  for (const [team, points] of Object.entries(metadata.spawns)) {
    for (const [x, y, z] of points) {
      const marker = new Mesh(
        new SphereGeometry(0.82, 12, 8),
        new MeshBasicMaterial({
          color: team === "blue" ? 0x3297ff : 0xff6146,
          depthTest: false,
        }),
      );
      marker.position.set(x, y + 1, z);
      marker.renderOrder = 2;
      spawns.add(marker);
    }
  }
  world.add(lanes, spawns);
}

export async function show(buffer, info) {
  const stats = info.stats;
  $("#metrics").replaceChildren(
    ...["vertices", "triangles", "objects", "materials"]
      .map((k) => stats[k].toLocaleString("en-US") + " " + k)
      .concat([
        (buffer.byteLength / 1024).toFixed(0) + " KiB GLB",
        (stats.bytes / 1048576).toFixed(2) + " MiB geometry",
      ])
      .map((t) => {
        const span = document.createElement("span");
        span.textContent = t;
        return span;
      }),
  );
  const error = $("#viewer-error");
  error.hidden = true;
  try {
    if (!renderer) {
      renderer = new WebGLRenderer({ canvas, antialias: true, alpha: true });
      renderer.setPixelRatio(Math.min(devicePixelRatio, 1.7));
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = PCFSoftShadowMap;
      renderer.shadowMap.autoUpdate = false;
      canvas.addEventListener("webglcontextlost", () => {
        error.textContent = "Waiting for graphics context to recover…";
        error.hidden = false;
      });
      canvas.addEventListener("webglcontextrestored", () => {
        error.hidden = true;
        renderer.shadowMap.needsUpdate = true;
        requestDraw();
      });
    }
    const loaded = await new GLTFLoader().parseAsync(buffer, "");
    release();
    metadata = info;
    model = loaded.scene;
    terrain = null;
    model.traverse((child) => {
      if (!child.isMesh) return;
      if (!terrain || child.name === "Terrain") terrain = child;
      child.receiveShadow = child.castShadow = true;
    });
    world = new Group();
    world.add(model);
    scene.add(world);
    bounds = new Box3().setFromObject(model);
    center = bounds.getCenter(new Vector3());
    const radius = bounds.getSize(new Vector3()).length() * 0.52;
    const grid = new GridHelper(radius * 2.8, 56, 0x759094, 0x486167);
    grid.position.copy(center).y = bounds.min.y - 0.5;
    grid.material.transparent = true;
    grid.material.opacity = 0.38;
    world.add(grid);
    light.position
      .copy(center)
      .addScaledVector(new Vector3(-0.8, 1.5, 0.7), radius);
    light.target.position.copy(center);
    Object.assign(light.shadow.camera, {
      left: -radius,
      right: radius,
      top: radius,
      bottom: -radius,
      far: radius * 4,
    });
    light.shadow.camera.updateProjectionMatrix();
    overlays();
    toggle();
    view(mode);
  } catch (e) {
    release();
    for (const button of document.querySelectorAll("[data-mode]"))
      button.disabled = button.dataset.mode !== "plan";
    error.textContent =
      "3D preview unavailable. Check WebGL 2 support. " + e.message;
    error.hidden = false;
    view("plan");
    if (!plan) throw e;
  }
}
