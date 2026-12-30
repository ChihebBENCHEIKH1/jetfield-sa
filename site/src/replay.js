import { aircraftById } from "./fleet.js";

const nameOf = (model) => aircraftById.get(model)?.name ?? String(model);
const colors = { arrival: "#d9ed9b", taxi: "#81c2bf", departure: "#c5b9ee" };
const file = (name) => new URL(`${import.meta.env.BASE_URL}data/${name}`, document.baseURI);

const phaseColor = (phase) => {
  if (["Final approach", "Landing roll"].includes(phase)) return colors.arrival;
  if (["Takeoff roll", "Climb-out"].includes(phase)) return colors.departure;
  return colors.taxi;
};

function positionAt(samples, time) {
  let low = 0;
  let high = samples.length - 1;
  while (low + 1 < high) {
    const mid = (low + high) >> 1;
    if (samples[mid][0] <= time) low = mid;
    else high = mid;
  }
  const a = samples[low], b = samples[high];
  if (a === b || time >= b[0]) return b.slice(1);
  const fraction = Math.max(0, (time - a[0]) / (b[0] - a[0]));
  const xyz = a.slice(1, 4).map((value, axis) => value + (b[axis + 1] - value) * fraction);
  return [...xyz, b[4]];
}

function canvasSize(canvas) {
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  const ratio = Math.min(window.devicePixelRatio || 1, 2);
  if (canvas.width !== Math.round(width * ratio) || canvas.height !== Math.round(height * ratio)) {
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
  }
  const context = canvas.getContext("2d");
  context.setTransform(ratio, 0, 0, ratio, 0, 0);
  context.clearRect(0, 0, width, height);
  return { context, width, height };
}

function drawMap(canvas, airport, normal, scenario, aircraft, time) {
  const { context: ctx, width, height } = canvasSize(canvas);
  const margin = width < 440 ? 16 : 40;
  const x = (value) => margin + (value - 1080) / 1060 * (width - margin * 2);
  // An exaggerated north/south axis makes the taxi connector readable on small screens.
  const y = (value) => height * 0.19 + (-2412 - value) / 215 * height * 0.66;
  const line = (points, color, weight, dash = []) => {
    ctx.beginPath();
    points.forEach(([px, py], i) => i ? ctx.lineTo(px, py) : ctx.moveTo(px, py));
    ctx.strokeStyle = color;
    ctx.lineWidth = weight;
    ctx.setLineDash(dash);
    ctx.stroke();
    ctx.setLineDash([]);
  };
  ctx.lineCap = "round";
  for (let offset = 0; offset < width; offset += 24) {
    line([[offset, 0], [offset, height]], "#252c2b", 1);
  }
  for (let offset = 0; offset < height; offset += 24) {
    line([[0, offset], [width, offset]], "#252c2b", 1);
  }
  ctx.fillStyle = "#293332";
  ctx.fillRect(x(1780), y(-2413), x(2025) - x(1780), y(-2453) - y(-2413));
  line([[x(airport.connector), y(airport.north)], [x(airport.connector), y(airport.south)]], "#354141", 22);
  ctx.font = "10px 'IBM Plex Mono', monospace";
  for (const [label, coordinate] of [["NORTH RUNWAY", airport.north], ["SOUTH RUNWAY", airport.south]]) {
    line([[x(1396), y(coordinate)], [x(2090), y(coordinate)]], "#34413f", 24);
    line([[x(1396), y(coordinate)], [x(2090), y(coordinate)]], "#7c8580", 1, [5, 7]);
    ctx.fillStyle = "#adb7ad";
    ctx.fillText(label, x(1400), y(coordinate) - 17);
  }
  const normalTrack = normal.tracks.find(track => !track.parked);
  const phases = normal.events.filter(event => event[1] === "phase");
  for (const [index, [start, , name]] of phases.entries()) {
    const end = phases[index + 1]?.[0] ?? normalTrack.end ?? normal.duration;
    const samples = normalTrack.samples.filter(sample => sample[0] > start && sample[0] < end);
    const points = [positionAt(normalTrack.samples, start), ...samples.map(sample => sample.slice(1)), positionAt(normalTrack.samples, end)];
    ctx.globalAlpha = scenario.id === "normal" ? 0.9 : 0.44;
    line(points.map(([px, py]) => [x(px), y(py)]), phaseColor(name), 2, name === "Hold short" ? [3, 4] : []);
    ctx.globalAlpha = 1;
    if (name === "Hold short") {
      const [hx, hy] = points[0];
      ctx.strokeStyle = colors.taxi;
      ctx.beginPath();
      ctx.arc(x(hx), y(hy), 4, 0, Math.PI * 2);
      ctx.stroke();
    }
  }
  for (const track of aircraft) {
    const [px, py, , angle] = positionAt(track.samples, time);
    ctx.save();
    ctx.translate(x(px), y(py));
    ctx.rotate(angle);
    ctx.fillStyle = track.parked ? "#b8c3c5" : "#e7ffac";
    ctx.shadowBlur = track.parked ? 0 : 12;
    ctx.shadowColor = ctx.fillStyle;
    const size = track.parked ? 0.72 : 1.15;
    ctx.scale(size, size);
    ctx.beginPath();
    [[0, -10], [2, -5], [2, -2], [8, 3], [8, 5], [2, 3], [1, 7], [4, 9], [-4, 9],
      [-1, 7], [-2, 3], [-8, 5], [-8, 3], [-2, -2], [-2, -5]].forEach(([ax, ay], i) =>
      i ? ctx.lineTo(ax, ay) : ctx.moveTo(ax, ay));
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }
}

