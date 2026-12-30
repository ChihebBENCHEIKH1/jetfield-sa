// Jetfield for the original PC release of GTA San Andreas and CLEO Redux.
(() => {
  if (HOST !== "sa") {
    exit("Jetfield needs classic GTA San Andreas.");
    return;
  }

  const airport = { northY: -2493.5, southY: -2593.0, connectorX: 1884, ground: 13.54 };
  const fleet = [
    { model: 519, name: "Aster", clearance: 2.480 },
    { model: 577, name: "Vela", clearance: 3.645 },
    { model: 592, name: "Orion", clearance: 4.253 },
    { model: 593, name: "Rook", clearance: 1.412, pace: 0.76, fixedGear: true },
    { model: 553, name: "Brant", clearance: 2.990, pace: 0.89, fixedGear: true },
  ];
  const toggleKey = 118; // F7
  const nextKey = 120; // F9
  const lockoutPlayer = 3;
  const modelTimeout = 3500;
  const point = (x, y, z = 0) => ({ x, y, z });
  const displays = [
    { plane: fleet[1], pos: point(1854, -2441), car: null, retryAfter: 0 },
    { plane: fleet[2], pos: point(1924, -2433), car: null, retryAfter: 0 },
  ];
  const { northY, southY, connectorX } = airport;
  const hold = point(connectorX, -2545);

  // Land eastbound on the north runway, then use the paved eastern
  // connector to depart westbound on the south runway.
  const stages = [
    ["Final approach", 10, point(1210, northY, 55), point(1320, northY, 34),
      point(1465, northY, 2), point(1540, northY)],
    ["Landing roll", 8, point(1540, northY), point(1655, northY),
      point(1740, northY), point(1780, northY)],
    ["Runway exit", 11, point(1780, northY), point(1843, northY),
      point(connectorX, northY), point(connectorX, -2525)],
    ["Taxi", 5, point(connectorX, -2525), point(connectorX, -2534),
      point(connectorX, -2540), hold],
    ["Hold short", 3, hold, hold, hold, hold, point(0, -1)],
    ["Line-up", 8, hold, point(connectorX, -2577),
      point(1873, southY), point(1842, southY)],
    ["Takeoff roll", 8, point(1842, southY), point(1828, southY),
      point(1680, southY), point(1535, southY)],
    ["Climb-out", 10, point(1535, southY), point(1420, southY),
      point(1265, southY, 28), point(1115, southY, 64)],
  ];

  let enabled = true;
  let requested = null;
  let flight = null;
  let nextIndex = 0;
  let nextSpawn = 0;
  let toggleWasHeld = false;
  let nextWasHeld = false;

  function sample(seconds) {
    for (const [phase, duration, a, b, c, d, holdDirection] of stages) {
      if (seconds >= duration) {
        seconds -= duration;
        continue;
      }
      const t = seconds / duration;
      const r = 1 - t;
      const pos = {};
      const direction = {};
      for (const axis of ["x", "y", "z"]) {
        pos[axis] = r ** 3 * a[axis] + 3 * r * r * t * b[axis] + 3 * r * t * t * c[axis] + t ** 3 * d[axis];
        direction[axis] = r * r * (b[axis] - a[axis]) + 2 * r * t * (c[axis] - b[axis]) + t * t * (d[axis] - c[axis]);
      }
      return { phase, pos, direction: holdDirection ?? direction, gearUp: phase === "Climb-out" && pos.z >= 8 };
    }
    return null;
  }

  function orient(car, direction) {
    const yaw = Math.atan2(-direction.x, direction.y) / 2;
    const pitch = Math.atan2(direction.z, Math.hypot(direction.x, direction.y)) / 2;
    native("SET_VEHICLE_QUATERNION", car,
      Math.sin(pitch) * Math.cos(yaw), Math.sin(pitch) * Math.sin(yaw),
      Math.cos(pitch) * Math.sin(yaw), Math.cos(pitch) * Math.cos(yaw));
  }

  function deleteCar(car) {
    if (car !== null && native("DOES_VEHICLE_EXIST", car)) native("DELETE_CAR", car);
  }

  function releaseRequest() {
    if (requested) {
      native("MARK_MODEL_AS_NO_LONGER_NEEDED", requested.plane.model);
      requested = null;
    }
  }

  function endFlight() {
    if (flight) {
      deleteCar(flight.car);
      flight = null;
    }
  }

  function clearAirport() {
    endFlight();
    releaseRequest();
    for (const display of displays) {
      deleteCar(display.car);
      display.car = null;
      display.retryAfter = 0;
    }
  }

  function positionFlight(state) {
    const { pos, direction, gearUp, phase } = state;
    const { car, plane } = flight;
    native("SET_CAR_COORDINATES_NO_OFFSET", car, pos.x, pos.y, airport.ground + plane.clearance + pos.z);
    orient(car, direction);
    if (!plane.fixedGear && gearUp !== flight.gearUp) {
      native("SET_PLANE_UNDERCARRIAGE_UP", car, gearUp);
      flight.gearUp = gearUp;
    }
    if (phase !== flight.phase) {
      log("Jetfield:", plane.name, phase);
      flight.phase = phase;
    }
  }

  function request(plane, display, now) {
    native("REQUEST_MODEL", plane.model);
    requested = { plane, display, since: now };
  }

  function streamRequested(now) {
    const { plane, display, since } = requested;
    if (!native("HAS_MODEL_LOADED", plane.model)) {
      if (now - since >= modelTimeout) {
        log("Jetfield: model did not stream", plane.model);
        releaseRequest();
        if (display) display.retryAfter = now + 6500;
        else nextSpawn = now + 6500;
      }
      return;
    }

    const state = display ? null : sample(0);
    const { x, y, z } = display ? display.pos : state.pos;
    const car = native("CREATE_CAR", plane.model, x, y, airport.ground + plane.clearance + z);
    releaseRequest();
    if (typeof car !== "number" || !native("DOES_VEHICLE_EXIST", car)) {
      if (display) display.retryAfter = now + 6500;
      else nextSpawn = now + 6500;
      return;
    }
    native("SET_CAR_COLLISION", car, false);
    native("SET_CAR_CAN_BE_VISIBLY_DAMAGED", car, false);
    native("LOCK_CAR_DOORS", car, lockoutPlayer);
    native("FREEZE_CAR_POSITION", car, true);
    if (display) {
      display.car = car;
      native("SET_CAR_COORDINATES_NO_OFFSET", car, x, y, airport.ground + plane.clearance);
      native("SET_CAR_HEADING", car, 0);
      if (!plane.fixedGear) native("SET_PLANE_UNDERCARRIAGE_UP", car, false);
      return;
    }
    flight = { car, plane, start: now };
    positionFlight(state);
  }

  function advance(now) {
    if (flight && !native("DOES_VEHICLE_EXIST", flight.car)) {
      flight = null;
      nextSpawn = now + 2000;
    }
    if (flight) {
      const elapsed = Math.max(0, now - flight.start) / 1000;
      const state = sample(elapsed * (flight.plane.pace ?? 1));
      if (state) positionFlight(state);
      else {
        endFlight();
        nextSpawn = now + 4500;
      }
    }
    if (requested) {
      streamRequested(now);
      return;
    }
    if (!flight && now >= nextSpawn) {
      const plane = fleet[nextIndex];
      nextIndex = (nextIndex + 1) % fleet.length;
      request(plane, null, now);
      return;
    }
    if (now < displayCheckAt) return;
    displayCheckAt = now + 500;
    for (const display of displays) {
      if (display.car !== null && !native("DOES_VEHICLE_EXIST", display.car)) display.car = null;
      if (display.car === null && now >= display.retryAfter) {
        request(display.plane, display, now);
        break;
      }
    }
  }

  let inServiceArea = false;
  let displayCheckAt = 0;
  while (true) {
    wait(flight ? 16 : 100);
    const now = native("GET_GAME_TIMER");
    const toggle = native("IS_KEY_PRESSED", toggleKey);
    const next = native("IS_KEY_PRESSED", nextKey);
    if (toggle && !toggleWasHeld) {
      enabled = !enabled;
      showTextBox(enabled ? "Jetfield traffic on" : "Jetfield traffic off");
    }
    toggleWasHeld = toggle;

    if (!enabled || ONMISSION || !native("IS_PLAYER_PLAYING", 0) || native("GET_AREA_VISIBLE") !== 0) {
      if (inServiceArea) clearAirport();
      inServiceArea = false;
      nextWasHeld = next;
      continue;
    }
    const char = native("GET_PLAYER_CHAR", 0);
    const pos = native("GET_CHAR_COORDINATES", char);
    if (!(pos.x > 1120 && pos.x < 2260 && Math.abs(pos.y - northY) < 350 && pos.z < 220)) {
      if (inServiceArea) clearAirport();
      inServiceArea = false;
      nextWasHeld = next;
      continue;
    }
    inServiceArea = true;
    if (next && !nextWasHeld) {
      endFlight();
      if (requested && !requested.display) releaseRequest();
      nextSpawn = 0;
    }
    nextWasHeld = next;
    advance(now);
  }
})();
