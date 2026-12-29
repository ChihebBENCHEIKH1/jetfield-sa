const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const source = fs.readFileSync(path.join(__dirname, "../script/JetfieldSA.js"), "utf8");
const done = Symbol("simulation complete");

function run({ duration, host = "sa", changes = {}, streamingFails = false }) {
  const calls = [];
  const live = new Map();
  let id = 20;
  let time = 0;
  const game = {
    HOST: host,
    get ONMISSION() { return changes.mission?.(time) ?? false; },
    wait(ms) {
      time += ms;
      if (time >= duration) throw done;
    },
    exit() { throw done; },
    log(...values) { calls.push([time, "log", ...values]); },
    showTextBox(text) { calls.push([time, "message", text]); },
    native(name, ...args) {
      calls.push([time, name, ...args]);
      switch (name) {
        case "GET_GAME_TIMER": return time;
        case "IS_KEY_PRESSED": return changes.key?.(time, args[0]) ?? false;
        case "IS_PLAYER_PLAYING": return true;
        case "GET_AREA_VISIBLE": return 0;
        case "GET_PLAYER_CHAR": return 7;
        case "GET_CHAR_COORDINATES": return changes.pos?.(time) ?? { x: 1870, y: -2493, z: 14 };
        case "HAS_MODEL_LOADED": return !streamingFails;
        case "CREATE_CAR": {
          const moving = args[3] > 45;
          const traffic = [...live.values()];
          assert(!moving || !traffic.some((entry) => entry.moving), "only one plane may use the runways");
          assert(moving || traffic.filter((entry) => !entry.moving).length < 2, "two parked jets at most");
          live.set(++id, { model: args[0], moving });
          return id;
        }
        case "DOES_VEHICLE_EXIST": return live.has(args[0]);
        case "DELETE_CAR": assert(live.delete(args[0]), "delete only the script's aircraft"); break;
        case "SET_CAR_COORDINATES_NO_OFFSET":
          assert(live.has(args[0]) && args.slice(1).every(Number.isFinite));
          assert(args[3] >= 13.54, "flight may not go through the runway surface");
          break;
        case "SET_VEHICLE_QUATERNION":
          assert(Math.abs(Math.hypot(...args.slice(1)) - 1) < 1e-8, "finite unit orientation");
          break;
        case "REQUEST_MODEL":
        case "MARK_MODEL_AS_NO_LONGER_NEEDED":
        case "SET_CAR_COLLISION":
        case "SET_CAR_CAN_BE_VISIBLY_DAMAGED":
        case "SET_CAR_HEADING":
        case "LOCK_CAR_DOORS":
        case "FREEZE_CAR_POSITION":
        case "SET_PLANE_UNDERCARRIAGE_UP": break;
        default: assert.fail("unexpected opcode " + name);
      }
    },
  };
  try {
    vm.runInNewContext(source, game, { filename: "JetfieldSA.js", timeout: 2500 });
    assert.fail("expected simulation end");
  } catch (error) {
    if (error !== done) throw error;
  }
  return calls;
}

const fleet = run({ duration: 210000 });
const takeActive = (entries) => entries.filter((entry) => entry[1] === "CREATE_CAR" && entry[5] > 45);
assert.deepEqual(takeActive(fleet).slice(0, 3).map((entry) => entry[2]), [519, 577, 592]);
const parked = fleet.filter((entry) => entry[1] === "CREATE_CAR" && entry[5] <= 45);
assert.deepEqual(parked.map((entry) => entry[2]), [577, 592]);
const phases = new Set(fleet.filter((entry) => entry[1] === "log").map((entry) => entry[4]));
for (const phase of ["Final approach", "Landing roll", "Runway exit", "Taxi", "Hold short", "Line-up", "Takeoff roll", "Climb-out"]) {
  assert(phases.has(phase), phase);
}
assert(fleet.some((entry) => entry[1] === "SET_PLANE_UNDERCARRIAGE_UP" && entry[3] === true));
assert(fleet.filter((entry) => entry[1] === "SET_CAR_COLLISION").every((entry) => entry[3] === false));

