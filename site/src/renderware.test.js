import { readFileSync } from "node:fs";
import { test } from "node:test";
import assert from "node:assert/strict";
import { fleet } from "./fleet.js";
import { checkTexture, readDff, readTxd } from "./renderware.js";

const asset = (path) => Uint8Array.from(readFileSync(new URL(`../../${path}`, import.meta.url))).buffer;

for (const [slot, { id, propellers }] of Object.entries(fleet)) {
  test(`${slot} resolves every released livery and collision box`, () => {
    const model = readDff(asset(`models/${slot}.dff`));
    assert.equal(model.collision.modelId, id);
    assert.equal(model.collision.slot, slot);
    assert.equal(model.collision.boxes.length, 3);
    assert.equal(model.atomics.length, 4 + propellers * 2);
    assert.equal(model.atomics.filter(atomic => !atomic.visible).length, propellers);
    assert.ok(model.geometry.reduce((total, item) => total + item.indices.length / 3, 0) > 1900);
    const pixels = new Set();
    for (const paint of ["onyx", "champagne", "pearl"]) {
      const texture = readTxd(asset(`liveries/${paint}/${slot}.txd`));
      checkTexture(model, texture);
      assert.deepEqual([texture.width, texture.height], [64, 512]);
      pixels.add(texture.rgba.slice(40, 44).join(","));
    }
    assert.equal(pixels.size, 3);
  });
}

test("rejects truncated, incompatible and mismatched inputs", () => {
  const dff = asset("models/shamal.dff");
  const txd = asset("liveries/onyx/at400.txd");
  assert.throws(() => readDff(dff.slice(0, -1)), /Truncated/);
  assert.throws(() => readTxd(txd.slice(0, -1)), /Truncated/);
  assert.throws(() => checkTexture(readDff(dff), readTxd(txd)), /names? differ/);
  new DataView(dff).setUint32(8, 0, true);
  assert.throws(() => readDff(dff), /Unsupported RenderWare/);
});
