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

module.exports = { run };
