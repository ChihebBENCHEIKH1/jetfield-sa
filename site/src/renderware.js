// Reader for the RenderWare 3.6 DFF and D3D9 TXD layouts exported by Jetfield.
const RW = {
  struct: 1, string: 2, extension: 3, texture: 6, material: 7, materialList: 8,
  frameList: 14, geometry: 15, clump: 16, atomic: 20, nativeTexture: 21,
  dictionary: 22, geometryList: 26, frameName: 0x253f2fe, collision: 0x253f2fa,
};

const decoder = new TextDecoder();
const library = 0x1803ffff;

function expect(condition, message) {
  if (!condition) throw new Error(message);
}

class Reader {
  constructor(buffer, start = 0, length = buffer.byteLength) {
    this.data = new DataView(buffer, start, length);
    this.offset = 0;
  }

  get remaining() { return this.data.byteLength - this.offset; }

  value(size, getter) {
    expect(this.remaining >= size, "Truncated RenderWare payload");
    const value = this.data[getter](this.offset, true);
    this.offset += size;
    return value;
  }

  u8() { return this.value(1, "getUint8"); }
  u16() { return this.value(2, "getUint16"); }
  u32() { return this.value(4, "getUint32"); }
  i32() { return this.value(4, "getInt32"); }
  f32() {
    const value = this.value(4, "getFloat32");
    expect(Number.isFinite(value), "Invalid RenderWare float");
    return value;
  }

  take(size) {
    expect(Number.isInteger(size) && size >= 0 && size <= this.remaining, "Truncated RenderWare payload");
    const start = this.data.byteOffset + this.offset;
    this.offset += size;
    return new Reader(this.data.buffer, start, size);
  }

  bytes() { return new Uint8Array(this.data.buffer, this.data.byteOffset, this.data.byteLength); }
  text() { return decoder.decode(this.bytes()).split("\0", 1)[0]; }
  skip(size) { this.take(size); }
}

function children(reader) {
  const result = [];
  while (reader.remaining) {
    const id = reader.u32();
    const length = reader.u32();
    expect(reader.u32() === library, "Unsupported RenderWare library ID");
    result.push({ id, reader: reader.take(length) });
  }
  return result;
}

function one(chunks, id) {
  const matches = chunks.filter(chunk => chunk.id === id);
  expect(matches.length === 1, `Expected one RenderWare chunk 0x${id.toString(16)}`);
  return matches[0].reader;
}

function floats(reader, count) {
  return Float32Array.from({ length: count }, () => reader.f32());
}

function framesFrom(chunks) {
  const reader = one(chunks, RW.struct);
  const count = reader.u32();
  const names = chunks.filter(chunk => chunk.id === RW.extension);
  expect(count <= 128 && reader.remaining === count * 56 && names.length === count, "Invalid frame list");
  return Array.from({ length: count }, (_, index) => {
    const axes = floats(reader, 9);
    const translation = floats(reader, 3);
    const parent = reader.i32();
    reader.skip(4);
    expect(parent >= -1 && parent < index, "Invalid frame parent");
    const name = one(children(names[index].reader), RW.frameName).text();
    return { name, axes, translation, parent };
  });
}

function geometryFrom(chunks) {
  const reader = one(chunks, RW.struct);
  const flags = reader.u32();
  const faces = reader.u32();
  const vertices = reader.u32();
  expect(reader.u32() === 1 && flags === 0x10076, "Unsupported Jetfield geometry flags");
  expect(vertices <= 65535 && reader.remaining === vertices * 32 + faces * 8 + 24, "Invalid geometry size");
  const uv = floats(reader, vertices * 2);
  const indices = new Uint16Array(faces * 3);
  for (let i = 0; i < faces; i += 1) {
    const b = reader.u16();
    const a = reader.u16();
    const material = reader.u16();
    const c = reader.u16();
    expect(material === 0 && Math.max(a, b, c) < vertices, "Invalid triangle");
    indices.set([a, b, c], i * 3);
  }
  reader.skip(16);
  expect(reader.u32() === 1 && reader.u32() === 1, "Geometry needs positions and normals");
  const positions = floats(reader, vertices * 3);
  const normals = floats(reader, vertices * 3);
  const materials = children(one(chunks, RW.materialList));
  const material = children(one(materials, RW.material));
  const texture = children(one(material, RW.texture)).find(chunk => chunk.id === RW.string);
  expect(texture, "Missing material texture name");
  return { uv, indices, positions, normals, texture: texture.reader.text() };
}