const firstFlight = 21;
const deletedAt = fleet.find((entry) => entry[1] === "DELETE_CAR" && entry[2] === firstFlight)[0];
const firstTrace = fleet.filter((entry) =>
  entry[0] < deletedAt && entry[1] === "SET_CAR_COORDINATES_NO_OFFSET" && entry[2] === firstFlight
);
const phaseStarts = fleet.filter((entry) => entry[0] < deletedAt && entry[1] === "log");
const pointsFor = (phase) => {
  const index = phaseStarts.findIndex((entry) => entry[4] === phase);
  const start = phaseStarts[index][0];
  const end = phaseStarts[index + 1]?.[0] ?? deletedAt;
  return firstTrace.filter((entry) => entry[0] >= start && entry[0] < end);
};
const near = (a, b) => Math.abs(a - b) < 0.0001;
assert(pointsFor("Landing roll").every((entry) => near(entry[4], -2493.5)));
assert(pointsFor("Takeoff roll").every((entry) => near(entry[4], -2593)));
assert(pointsFor("Hold short").every((entry) => near(entry[3], 1884) && near(entry[4], -2545)));
const crossings = firstTrace.filter((entry) => entry[4] < -2510 && entry[4] > -2577);
assert(crossings.length > 0);
assert(crossings.every((entry) => entry[3] > 1840 && entry[3] < 1920), "crossing must use the mapped paved connector");

const departures = run({ duration: 4000, changes: {
  pos: (t) => ({ x: t < 1500 ? 1870 : 1020, y: -2493, z: 14 }),
} });
assert.equal(departures.filter((entry) => entry[1] === "DELETE_CAR").length, 3);

const mission = run({ duration: 4000, changes: { mission: (t) => t >= 1300 } });
assert.equal(mission.filter((entry) => entry[1] === "DELETE_CAR").length, 3);
assert(!mission.some((entry) => entry[0] >= 1300 && entry[1] === "CREATE_CAR"));

const manual = run({ duration: 4000, changes: { key: (t, key) => key === 120 && t >= 1200 && t <= 1600 } });
assert.deepEqual(takeActive(manual).map((entry) => entry[2]), [519, 577]);
assert.equal(manual.filter((entry) => entry[1] === "DELETE_CAR").length, 1, "skip keeps the apron display");
const disabled = run({ duration: 4000, changes: { key: (t, key) => key === 118 && t >= 1300 && t <= 1800 } });
assert.deepEqual(disabled.filter((entry) => entry[1] === "message").map((entry) => entry[2]), ["Jetfield traffic off"]);
assert.equal(disabled.filter((entry) => entry[1] === "DELETE_CAR").length, 3);
assert(!disabled.some((entry) => entry[0] >= 1300 && entry[1] === "CREATE_CAR"));

const timeout = run({ duration: 5000, streamingFails: true });
assert(!timeout.some((entry) => entry[1] === "CREATE_CAR"));
assert(timeout.some((entry) => entry[1] === "MARK_MODEL_AS_NO_LONGER_NEEDED"));
assert.equal(run({ duration: 1000, host: "sa_unreal" }).length, 0);

if (process.argv[2]) {
  const library = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const commands = new Map(library.extensions.flatMap((ext) => ext.commands)
    .map((item) => [item.name, item]));
  for (const [, name, ...args] of fleet.filter((entry) => /^[A-Z_]+$/.test(entry[1]))) {
    assert(commands.has(name), "San Andreas binding missing: " + name);
    assert.equal((commands.get(name).input ?? []).length, args.length, name);
  }
}
if (process.argv[3]) {
  const trace = {
    phases: phaseStarts.map((entry) => ({
      name: entry[4],
      points: pointsFor(entry[4]).filter((_, i) => i % 10 === 0).map((row) => row.slice(3)),
    })),
    parked: parked.map((entry) => ({ model: entry[2], pos: entry.slice(3) })),
  };
  fs.writeFileSync(process.argv[3], JSON.stringify(trace));
}
console.log("Classic SA traffic bindings, separated runways, two parked jets, and cleanup passed.");
