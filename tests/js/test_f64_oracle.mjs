import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const fixture = JSON.parse(readFileSync(0, "utf8"));
assert.equal(fixture.format, "nova.f64.arithmetic-oracle/1");
assert.equal(fixture.oracle, "exact rational with correctly rounded binary64 conversion");
assert.equal(fixture.vectors.length, fixture.count);
assert(fixture.vectors.length >= 140, "expected at least 140 independent oracle pairs");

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

let checks = 0;
for (const vector of fixture.vectors) {
  const left = fromBits(vector.left_bits);
  const right = fromBits(vector.right_bits);
  const jsBinary = {
    add: left + right,
    sub: left - right,
    mul: left * right,
    div: left / right,
  };
  for (const [op, actual] of Object.entries(jsBinary)) {
    const expected = vector.results[op];
    if (expected === null) {
      assert(
        !Number.isFinite(actual),
        `${op} overflow/zero-division mismatch for ${vector.left_bits} and ${vector.right_bits}`,
      );
    } else {
      assert.equal(
        toBits(actual),
        expected,
        `${op} mismatch for ${vector.left_bits} and ${vector.right_bits}`,
      );
    }
    checks++;
  }
  const jsCompare = {
    eq: left === right,
    ne: left !== right,
    lt: left < right,
    le: left <= right,
    gt: left > right,
    ge: left >= right,
  };
  for (const [op, actual] of Object.entries(jsCompare)) {
    assert.equal(
      actual,
      vector.comparisons[op],
      `comparison ${op} mismatch for ${vector.left_bits} and ${vector.right_bits}`,
    );
    checks++;
  }
  assert.equal(toBits(-left), vector.unary.neg, `neg mismatch for ${vector.left_bits}`);
  assert.equal(toBits(Math.abs(left)), vector.unary.abs, `abs mismatch for ${vector.left_bits}`);
  checks += 2;
}
console.log(
  `PASS: JavaScript f64 operations matched the independent rational oracle for ` +
  `${fixture.vectors.length} input pairs (${checks} checks).`,
);
