import { execFileSync } from "node:child_process";
import { cp, mkdir, readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { run } from "../tests/traffic-harness.cjs";

const repo = new URL("../", import.meta.url);
const data = new URL("./public/data/", import.meta.url);

const scenarios = [
  { id: "normal", label: "Normal operation", duration: 64000 },
  { id: "mission", label: "Mission starts", duration: 16000, at: 12000,
    changes: { mission: (time) => time >= 12000 } },
  { id: "exit", label: "Player leaves airport", duration: 16000, at: 12000,
    changes: { pos: (time) => ({ x: time < 12000 ? 1870 : 1020, y: -2493, z: 14 }) } },
  { id: "timeout", label: "Model fails to load", duration: 18000, streamingFails: true },
];

function capture({ id, label, duration, at, ...options }) {
  const calls = run({ duration, ...options });
  const events = at === undefined ? [] : [[at, "input", label]];
  const tracks = [];
  const cars = new Map();
  let nextId = 21;
  for (const [time, command, ...args] of calls) {
    switch (command) {
      case "REQUEST_MODEL":
      case "MARK_MODEL_AS_NO_LONGER_NEEDED":
        events.push([time, command, args[0]]);
        break;
      case "CREATE_CAR": {
        const [model, x, y, z] = args;
        const track = { id: nextId++, model, parked: z <= 45, start: time, end: null, samples: [[time, x, y, z, 0]] };
        cars.set(track.id, track);
        tracks.push(track);
        events.push([time, command, track.id, model]);
        break;
      }
      case "SET_CAR_COORDINATES_NO_OFFSET": {
        const [car, x, y, z] = args;
        const track = cars.get(car);
        const previous = track.samples.at(-1);
        const heading = Math.hypot(x - previous[1], y - previous[2]) > 0.000001
          ? Math.atan2(x - previous[1], y - previous[2]) : previous[4];
        if (!track.parked && time - previous[0] >= 96) {
          track.samples.push([time, x, y, z, heading]);
        }
        break;
      }
      case "DELETE_CAR": {
        const track = cars.get(args[0]);
        track.end = time;
        events.push([time, command, track.id, track.model]);
        break;
      }
      case "SET_PLANE_UNDERCARRIAGE_UP":
        if (!cars.get(args[0]).parked) events.push([time, "gear", args[1]]);
        break;
      case "log":
        if (args[0] === "Jetfield:") events.push([time, "phase", args[2]]);
        else events.push([time, "timeout", args[1]]);
        break;
    }
  }
  for (const track of tracks) {
    track.samples = track.samples.map(([time, ...values]) => [time, ...values.map(value => Number(value.toFixed(4)))]);
  }
  events.sort((a, b) => a[0] - b[0]);
  return { id, label, duration, tracks, events };
}

function isolateFlight(trace, model, id, label) {
  const flight = trace.tracks.find(track => track.model === model && !track.parked);
  if (flight?.end == null) throw new Error(`The ${label} replay did not finish`);
  const { start, end } = flight;
  const tracks = trace.tracks.filter(track => track === flight || (
    track.parked && track.start < end && (track.end === null || track.end > start)
  )).map(track => ({
    ...track,
    start: Math.max(0, track.start - start),
    end: track.end !== null && track.end <= end ? track.end - start : null,
    samples: track.samples.map(([time, ...pose]) => [Math.max(0, time - start), ...pose]),
  }));
  const events = trace.events.filter(event => event[0] >= start && event[0] <= end)
    .map(([time, ...event]) => [time - start, ...event]);
  return { id, label, duration: end - start, tracks, events };
}

const rotation = capture({ id: "rotation", label: "Full rotation", duration: 366000 });
const replays = [
  ...scenarios.map(capture),
  isolateFlight(rotation, 593, "rook", "Rook bush plane"),
  isolateFlight(rotation, 553, "brant", "Brant cargo transport"),
];

await mkdir(data, { recursive: true });
execFileSync("python3", [fileURLToPath(new URL("tools/package.py", repo)),
  "--output", fileURLToPath(new URL("jetfield-sa.zip", data)),
], { stdio: "inherit" });
await Promise.all([
  cp(new URL("models/", repo), new URL("models/", data), {
    recursive: true, filter: (path) => !path.split("/").at(-1).includes(".") || path.endsWith(".dff"),
  }),
  cp(new URL("liveries/", repo), new URL("liveries/", data), { recursive: true }),
  writeFile(new URL("trace.json", data), JSON.stringify(replays)),
]);

// Read the route reference lines from the same script that produced the trace.
const source = await readFile(new URL("script/JetfieldSA.js", repo), "utf8");
const airport = source.match(/const airport = \{ northY: ([\d.-]+), southY: ([\d.-]+), connectorX: ([\d.-]+), ground: ([\d.-]+) \}/);
if (!airport) throw new Error("Unable to read airport coordinates");
const [north, south, connector, ground] = airport.slice(1).map(Number);
await writeFile(new URL("airport.json", data), JSON.stringify({ north, south, connector, ground }));

const licenses = new URL("./public/licenses/", import.meta.url);
const packages = {
  "Three": "three", "Inter": "@fontsource/inter",
  "IBM-Plex-Mono": "@fontsource/ibm-plex-mono", "Space-Grotesk": "@fontsource/space-grotesk",
};
await mkdir(licenses, { recursive: true });
await Promise.all([
  cp(new URL("LICENSE", repo), new URL("Jetfield.txt", licenses)),
  ...Object.entries(packages).map(([name, path]) => cp(
    new URL(`./node_modules/${path}/LICENSE`, import.meta.url), new URL(`${name}.txt`, licenses),
  )),
]);
