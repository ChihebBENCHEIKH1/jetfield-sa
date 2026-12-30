import {
  AmbientLight, Box3, BoxGeometry, BufferAttribute, BufferGeometry, DataTexture,
  DirectionalLight, EdgesGeometry, Group, HemisphereLight, LineBasicMaterial, LineSegments,
  Matrix4, Mesh, MeshBasicMaterial, MeshStandardMaterial, NearestFilter, PerspectiveCamera,
  Scene, SRGBColorSpace, Vector3, WebGLRenderer,
} from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { checkTexture, readDff, readTxd } from "./renderware.js";

const fleet = {
  shamal: { name: "Aster", slot: "Shamal", id: 519, paint: "onyx" },
  at400: { name: "Vela", slot: "AT-400", id: 577, paint: "champagne" },
  androm: { name: "Orion", slot: "Andromada", id: 592, paint: "pearl" },
};
const paints = { onyx: "Onyx", champagne: "Champagne", pearl: "Glacier Pearl" };
const swap = new Matrix4().set(1, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 1);
const vector = ([x, y, z]) => new Vector3(x, z, y);
const axisSwap = (values) => {
  const out = values.slice();
  for (let i = 0; i < out.length; i += 3) {
    out[i + 1] = values[i + 2];
    out[i + 2] = values[i + 1];
  }
  return out;
};

function geometryFor(part) {
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(axisSwap(part.positions), 3));
  geometry.setAttribute("normal", new BufferAttribute(axisSwap(part.normals), 3));
  geometry.setAttribute("uv", new BufferAttribute(part.uv, 2));
  const indices = part.indices.slice();
  for (let i = 0; i < indices.length; i += 3) {
    [indices[i + 1], indices[i + 2]] = [indices[i + 2], indices[i + 1]];
  }
  geometry.setIndex(new BufferAttribute(indices, 1));
  return geometry;
}

function assemble(model, atlas) {
  const texture = new DataTexture(atlas.rgba, atlas.width, atlas.height);
  texture.colorSpace = SRGBColorSpace;
  texture.magFilter = NearestFilter;
  texture.minFilter = NearestFilter;
  texture.needsUpdate = true;

  const solid = new MeshStandardMaterial({ map: texture, roughness: 0.57, metalness: 0.16 });
  const wire = new MeshBasicMaterial({ color: 0xd9ed9b, wireframe: true, transparent: true, opacity: 0.54 });
  const ghost = new MeshStandardMaterial({ map: texture, transparent: true, opacity: 0.26, depthWrite: false });
  const materials = { solid, wire, collision: ghost };
  const root = new Group();
  const frames = model.frames.map(frame => {
    const node = new Group();
    const a = frame.axes;
    const t = frame.translation;
    const transform = new Matrix4().set(
      a[0], a[3], a[6], t[0],
      a[1], a[4], a[7], t[1],
      a[2], a[5], a[8], t[2],
      0, 0, 0, 1,
    );
    node.matrix.copy(swap).multiply(transform).multiply(swap);
    node.matrixAutoUpdate = false;
    return node;
  });
  model.frames.forEach((frame, index) => {
    (frame.parent < 0 ? root : frames[frame.parent]).add(frames[index]);
  });
  const geometries = model.geometry.map(geometryFor);
  const meshes = model.atomics.map(({ frame, mesh }) => {
    const part = new Mesh(geometries[mesh], solid);
    frames[frame].add(part);
    return part;
  });
  const bounds = new Box3().setFromObject(root);
  const scale = 8 / bounds.getSize(new Vector3()).length();
  root.position.copy(bounds.getCenter(new Vector3()).multiplyScalar(-scale));
  root.scale.setScalar(scale);

  // COL3 volumes are clump-local, independent of the wheel pivot frames.
  const collision = new Group();
  const lines = new LineBasicMaterial({ color: 0xd9ed9b, depthTest: false });
  const outlines = model.collision.boxes.map(({ min, max }) => {
    const box = new Box3(vector(min), vector(max));
    const shape = new BoxGeometry(...box.getSize(new Vector3()).toArray());
    const edges = new EdgesGeometry(shape);
    shape.dispose();
    const outline = new LineSegments(edges, lines);
    outline.position.copy(box.getCenter(new Vector3()));
    outline.renderOrder = 2;
    collision.add(outline);
    return edges;
  });
  root.add(collision);

  return {
    root,
    mode(name) {
      for (const mesh of meshes) mesh.material = materials[name];
      collision.visible = name === "collision";
    },
    dispose() {
      for (const geometry of [...geometries, ...outlines]) geometry.dispose();
      for (const material of [solid, wire, ghost, lines]) material.dispose();
      texture.dispose();
    },
  };
}