function drawAltitude(canvas, scenario, time, ground) {
  const { context: ctx, width, height } = canvasSize(canvas);
  const margin = 4;
  const x = (t) => margin + (width - margin * 2) * t / scenario.duration;
  const y = (altitude) => height - 7 - Math.max(0, altitude) / 68 * (height - 14);
  ctx.beginPath();
  ctx.moveTo(margin, y(0));
  ctx.lineTo(width - margin, y(0));
  ctx.strokeStyle = "#49534e";
  ctx.stroke();
  ctx.strokeStyle = "#b3d28b";
  for (const track of scenario.tracks.filter(track => !track.parked)) {
    ctx.beginPath();
    track.samples.forEach(([t, , , z], index) => index ? ctx.lineTo(x(t), y(z - ground)) : ctx.moveTo(x(t), y(z - ground)));
    ctx.stroke();
  }
  ctx.fillStyle = "#d9ed9b";
  ctx.fillRect(x(time), 3, 1, height - 6);
}

function describe([, command, value, model]) {
  switch (command) {
    case "phase": return value;
    case "input": return value;
    case "gear": return value ? "Landing gear raised" : "Landing gear lowered";
    case "timeout": return `${nameOf(value)} model timed out`;
    case "REQUEST_MODEL": return `Requested ${nameOf(value)} model`;
    case "MARK_MODEL_AS_NO_LONGER_NEEDED": return `Released ${nameOf(value)} model request`;
    case "CREATE_CAR": return `Spawned ${nameOf(model)} · #${value}`;
    case "DELETE_CAR": return `Removed ${nameOf(model)} · #${value}`;
    default: return command;
  }
}

