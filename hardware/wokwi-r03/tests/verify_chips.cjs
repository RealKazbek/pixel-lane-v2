const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

function openChip(name, width = 0, height = 0) {
  const wasm = fs.readFileSync(path.join(__dirname, '../chips', name + '.chip.wasm'));
  const memory = new WebAssembly.Memory({initial: 4});
  const view = new DataView(memory.buffer);
  const bytes = new Uint8Array(memory.buffer);
  const pins = new Map();
  const states = [];
  const watches = new Map();
  let instance;
  let image;
  function set(pin, value) {
    if (states[pin] === value) return;
    states[pin] = value;
    const callback = watches.get(pin);
    if (callback) instance.exports.__indirect_function_table.get(callback.index)(callback.data, pin, value);
  }
  const env = {
    memory,
    pinInit(ptr, mode) {
      const pin = states.length;
      const name = Buffer.from(bytes.subarray(ptr, bytes.indexOf(0, ptr))).toString();
      pins.set(name, pin);
      states.push(Number(mode === 2));
      return pin;
    },
    pinWatch(pin, ptr) {
      watches.set(pin, {data: view.getUint32(ptr, true), index: view.getUint32(ptr + 8, true)});
      return 1;
    },
    pinRead: (pin) => states[pin],
    pinWrite: set,
    framebufferInit(w, h) {
      view.setUint32(w, width, true);
      view.setUint32(h, height, true);
      return 1;
    },
    bufferWrite(_buffer, _offset, ptr, length) {
      image = Buffer.from(bytes.subarray(ptr, ptr + length));
    },
  };
  instance = new WebAssembly.Instance(new WebAssembly.Module(wasm), {env});
  assert.equal(instance.exports.__wokwi_api_version_1(), 1);
  instance.exports.chipInit();
  return {
    drive: (name, value) => set(pins.get(name), value),
    read: (name) => states[pins.get(name)],
    pixel: (x, y) => image.readUInt32LE((x + y * width) * 4),
  };
}
const hct = openChip('74hct14');
hct.drive('VCC', 1);
for (let gate = 1; gate <= 6; gate++) {
  assert.equal(hct.read(gate + 'Y'), 1);
  hct.drive(gate + 'A', 1);
  assert.equal(hct.read(gate + 'Y'), 0);
  hct.drive(gate + 'A', 0);
  assert.equal(hct.read(gate + 'Y'), 1);
}
const head = openChip('traffic-light', 24, 61);
head.drive('COM', 1);
const lamps = ['R', 'Y', 'G'];
const snapshot = () => lamps.map((_, i) => head.pixel(12, 11 + 19 * i));
const off = snapshot();
for (const [i, lamp] of lamps.entries()) {
  head.drive(lamp, 0);
  const colors = snapshot();
  assert.notEqual(colors[i], off[i]);
  assert.deepEqual(colors.map((color, j) => j === i ? off[i] : color), off);
  head.drive(lamp, 1);
  assert.deepEqual(snapshot(), off);
}
head.drive('R', 0);
head.drive('Y', 0);
assert.notEqual(snapshot()[0], off[0]);
assert.notEqual(snapshot()[1], off[1]);
assert.equal(snapshot()[2], off[2]);
head.drive('COM', 0);
assert.deepEqual(snapshot(), off);
console.log('OK: 6 inverting gates, independent R/Y/G, R+Y, and power-off behavior.');