export function initViewer(root) {
  const find = (id) => root.querySelector(`#${id}`);
  const stage = find("model-stage");
  const host = find("viewport");
  const hint = find("viewer-hint");
  const error = find("model-error");
  const content = find("asset-counts");
  const atlasInfo = find("atlas-info");
  const select = (key) => [...root.querySelectorAll(`[data-${key}]`)];
  let plane = "androm";
  let paint = "pearl";
  let mode = "solid";
  let renderedPlane;
  let selection = 0;
  let shown = null;
  let renderer;
  try {
    renderer = new WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
  } catch {
    hint.textContent = "WebGL 2 is unavailable. Showing the fleet render.";
    for (const button of root.querySelectorAll("button")) button.disabled = true;
    content.textContent = "Interactive inspection requires WebGL 2.";
    return;
  }

  const scene = new Scene();
  const camera = new PerspectiveCamera(34, 1, 0.05, 65);
  const home = new Vector3(5.2, 3.8, 8.3);
  camera.position.copy(home);
  const canvas = renderer.domElement;
  canvas.tabIndex = 0;
  canvas.setAttribute("aria-label", "Aircraft inspection view. Arrow keys orbit. Plus and minus zoom. Home resets.");
  host.append(canvas);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  const orbit = new OrbitControls(camera, canvas);
  orbit.enablePan = false;
  orbit.minDistance = 6.5;
  orbit.maxDistance = 25;
  orbit.maxPolarAngle = Math.PI * 0.56;
  orbit.update();

  const sky = new HemisphereLight(0xf3f7ff, 0x62717d, 1.7);
  const key = new DirectionalLight(0xfff2dd, 2.4);
  key.position.set(4, 6, 4);
  const fill = new DirectionalLight(0xb4d9ff, 1.15);
  fill.position.set(-4, 3, -4);
  scene.add(sky, key, fill, new AmbientLight(0xe7f2f7, 0.15));

  function draw() { renderer.render(scene, camera); }
  function resize() {
    const width = stage.clientWidth, height = stage.clientHeight;
    camera.aspect = width / Math.max(1, height);
    camera.fov = camera.aspect < 1.3 ? 37 : 32;
    camera.updateProjectionMatrix();
    renderer.setSize(width, height, false);
    draw();
  }
  orbit.addEventListener("change", draw);
  const observer = new ResizeObserver(resize);
  observer.observe(stage);

  function resetCamera() {
    camera.position.copy(home);
    orbit.update();
  }
  canvas.addEventListener("keydown", (event) => {
    const from = camera.position.clone().sub(orbit.target);
    switch (event.key) {
      case "ArrowLeft": from.applyAxisAngle(new Vector3(0, 1, 0), -0.16); break;
      case "ArrowRight": from.applyAxisAngle(new Vector3(0, 1, 0), 0.16); break;
      case "ArrowUp": from.y = Math.min(14, from.y + 0.85); break;
      case "ArrowDown": from.y = Math.max(-1, from.y - 0.85); break;
      case "+": case "=": from.setLength(Math.max(orbit.minDistance, from.length() * 0.9)); break;
      case "-": from.setLength(Math.min(orbit.maxDistance, from.length() * 1.1)); break;
      case "Home": event.preventDefault(); resetCamera(); return;
      default: return;
    }
    event.preventDefault();
    camera.position.copy(from).add(orbit.target);
    orbit.update();
  });

  const assets = new Map();
  function read(path, parser) {
    if (!assets.has(path)) {
      const url = new URL(`${import.meta.env.BASE_URL}data/${path}`, document.baseURI);
      assets.set(path, fetch(url).then((response) => {
        if (!response.ok) throw new Error(`Could not read ${path}.`);
        return response.arrayBuffer();
      }).then(parser).catch((failure) => {
        assets.delete(path);
        throw failure;
      }));
    }
    return assets.get(path);
  }

  function setButtons() {
    for (const [key, value] of [["jet", plane], ["paint", paint], ["mode", mode]]) {
      for (const button of select(key)) button.setAttribute("aria-pressed", button.dataset[key] === value);
    }
  }

  async function refresh() {
    const current = ++selection;
    const slot = plane;
    const livery = paint;
    const config = fleet[slot];
    setButtons();
    find("model-name").textContent = config.name;
    find("model-slot").textContent = `${config.slot.toUpperCase()} · SLOT ${config.id}`;
    find("paint-name").textContent = paints[livery];
    content.textContent = "Reading release assets…";
    atlasInfo.textContent = "";
    error.hidden = true;
    try {
      const [model, atlas] = await Promise.all([
        read(`models/${slot}.dff`, readDff),
        read(`liveries/${livery}/${slot}.txd`, readTxd),
      ]);
      if (current !== selection) return;
      checkTexture(model, atlas);
      if (model.collision.modelId !== config.id) throw new Error("Aircraft slot ID mismatch.");
      const next = assemble(model, atlas);
      if (shown) {
        scene.remove(shown.root);
        shown.dispose();
      }
      shown = next;
      shown.mode(mode);
      scene.add(shown.root);
      if (renderedPlane !== slot) resetCamera();
      renderedPlane = slot;
      const triangles = model.geometry.reduce((total, part) => total + part.indices.length / 3, 0);
      content.textContent = `${triangles.toLocaleString("en-US")} triangles · ${model.atomics.length} meshes · ${model.collision.boxes.length} collision boxes`;
      atlasInfo.textContent = `${atlas.name} · ${atlas.width} × ${atlas.height} BGRA atlas`;
      stage.dataset.ready = "true";
      hint.textContent = matchMedia("(pointer: coarse)").matches
        ? "Drag to orbit · Pinch to zoom" : "Drag to orbit · Scroll to zoom";
      draw();
    } catch (failure) {
      if (current !== selection) return;
      content.textContent = "Assets unavailable for this selection.";
      error.textContent = failure.message;
      error.hidden = false;
      stage.dataset.ready = "false";
      hint.textContent = "Showing the fleet render.";
    }
  }

  for (const button of select("jet")) button.addEventListener("click", () => {
    if (plane === button.dataset.jet && error.hidden) return;
    plane = button.dataset.jet;
    paint = fleet[plane].paint;
    refresh();
  });
  for (const button of select("paint")) button.addEventListener("click", () => {
    if (paint === button.dataset.paint && error.hidden) return;
    paint = button.dataset.paint;
    refresh();
  });
  for (const button of select("mode")) button.addEventListener("click", () => {
    mode = button.dataset.mode;
    setButtons();
    shown?.mode(mode);
    draw();
  });

  refresh();
}
