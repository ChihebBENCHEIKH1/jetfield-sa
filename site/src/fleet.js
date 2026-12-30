export const fleet = {
  shamal: { name: "Aster", slot: "Shamal", id: 519, paint: "onyx", type: "Compact jet", propellers: 0 },
  at400: { name: "Vela", slot: "AT-400", id: 577, paint: "champagne", type: "T-tail jet", propellers: 0 },
  androm: { name: "Orion", slot: "Andromada", id: 592, paint: "pearl", type: "Long-range jet", propellers: 0 },
  dodo: { name: "Rook", slot: "Dodo", id: 593, paint: "pearl", type: "High-wing bush plane", propellers: 1 },
  nevada: { name: "Brant", slot: "Nevada", id: 553, paint: "champagne", type: "Twin-engine cargo transport", propellers: 2 },
};

export const aircraftById = new Map(Object.values(fleet).map(aircraft => [aircraft.id, aircraft]));