function collisionFrom(extensions) {
  const readers = extensions.flatMap(extension => children(extension.reader));
  const reader = one(readers, RW.collision);
  expect(reader.take(4).text() === "COL3" && reader.u32() + 8 === reader.data.byteLength, "Invalid COL3 record");
  const slot = reader.take(22).text();
  const modelId = reader.u16();
  reader.skip(40);
  reader.skip(2);
  const count = reader.u16();
  reader.skip(12);
  const start = reader.u32() + 4;
  reader.skip(start - reader.offset);
  expect(count <= 128 && reader.remaining >= count * 28, "Invalid collision boxes");
  const boxes = Array.from({ length: count }, () => {
    const min = floats(reader, 3);
    const max = floats(reader, 3);
    reader.skip(4);
    expect(min.every((value, axis) => value < max[axis]), "Invalid collision bounds");
    return { min, max };
  });
  return { slot, modelId, boxes };
}

export function readDff(buffer) {
  const clump = children(one(children(new Reader(buffer)), RW.clump));
  const header = one(clump, RW.struct);
  const count = header.u32();
  const frames = framesFrom(children(one(clump, RW.frameList)));
  const group = children(one(clump, RW.geometryList));
  const geometry = group.filter(chunk => chunk.id === RW.geometry).map(chunk => geometryFrom(children(chunk.reader)));
  expect(geometry.length === one(group, RW.struct).u32(), "Geometry count mismatch");
  const atomics = clump.filter(chunk => chunk.id === RW.atomic).map(chunk => {
    const reader = one(children(chunk.reader), RW.struct);
    const frame = reader.u32();
    const mesh = reader.u32();
    const visible = (reader.u32() & 4) !== 0;
    expect(frame < frames.length && mesh < geometry.length, "Invalid atomic reference");
    return { frame, mesh, visible };
  });
  expect(atomics.length === count && count > 0, "Atomic count mismatch");
  const collision = collisionFrom(clump.filter(chunk => chunk.id === RW.extension));
  return { frames, geometry, atomics, collision };
}

export function readTxd(buffer) {
  const dictionary = children(one(children(new Reader(buffer)), RW.dictionary));
  const header = one(dictionary, RW.struct);
  expect(header.u16() === 1 && header.u16() === 2, "Expected a single D3D9 texture");
  const reader = one(children(one(dictionary, RW.nativeTexture)), RW.struct);
  expect(reader.u32() === 9, "Expected a D3D9 native texture");
  reader.skip(4);
  const name = reader.take(32).text();
  reader.skip(36);
  expect(reader.u32() === 21, "Expected D3D A8R8G8B8 pixels");
  const width = reader.u16();
  const height = reader.u16();
  expect(reader.u8() === 32 && reader.u8() === 1, "Expected one 32-bit mip level");
  reader.skip(2);
  const size = reader.u32();
  expect(width > 0 && height > 0 && size === width * height * 4 && size === reader.remaining,
    "Invalid texture dimensions or size");
  const bgra = reader.take(size).bytes();
  const rgba = new Uint8Array(size);
  for (let i = 0; i < size; i += 4) {
    rgba[i] = bgra[i + 2];
    rgba[i + 1] = bgra[i + 1];
    rgba[i + 2] = bgra[i];
    rgba[i + 3] = bgra[i + 3];
  }
  return { name, width, height, rgba };
}

export function checkTexture(model, texture) {
  expect(model.geometry.every(part => part.texture === texture.name), "DFF material and TXD name differ");
}