export async function initReplay(root) {
  const get = (id) => root.querySelector(`#${id}`);
  const play = get("playback"), playLabel = get("playback-label"), reset = get("reset");
  const slider = get("scrub"), clock = get("time"), speed = get("speed"), select = get("scenario");
  const map = get("route-map"), graph = get("altitude-plot"), phases = get("phases"), log = get("events");
  const state = get("flight-phase"), jet = get("flight-jet"), count = get("vehicle-count");
  const altitude = get("altitude"), gear = get("gear");

  async function fetchJson(name) {
    const response = await fetch(file(name));
    if (!response.ok) throw new Error(`Could not read ${name}.`);
    return response.json();
  }

  const [scenarios, airport] = await Promise.all([fetchJson("trace.json"), fetchJson("airport.json")]);
  const normal = scenarios[0];
  let scenario = normal;
  let time = 0;
  let frame = null;
  let lastFrame = null;
  let lastLogIndex = null;
  let phaseLinks = [];
  let gearEvents = [];
  let phaseEvents = [];

  function update() {
    slider.value = time / 1000;
    const elapsed = (time / 1000).toFixed(1).padStart(4, "0");
    clock.textContent = `${elapsed} / ${(scenario.duration / 1000).toFixed(1)} s`;
    slider.setAttribute("aria-valuetext", `${elapsed} seconds`);
    const aircraft = scenario.tracks.filter(track => track.start <= time && (track.end === null || time < track.end));
    const active = aircraft.find(track => !track.parked);
    const currentPhase = phaseEvents.findLast(event => event[0] <= time);
    const logIndex = scenario.events.findLastIndex(event => event[0] <= time);
    if (lastLogIndex !== logIndex) {
      const displayed = logIndex < 0 ? [] : scenario.events.slice(Math.max(0, logIndex - 4), logIndex + 1).reverse();
      const rows = displayed.map(event => {
        const row = document.createElement("li");
        const stamp = document.createElement("span");
        stamp.textContent = (event[0] / 1000).toFixed(2).padStart(5, "0");
        row.append(stamp, describe(event));
        return row;
      });
      if (!rows.length) {
        const row = document.createElement("li");
        row.textContent = "Waiting for the script loop.";
        rows.push(row);
      }
      log.replaceChildren(...rows);
      lastLogIndex = logIndex;
    }
    const condition = scenario.events.findLast(event => event[0] <= time && ["input", "timeout"].includes(event[1]));
    state.textContent = active && currentPhase ? currentPhase[2] : condition ? describe(condition)
      : time >= scenario.duration ? "Replay complete" : "Waiting for aircraft";
    jet.textContent = active ? nameOf(active.model) : "—";
    count.textContent = aircraft.length;
    altitude.textContent = active ? `${(positionAt(active.samples, time)[2] - airport.ground).toFixed(1)} units` : "—";
    const gearEvent = gearEvents.findLast(event => active && event[0] >= active.start && event[0] <= time);
    gear.textContent = !active ? "—" : aircraftById.get(active.model)?.propellers ? "Kept down"
      : gearEvent?.[2] ? "Up" : "Down";
    for (const [button, phase] of phaseLinks) {
      if (active && phase === currentPhase?.[2]) button.setAttribute("aria-current", "step");
      else button.removeAttribute("aria-current");
    }
    drawMap(map, airport, normal, scenario, aircraft, time);
    drawAltitude(graph, scenario, time, airport.ground);
  }

  function stop() {
    if (frame !== null) cancelAnimationFrame(frame);
    frame = null;
    lastFrame = null;
    play.dataset.playing = "false";
    playLabel.textContent = "Play";
  }

  function tick(now) {
    if (lastFrame !== null) time = Math.min(scenario.duration, time + (now - lastFrame) * Number(speed.value));
    lastFrame = now;
    update();
    if (time >= scenario.duration) stop();
    else frame = requestAnimationFrame(tick);
  }

  function loadScenario() {
    stop();
    scenario = scenarios.find(item => item.id === select.value);
    slider.max = scenario.duration / 1000;
    phaseEvents = scenario.events.filter(event => event[1] === "phase");
    gearEvents = scenario.events.filter(event => event[1] === "gear");
    const firstFlight = scenario.tracks.find(track => !track.parked);
    phaseLinks = phaseEvents.filter(event => firstFlight && event[0] < (firstFlight.end ?? scenario.duration))
      .map(([start, , phase]) => {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = phase;
        button.style.setProperty("--phase-color", phaseColor(phase));
        button.addEventListener("click", () => { stop(); time = start; update(); });
        return [button, phase];
      });
    phases.replaceChildren(...phaseLinks.map(([button]) => button));
    lastLogIndex = null;
    time = 0;
    update();
  }

  select.replaceChildren(...scenarios.map(item => new Option(item.label, item.id)));
  select.addEventListener("change", loadScenario);
  play.addEventListener("click", () => {
    if (frame !== null) {
      stop();
      return;
    }
    if (time >= scenario.duration) time = 0;
    play.dataset.playing = "true";
    playLabel.textContent = "Pause";
    frame = requestAnimationFrame(tick);
  });
  reset.addEventListener("click", () => { stop(); time = 0; update(); });
  slider.addEventListener("input", () => { stop(); time = Number(slider.value) * 1000; update(); });
  for (const control of [play, reset, slider, speed, select]) control.disabled = false;
  loadScenario();
  const observer = new ResizeObserver(update);
  observer.observe(map);
  observer.observe(graph);
  document.addEventListener("visibilitychange", () => { if (document.hidden) stop(); });
}
