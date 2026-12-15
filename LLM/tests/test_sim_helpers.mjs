import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const helpers = require("../static/sim-helpers.js");

// 1. Test rk4 on exponential decay dy/dt = -y, y(0) = 1 => y(1) = exp(-1)
let state = [1.0];
const dt = 0.01;
for (let i = 0; i < 100; i++) {
  const next = helpers.rk4(state, dt, ([y]) => [-y], i * dt);
  assert.notEqual(next, state, "rk4 must return a new array");
  state = next;
}
assert.ok(Math.abs(state[0] - Math.exp(-1)) < 1e-8, `Expected ~exp(-1), got ${state[0]}`);

// 2. Test rk4 on simple harmonic oscillator x'' = -x (energy conservation)
let sho = [1.0, 0.0]; // [x, v]
for (let i = 0; i < 1000; i++) {
  sho = helpers.rk4(sho, 0.01, ([x, v]) => [v, -x], i * 0.01);
}
const energy = 0.5 * (sho[0] ** 2 + sho[1] ** 2);
assert.ok(Math.abs(energy - 0.5) < 1e-6, `Energy drifted: ${energy}`);

// 3. Test drawAxes coordinate mapping without DOM/canvas context
const mapper = helpers.drawAxes(null, {
  width: 600,
  height: 400,
  padding: 50,
  xMin: 0,
  xMax: 10,
  yMin: -5,
  yMax: 5,
});
assert.equal(mapper.toPxX(0), 50);
assert.equal(mapper.toPxX(10), 550);
assert.equal(mapper.toPxY(0), 200);
assert.ok(Math.abs(mapper.toWorldX(300) - 5) < 1e-9);
assert.ok(Math.abs(mapper.toWorldY(200) - 0) < 1e-9);

console.log("sim-helpers.js Node tests passed");

