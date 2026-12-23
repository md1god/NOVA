import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const fixture = JSON.parse(readFileSync(0, "utf8"));
assert.equal(fixture.format, "nova.f64.sqrt-oracle/1");
assert.equal(fixture.precision_decimal_digits, 800);
assert.equal(fixture.vectors.length, 140);

const buffer = new ArrayBuffer(8);
const view = new DataView(buffer);
function fromBits(hex) {
  view.setBigUint64(0, BigInt(`0x${hex}`), false);
  return view.getFloat64(0, false);
}
function toBits(value) {
  view.setFloat64(0, value, false);
  return view.getBigUint64(0, false).toString(16).padStart(16, "0");
}

const seen = new Set();
for (const vector of fixture.vectors) {
  assert(!seen.has(vector.input_bits), `duplicate input vector ${vector.input_bits}`);
  seen.add(vector.input_bits);
  const actual = toBits(Math.sqrt(fromBits(vector.input_bits)));
  assert.equal(actual, vector.sqrt_bits, `Math.sqrt mismatch for input bits ${vector.input_bits}`);
}
console.log(`PASS: JavaScript Math.sqrt matched the 800-digit Decimal oracle for ${fixture.vectors.length} binary64 inputs.`);
