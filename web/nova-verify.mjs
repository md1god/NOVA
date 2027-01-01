// NOVA receipt verifier for browsers and Node (no dependencies, no network, no server).
//
// It re-executes `nova.receipt/0.1`, `nova.receipt/0.2`, and `nova.receipt/0.3` receipts locally
// and checks every applicable SHA-256 digest.
// Scope: i32, i64, bool and scalar f64 programs, including bounded loops and pure lazy conditional
// regions. f64[] arrays support len, get, sum, mean, min and max. Capability/effect graphs are
// supported only when every effect is `core.i32.trace`; those effects are checked as explicit
// trusted assumptions and are not performed by the browser verifier. Anything else is reported as
// "unsupported", never as "verified".
//
// What "verified" means: the claimed result is reproducible from the embedded program and
// inputs. It does not say who made the receipt or that the program tests the right claim.

export const MAX_RECEIPT_TEXT_BYTES = 64 * 1024 * 1024;
export const MAX_JSON_TOKENS = 500_000;

const FORMAT = "nova.receipt/0.1";
const FORMAT_V2 = "nova.receipt/0.2";
const FORMAT_V3 = "nova.receipt/0.3";
const ENSURE_PREFIX = "ensure:";
const EFFECT_ASSUMPTION = "the declared capability is validated; deterministic in-memory replay stubs stand in for effects and perform no external host I/O";
const LEGACY_EFFECT_ASSUMPTION = "host grants the declared capability and executes the effect; external effect output is outside this receipt";
const I32_MIN = -(2n ** 31n);
const I32_MAX = 2n ** 31n - 1n;
const MAX_NODES = 100000;
const MAX_TOTAL_NODES = 250000;
const MAX_GRAPHS = 64;
const MAX_ID = 256;
const I64_MIN = -(2n ** 63n);
const I64_MAX = 2n ** 63n - 1n;
const U64_MIN = 0n;
const U64_MAX = 2n ** 64n - 1n;
const LOOP_OP = "core.loop.fold";
const REGION_IF_OP = "core.region.if";
const MAX_ITERS_LIMIT = 1000000000;
const MAX_LOOP_WORK = 5000000; // body nodes evaluated in loops before the browser gives up
const MAX_REGION_WORK = 5000000; // selected conditional-region nodes replayed before the browser gives up
const MAX_NESTED_REGION_DEPTH = 16;

class Failed extends Error {}
class Unsupported extends Error {}
const fail = (m) => { throw new Failed(m); };
const unsupported = (m) => { throw new Unsupported(m); };

function preflightJsonTokens(text) {
  if (typeof text !== "string") fail("Receipt text must be a string.");
  let tokens = 0;
  let index = 0;
  const delimiters = new Set([" ", "\t", "\r", "\n", ",", ":", "]", "}"]);
  while (index < text.length) {
    const ch = text[index];
    if (delimiters.has(ch)) { index++; continue; }
    tokens++;
    if (ch === '"') {
      index++;
      while (index < text.length) {
        const current = text[index];
        if (current === "\\") index += 2;
        else if (current === '"') { index++; break; }
        else index++;
      }
    } else if (ch === "{" || ch === "[") {
      index++;
    } else {
      while (index < text.length && !delimiters.has(text[index])) index++;
    }
    if (tokens > MAX_JSON_TOKENS)
      unsupported("Receipt exceeds the JSON token verifier limit of " + MAX_JSON_TOKENS + ".");
  }
}

const OPS = {
  "core.i32.add.checked": [["left", "right"], ["i32", "i32"], "i32"],
  "core.i32.sub.checked": [["left", "right"], ["i32", "i32"], "i32"],
  "core.i32.mul.checked": [["left", "right"], ["i32", "i32"], "i32"],
  "core.i32.div.checked": [["left", "right"], ["i32", "i32"], "i32"],
  "core.i32.rem.checked": [["left", "right"], ["i32", "i32"], "i32"],
  "core.i32.add.wrapping": [["left", "right"], ["i32", "i32"], "i32"],
  "core.i32.sub.wrapping": [["left", "right"], ["i32", "i32"], "i32"],
  "core.i32.mul.wrapping": [["left", "right"], ["i32", "i32"], "i32"],
  "core.i32.eq": [["left", "right"], ["i32", "i32"], "bool"],
  "core.i32.ne": [["left", "right"], ["i32", "i32"], "bool"],
  "core.i32.lt": [["left", "right"], ["i32", "i32"], "bool"],
  "core.i32.le": [["left", "right"], ["i32", "i32"], "bool"],
  "core.i32.gt": [["left", "right"], ["i32", "i32"], "bool"],
  "core.i32.ge": [["left", "right"], ["i32", "i32"], "bool"],
  "core.bool.and": [["left", "right"], ["bool", "bool"], "bool"],
  "core.bool.or": [["left", "right"], ["bool", "bool"], "bool"],
  "core.bool.not": [["value"], ["bool"], "bool"],
  "core.bool.select": [["condition", "if_true", "if_false"], ["bool", "same", "same"], "same"],
};
// Any field this verifier does not understand might carry semantics (as `requires`/`ensures` once did),
// so unknown keys make the receipt "unsupported" instead of being silently ignored.
const MODULE_KEYS = new Set(["format", "module", "graphs"]);
const REFINEMENT_NAME = /^[A-Z][A-Za-z0-9_]{0,63}$/;
const REFINEMENT_BASES = new Map([
  ["i32", [I32_MIN, I32_MAX]],
  ["i64", [I64_MIN, I64_MAX]],
  ["u64", [U64_MIN, U64_MAX]],
]);

function checkRefinementDecl(attrRef, baseType, id) {
  if (!isObj(attrRef) || !sameKeys(attrRef, ["name", "min", "max"]))
    fail(`Node ${id}: refinement must be an object with exactly name, min and max.`);
  const { name, min, max } = attrRef;
  if (typeof name !== "string" || !REFINEMENT_NAME.test(name))
    fail(`Node ${id}: invalid refinement name.`);
  const range = REFINEMENT_BASES.get(baseType);
  if (!range)
    fail(`Node ${id}: a refinement needs an i32, i64 or u64 base type, not ${JSON.stringify(baseType)}.`);
  const lo = asInt(min, baseType);
  const hi = asInt(max, baseType);
  if (lo === null || hi === null || lo > hi || lo < range[0] || hi > range[1])
    fail(`Node ${id}: invalid refinement: refinement bounds must fit the ${baseType} range [${range[0]}, ${range[1]}].`);
  return { name, baseType, min: lo, max: hi };
}

function checkRefinementValue(ref, value, id) {
  if (value < ref.min || value > ref.max)
    fail(`Node ${id}: received ${typeof value} outside refinement ${ref.name} (${ref.baseType} in [${ref.min}, ${ref.max}]).`);
}
const GRAPH_KEYS = new Set(["name", "nodes", "outputs", "capabilities", "requires", "ensures"]);
const NODE_KEYS = new Set(["id", "op", "version", "inputs", "outputs", "attributes", "capability"]);
const RECEIPT_KEYS = new Set(["format", "graph", "module", "inputs", "result", "digests", "backends", "contracts", "trustedBase", "assumptions"]);
const onlyKnown = (obj, allowed, what) => {
  for (const k of Object.keys(obj)) if (!allowed.has(k)) unsupported(`unknown ${what} field ${JSON.stringify(k).slice(0, 40)}`);
};
const OTHER_TYPES = new Set(["u32", "f32", "str", "bytes"]);
const SCALAR_TYPES = new Set(["i32", "i64", "u64", "bool", "f64"]); // loop state stays scalar
const VALUE_TYPES = new Set([...SCALAR_TYPES, "f64[]"]);
const MAX_ARRAY = 1000000;
const MAX_MATRIX_WORK = 20000000;
const MAX_EXACT_F64_INTEGER = 2n ** 53n;
const MAX_PERMUTATIONS = 100000;
const MAX_PERMUTATION_WORK = 20000000;
const MAX_POWER_REPLAY_WORK = 5000000;
OPS["core.f64a.len"] = [["array"], ["f64[]"], "i32"];
OPS["core.stats.fisher_exact"] = [["a", "b", "c", "d"], ["i32", "i32", "i32", "i32"], "f64"];
OPS["core.stats.power.two_proportion"] = [["control_probability", "treatment_probability", "sample_size", "simulations", "seed", "alpha"], ["f64", "f64", "i32", "i32", "i32", "f64"], "f64"];
OPS["core.stats.mde.two_proportion"] = [["control_probability", "target_power", "sample_size", "simulations", "seed", "alpha"], ["f64", "f64", "i32", "i32", "i32", "f64"], "f64"];
OPS["core.f64a.rank"] = [["array"], ["f64[]"], "f64[]"];
OPS["core.f64a.corr.spearman"] = [["x", "y"], ["f64[]", "f64[]"], "f64"];
OPS["core.stats.scan.corr.r"] = [["target", "matrix", "columns"], ["f64[]", "f64[]", "i32"], "f64[]"];
OPS["core.stats.scan.spearman.r"] = [["target", "matrix", "columns"], ["f64[]", "f64[]", "i32"], "f64[]"];
OPS["core.f64a.var.sample"] = [["array"], ["f64[]"], "f64"];
OPS["core.f64a.std.sample"] = [["array"], ["f64[]"], "f64"];
OPS["core.f64a.append"] = [["array", "value"], ["f64[]", "f64"], "f64[]"];
OPS["core.f64a.corr.pearson"] = [["x", "y"], ["f64[]", "f64[]"], "f64"];
OPS["core.stats.cohens_d"] = [["x", "y"], ["f64[]", "f64[]"], "f64"];
OPS["core.stats.chi_square"] = [["a", "b", "c", "d"], ["i32", "i32", "i32", "i32"], "f64"];
OPS["core.stats.p_adjust.bonferroni"] = [["p"], ["f64[]"], "f64[]"];
OPS["core.stats.p_adjust.bh"] = [["p"], ["f64[]"], "f64[]"];
OPS["core.stats.confirm.bh"] = [["p_discovery", "effect_discovery", "p_holdout", "effect_holdout", "alpha"], ["f64[]", "f64[]", "f64[]", "f64[]", "f64"], "f64[]"];
OPS["core.stats.split.discovery"] = [["x", "holdout_percent", "seed"], ["f64[]", "i32", "i32"], "f64[]"];
OPS["core.stats.split.holdout"] = [["x", "holdout_percent", "seed"], ["f64[]", "i32", "i32"], "f64[]"];
OPS["core.stats.permutation_test.corr"] = [["x", "y", "permutations", "seed"], ["f64[]", "f64[]", "i32", "i32"], "f64"];
OPS["core.stats.permutation_test.mean_diff"] = [["x", "y", "permutations", "seed"], ["f64[]", "f64[]", "i32", "i32"], "f64"];
OPS["core.stats.permutation_test.spearman"] = [["x", "y", "permutations", "seed"], ["f64[]", "f64[]", "i32", "i32"], "f64"];
OPS["core.stats.bootstrap_ci.mean"] = [["x", "resamples", "seed", "alpha"], ["f64[]", "i32", "i32", "f64"], "f64[]"];
OPS["core.stats.bootstrap_ci.corr"] = [["x", "y", "resamples", "seed", "alpha"], ["f64[]", "f64[]", "i32", "i32", "f64"], "f64[]"];
OPS["core.stats.bootstrap_ci.mean_diff"] = [["x", "y", "resamples", "seed", "alpha"], ["f64[]", "f64[]", "i32", "i32", "f64"], "f64[]"];
OPS["core.stats.bootstrap_ci.median"] = [["x", "resamples", "seed", "alpha"], ["f64[]", "i32", "i32", "f64"], "f64[]"];
OPS["core.stats.scan.corr.p"] = [["target", "matrix", "columns", "permutations", "seed"], ["f64[]", "f64[]", "i32", "i32", "i32"], "f64[]"];
OPS["core.stats.scan.spearman.p"] = [["target", "matrix", "columns", "permutations", "seed"], ["f64[]", "f64[]", "i32", "i32", "i32"], "f64[]"];
OPS["core.f64a.get"] = [["array", "index"], ["f64[]", "i32"], "f64"];
OPS["core.f64a.dot"] = [["left", "right"], ["f64[]", "f64[]"], "f64"];
OPS["core.f64m.transpose"] = [["matrix", "rows", "columns"], ["f64[]", "i32", "i32"], "f64[]"];
OPS["core.f64m.matmul"] = [["left", "right", "rows", "inner", "columns"], ["f64[]", "f64[]", "i32", "i32", "i32"], "f64[]"];
for (const n of ["sum", "mean", "min", "max"]) OPS[`core.f64a.${n}`] = [["array"], ["f64[]"], "f64"];
for (const n of ["add", "sub", "mul", "div", "rem"]) OPS[`core.i64.${n}.checked`] = [["left", "right"], ["i64", "i64"], "i64"];
for (const n of ["eq", "ne", "lt", "le", "gt", "ge"]) OPS[`core.i64.${n}`] = [["left", "right"], ["i64", "i64"], "bool"];
OPS["core.i32.to_i64"] = [["value"], ["i32"], "i64"];
OPS["core.i64.to_i32.checked"] = [["value"], ["i64"], "i32"];
for (const n of ["add", "sub", "mul", "div", "rem"]) OPS[`core.u64.${n}.checked`] = [["left", "right"], ["u64", "u64"], "u64"];
for (const n of ["eq", "ne", "lt", "le", "gt", "ge"]) OPS[`core.u64.${n}`] = [["left", "right"], ["u64", "u64"], "bool"];
OPS["core.i64.to_u64.checked"] = [["value"], ["i64"], "u64"];
OPS["core.u64.to_i64.checked"] = [["value"], ["u64"], "i64"];
OPS["core.i32.to_f64"] = [["value"], ["i32"], "f64"];
OPS["core.i32.trace"] = [["value"], ["i32"], "i32"];
for (const n of ["add", "sub", "mul", "div"]) OPS[`core.f64.${n}`] = [["left", "right"], ["f64", "f64"], "f64"];
for (const n of ["neg", "abs", "sqrt"]) OPS[`core.f64.${n}`] = [["value"], ["f64"], "f64"];
for (const n of ["eq", "ne", "lt", "le", "gt", "ge"]) OPS[`core.f64.${n}`] = [["left", "right"], ["f64", "f64"], "bool"];

export function supportedOperationNames() {
  return Object.keys(OPS).sort();
}

// An f64 is kept apart from an integer because canonical JSON writes 2.0 and 2 differently.
class F64 { constructor(v) { this.v = v; } }
const isObj = (v) => v !== null && typeof v === "object" && !Array.isArray(v) && !(v instanceof F64);
const sameKeys = (obj, keys) => {
  const a = Object.keys(obj).sort();
  const b = [...keys].sort();
  return a.length === b.length && a.every((k, i) => k === b[i]);
};
const codePointLength = (value) => Array.from(value).length;
const isPythonWhitespace = (codePoint) =>
  (codePoint >= 0x0009 && codePoint <= 0x000d) ||
  (codePoint >= 0x001c && codePoint <= 0x0020) ||
  codePoint === 0x0085 || codePoint === 0x00a0 || codePoint === 0x1680 ||
  (codePoint >= 0x2000 && codePoint <= 0x200a) ||
  codePoint === 0x2028 || codePoint === 0x2029 || codePoint === 0x202f ||
  codePoint === 0x205f || codePoint === 0x3000;
const hasPythonNonWhitespace = (value) =>
  Array.from(value).some((character) => !isPythonWhitespace(character.codePointAt(0)));

// ---- canonical JSON (must equal Python: sort_keys, compact, ensure_ascii) -----------------
function cmpCodePoints(a, b) {
  const A = Array.from(a, (c) => c.codePointAt(0));
  const B = Array.from(b, (c) => c.codePointAt(0));
  for (let i = 0; i < Math.min(A.length, B.length); i++) if (A[i] !== B[i]) return A[i] - B[i];
  return A.length - B.length;
}
function quote(s) {
  let out = '"';
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    const ch = s[i];
    if (ch === '"') out += '\\"';
    else if (ch === "\\") out += "\\\\";
    else if (ch === "\n") out += "\\n";
    else if (ch === "\r") out += "\\r";
    else if (ch === "\t") out += "\\t";
    else if (ch === "\b") out += "\\b";
    else if (ch === "\f") out += "\\f";
    else if (c < 0x20 || c > 0x7e) out += "\\u" + c.toString(16).padStart(4, "0");
    else out += ch;
  }
  return out + '"';
}
// Same text as Python's repr(float): shortest round-trip digits, exponent form outside [1e-4, 1e16).
function floatRepr(x) {
  if (!Number.isFinite(x)) unsupported("non-finite number in receipt");
  if (x === 0) return Object.is(x, -0) ? "-0.0" : "0.0";
  const [mantissa, exp] = x.toExponential().split("e");
  const e = Number(exp);
  if (e < -4 || e >= 16) return `${mantissa}e${e < 0 ? "-" : "+"}${String(Math.abs(e)).padStart(2, "0")}`;
  const t = String(x);
  return t.includes(".") ? t : `${t}.0`;
}
export function canonical(v) {
  if (v instanceof F64) return floatRepr(v.v);
  if (typeof v === "bigint") return String(v);
  if (typeof v === "boolean") return v ? "true" : "false";
  if (typeof v === "number") {
    if (!Number.isSafeInteger(v)) unsupported("non-integer or unsafe number in receipt");
    return String(v);
  }
  if (typeof v === "string") return quote(v);
  if (Array.isArray(v)) return "[" + v.map(canonical).join(",") + "]";
  if (isObj(v)) {
    return "{" + Object.keys(v).sort(cmpCodePoints).map((k) => quote(k) + ":" + canonical(v[k])).join(",") + "}";
  }
  return unsupported("null or unsupported value in receipt");
}
export async function sha256Hex(text) {
  const bytes = new TextEncoder().encode(text);
  const buf = await globalThis.crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(buf), (b) => b.toString(16).padStart(2, "0")).join("");
}
const digest = async (v) => sha256Hex(canonical(v));

// ---- validation -------------------------------------------------------------------------
// An integer of the given type, as a BigInt, or null if the value is not one.
function asInt(v, type) {
  if (typeof v !== "bigint" && !(typeof v === "number" && Number.isSafeInteger(v))) return null;
  const n = BigInt(v);
  const [low, high] = type === "i32" ? [I32_MIN, I32_MAX] : type === "u64" ? [U64_MIN, U64_MAX] : [I64_MIN, I64_MAX];
  return n < low || n > high ? null : n;
}
// Python accepts wide integer inputs for f64 after converting them to binary64. The browser
// deliberately reports these receipts as unsupported rather than misclassifying them as invalid.
function rejectWideF64(value) {
  const values = Array.isArray(value) ? value : [value];
  if (values.some((x) => typeof x === "bigint" &&
    (x > MAX_EXACT_F64_INTEGER || x < -MAX_EXACT_F64_INTEGER)))
    unsupported("integer outside the exactly representable f64 boundary in an f64 position");
}
function asF64(value) {
  rejectWideF64(value);
  // JSON integer -0 is parsed as an int 0 by Python; normalize it to +0.0.
  // Explicit floating-point -0.0 is wrapped in F64 and keeps its sign.
  const n = value instanceof F64 ? value.v :
    (typeof value === "bigint" ? Number(value) :
      (typeof value === "number" && Number.isSafeInteger(value) ? value + 0 : value));
  return typeof n === "number" && Number.isFinite(n) ? n : null;
}
// A finite f64 array as plain numbers, or null. Integers count only when exact.
function asArray(v) {
  if (!Array.isArray(v) || v.length > MAX_ARRAY) return null;
  rejectWideF64(v);
  const out = v.map((x) => (
    x instanceof F64 ? x.v :
      typeof x === "bigint" ? Number(x) :
        Number.isSafeInteger(x) ? x + 0 : NaN
  ));
  return out.every(Number.isFinite) ? out : null;
}
// The exactly rounded sum (Python's math.fsum): add as integers in units of 2^-1074, round once.
function exactUnits(values) {
  const view = new DataView(new ArrayBuffer(8));
  let total = 0n, magnitude = 0n;
  for (const x of values) {
    view.setFloat64(0, x);
    const bits = view.getBigUint64(0);
    const exp = (bits >> 52n) & 0x7ffn;
    const frac = bits & 0xfffffffffffffn;
    const units = exp === 0n ? frac : (frac | 0x10000000000000n) << (exp - 1n);
    total += bits >> 63n ? -units : units;
    magnitude += units;
  }
  return {total, magnitude};
}
function exactSum(values, checkMagnitude = true) {
  const {total, magnitude} = exactUnits(values);
  // For sum, retain the conservative magnitude guard.
  if (checkMagnitude && !Number.isFinite(fromUnits(magnitude)))
    unsupported("array magnitudes too large to replay");
  return total < 0n ? -fromUnits(-total) : fromUnits(total);
}
function fisherCombination(n, k) {
  if (k < 0n || k > n) return 0n;
  if (k > n - k) k = n - k;
  let value = 1n;
  for (let i = 1n; i <= k; i++) value = value * (n - k + i) / i;
  return value;
}
function ratioToF64(numerator, denominator) {
  if (numerator === 0n) return 0;
  if (numerator < 0n || denominator <= 0n || numerator > denominator)
    fail("Fisher exact probability ratio is outside [0, 1].");
  let exponent = numerator.toString(2).length - denominator.toString(2).length;
  if (exponent >= 0) {
    if (numerator < (denominator << BigInt(exponent))) exponent--;
  } else if ((numerator << BigInt(-exponent)) < denominator) exponent--;
  let significand, result;
  if (exponent < -1022) {
    significand = roundRatioToEven(numerator << 1074n, denominator);
    result = Number(significand) * Number.MIN_VALUE;
  } else {
    const shift = 52 - exponent;
    significand = shift >= 0
      ? roundRatioToEven(numerator << BigInt(shift), denominator)
      : roundRatioToEven(numerator, denominator << BigInt(-shift));
    result = Number(significand) * (2 ** (exponent - 52));
  }
  if (result === 0) fail("Exact Fisher p-value underflows to zero in binary64.");
  if (!Number.isFinite(result)) fail("Fisher exact p-value is not finite in binary64.");
  return result;
}

class SplitMix64 {
  constructor(seed) { this.state = BigInt.asUintN(64, typeof seed === "bigint" ? seed : BigInt(seed)); }
  nextU64() {
    this.state = BigInt.asUintN(64, this.state + 0x9E3779B97F4A7C15n);
    let z = this.state;
    z = BigInt.asUintN(64, (z ^ (z >> 30n)) * 0xBF58476D1CE4E5B9n);
    z = BigInt.asUintN(64, (z ^ (z >> 27n)) * 0x94D049BB133111EBn);
    return z ^ (z >> 31n);
  }
  below(n) {
    const nn = BigInt(n);
    const limit = (1n << 64n) - ((1n << 64n) % nn);
    while (true) { const x = this.nextU64(); if (x < limit) return Number(x % nn); }
  }
  shuffle(items) {
    for (let i = items.length - 1; i > 0; i--) {
      const j = this.below(i + 1);
      [items[i], items[j]] = [items[j], items[i]];
    }
  }
}

// Minimal floating decimal for chi-square p-value (mirrors Python Decimal, prec=120).
const _DP = 120;
const _DGUARD = 10;
function _dround(keep, restStr) {
  if (!restStr || /^0*$/.test(restStr)) return keep;
  const first = restStr.charCodeAt(0) - 48;
  let roundUp = false;
  if (first > 5) roundUp = true;
  else if (first < 5) roundUp = false;
  else {
    let allZero = true;
    for (let i = 1; i < restStr.length; i++) if (restStr[i] !== '0') { allZero = false; break; }
    roundUp = !allZero ? true : (keep % 2n !== 0n);
  }
  return roundUp ? keep + 1n : keep;
}
function _dn(m, e) { // normalize to ~DP+GUARD significant digits
  if (m === 0n) return {m: 0n, e: 0};
  let sign = m < 0n ? -1n : 1n;
  let a = sign < 0n ? -m : m;
  let s = a.toString();
  if (s.length > _DP + _DGUARD) {
    const cut = s.length - (_DP + _DGUARD);
    a = _dround(BigInt(s.slice(0, s.length - cut)), s.slice(s.length - cut));
    e += cut;
    s = a.toString();
    // rounding can add one digit
    if (s.length > _DP + _DGUARD) {
      a = _dround(BigInt(s.slice(0, s.length - 1)), s.slice(s.length - 1));
      e += 1;
      s = a.toString();
    }
  }
  // trim trailing zeros
  let tz = 0;
  while (tz < s.length - 1 && s[s.length - 1 - tz] === '0') tz++;
  if (tz > 0) { a = BigInt(s.slice(0, s.length - tz)); e += tz; }
  return {m: sign * a, e};
}
function _dFromInt(n) { return _dn(BigInt(n), 0); }
function _dFromStr(s) {
  s = String(s);
  let sign = 1n;
  if (s.startsWith("-")) { sign = -1n; s = s.slice(1); }
  if (s.startsWith("+")) s = s.slice(1);
  let exp10 = 0;
  const em = s.match(/[eE]([+-]?\d+)$/);
  if (em) { exp10 = parseInt(em[1], 10); s = s.slice(0, em.index); }
  let [ip, fp = ""] = s.split(".");
  fp = fp.replace(/_/g, "");
  ip = ip.replace(/_/g, "");
  const digits = ((ip === "" ? "0" : ip) + fp).replace(/^0+(?=\d)/, "") || "0";
  return _dn(sign * BigInt(digits), exp10 - fp.length);
}
function _dIsZero(x){ return x.m === 0n; }
function _dAbs(x){ return x.m < 0n ? {m: -x.m, e: x.e} : x; }
function _dNeg(x){ return {m: -x.m, e: x.e}; }
function _dCmp(a,b){
  if (a.m === 0n && b.m === 0n) return 0;
  if (a.m === 0n) return b.m < 0n ? 1 : -1;
  if (b.m === 0n) return a.m < 0n ? -1 : 1;
  if ((a.m < 0n) !== (b.m < 0n)) return a.m < 0n ? -1 : 1;
  // align by value: compare m * 10^e
  // use string length approximation
  const sa = (a.m < 0n ? -a.m : a.m).toString();
  const sb = (b.m < 0n ? -b.m : b.m).toString();
  const ea = sa.length + a.e;
  const eb = sb.length + b.e;
  if (ea !== eb) return (ea < eb ? -1 : 1) * (a.m < 0n ? -1 : 1);
  // same magnitude scale; align
  let ma = a.m, mb = b.m;
  if (a.e > b.e) ma = ma * (10n ** BigInt(a.e - b.e));
  else if (b.e > a.e) mb = mb * (10n ** BigInt(b.e - a.e));
  if (ma === mb) return 0;
  return ma < mb ? -1 : 1;
}
function _dLt(a,b){ return _dCmp(a,b) < 0; }
function _dLe(a,b){ return _dCmp(a,b) <= 0; }
function _dGt(a,b){ return _dCmp(a,b) > 0; }
function _dGe(a,b){ return _dCmp(a,b) >= 0; }
function _dEq(a,b){ return _dCmp(a,b) === 0; }
function _dAdd(a,b){
  if (a.m === 0n) return b;
  if (b.m === 0n) return a;
  let ma=a.m, ea=a.e, mb=b.m, eb=b.e;
  if (ea > eb) ma = ma * (10n ** BigInt(ea - eb)), ea = eb;
  else if (eb > ea) mb = mb * (10n ** BigInt(eb - ea)), eb = ea;
  return _dn(ma + mb, ea);
}
function _dSub(a,b){ return _dAdd(a, _dNeg(b)); }
function _dMul(a,b){
  if (a.m === 0n || b.m === 0n) return {m:0n,e:0};
  return _dn(a.m * b.m, a.e + b.e);
}
function _dDiv(a,b){
  if (b.m === 0n) throw new Error("div by zero");
  if (a.m === 0n) return {m:0n,e:0};
  // want (a.m/b.m) * 10^(a.e-b.e) with PREC sig figs
  const prec = _DP + _DGUARD;
  const sa = (a.m < 0n ? -a.m : a.m).toString().length;
  const sb = (b.m < 0n ? -b.m : b.m).toString().length;
  const shift = prec + sb - sa;
  let num = a.m;
  let den = b.m;
  let e = a.e - b.e - shift;
  if (shift >= 0) num = num * (10n ** BigInt(shift));
  else den = den * (10n ** BigInt(-shift));
  // round half even
  let q = num / den;
  const r = num % den;
  if (r !== 0n) {
    const abs2r = (r < 0n ? -r : r) * 2n;
    const absDen = den < 0n ? -den : den;
    if (abs2r > absDen) q += (num < 0n) !== (den < 0n) ? -1n : 1n;
    else if (abs2r === absDen && (q % 2n !== 0n)) q += (num < 0n) !== (den < 0n) ? -1n : 1n;
  }
  return _dn(q, e);
}
function _dPow2(k) {
  if (k >= 0n) return _dFromInt(1n << k);
  // 2^-k
  return _dDiv(_dFromInt(1n), _dFromInt(1n << (-k)));
}
function _dSqrt(a){
  if (a.m < 0n) throw new Error("sqrt negative");
  if (a.m === 0n) return {m:0n,e:0};
  // scale mantissa so exponent is even
  let m = a.m < 0n ? -a.m : a.m;
  let e = a.e;
  if (Math.abs(e % 2) === 1) { m = m * 10n; e -= 1; }
  // want sqrt(m) * 10^(e/2) with precision
  const prec = _DP + _DGUARD;
  const sLen = m.toString().length;
  const want = 2 * prec; // digits in m after scaling
  let shift = want - sLen;
  if (shift % 2 !== 0) shift += 1; // keep sqrt scale integer
  if (shift >= 0) m = m * (10n ** BigInt(shift));
  else m = m / (10n ** BigInt(-shift));
  // integer sqrt
  let n = m;
  let x = n;
  let y = (x + 1n) >> 1n;
  while (y < x) { x = y; y = (x + n / x) >> 1n; }
  // round half-even
  const rem = n - x*x;
  if (rem !== 0n) {
    const twoR = 2n*rem;
    const denom = 2n*x+1n;
    if (twoR > denom || (twoR === denom && (x % 2n !== 0n))) x = x + 1n;
  }
  const outE = (e / 2) - (shift / 2);
  return _dn(x, outE);
}
function _dToF64(a){
  if (a.m === 0n) return 0;
  const neg = a.m < 0n;
  const absM = neg ? -a.m : a.m;
  const s = absM.toString();
  const exp10 = s.length - 1 + a.e;
  const mant = s.slice(0, 25);
  const rest = s.slice(25);
  let m = BigInt(mant || "0");
  if (rest.length > 0) {
    const first = rest.charCodeAt(0) - 48;
    let roundUp = false;
    if (first > 5) roundUp = true;
    else if (first < 5) roundUp = false;
    else {
      let allZero = true;
      for (let i=1;i<rest.length;i++) if (rest[i] !== '0') { allZero = false; break; }
      roundUp = !allZero ? true : (m % 2n !== 0n);
    }
    if (roundUp) m += 1n;
  }
  const exp10b = exp10 - (m.toString().length - 1);
  const num = Number(m.toString() + "e" + String(exp10b));
  return neg ? -num : num;
}
const _D_ZERO = {m:0n,e:0};
const _D_ONE = _dFromInt(1n);
const _D_TWO = _dFromInt(2n);
const _D_PI_120 = _dFromStr("3.141592653589793238462643383279502884197169399375105820974944592307816406286208998628034825342117067982148086513282306647");

function _decimalExpNeg(x) {
  if (_dIsZero(x)) return _D_ONE;
  let k = 0;
  let y = x;
  while (_dGt(y, _D_ONE)) { y = _dDiv(y, _D_TWO); k += 1; }
  const t = _dDiv(_dNeg(x), _dPow2(BigInt(k))); // -x/2^k
  let term = _D_ONE;
  let total = _D_ONE;
  let n = 1n;
  while (true) {
    term = _dDiv(_dMul(term, t), _dFromInt(n));
    const newTotal = _dAdd(total, term);
    if (_dEq(newTotal, total)) break;
    total = newTotal;
    n += 1n;
    if (n > 5000n) break;
  }
  for (let i = 0; i < k; i++) total = _dMul(total, total);
  return total;
}

function _regularizedGammaQHalf(x) {
  if (_dIsZero(x)) return _D_ONE;
  const a = _dFromStr("0.5");
  const sqrtPi = _dSqrt(_D_PI_120);
  const expNegX = _decimalExpNeg(x);
  const sqrtX = _dSqrt(x);
  const factor = _dDiv(_dMul(expNegX, sqrtX), sqrtPi);
  if (_dIsZero(factor)) return _D_ZERO;
  if (_dLt(x, _dAdd(a, _D_ONE))) {
    // series for P(a,x), then Q = 1-P
    let ap = a;
    let term = _dDiv(_D_ONE, ap);
    let total = term;
    let n = 1n;
    while (true) {
      ap = _dAdd(ap, _D_ONE);
      term = _dDiv(_dMul(term, x), ap);
      const newTotal = _dAdd(total, term);
      if (_dEq(newTotal, total)) break;
      total = newTotal;
      n += 1n;
      if (n > 10000n) break;
    }
    const pLower = _dMul(factor, total);
    let q = _dSub(_D_ONE, pLower);
    if (_dLt(q, _D_ZERO)) q = _D_ZERO;
    if (_dGt(q, _D_ONE)) q = _D_ONE;
    return q;
  }
  // Modified Lentz continued fraction for Q(a,x)
  let b = _dAdd(_dSub(x, a), _D_ONE); // x + 0.5
  const tiny = _dFromStr("1e-60");
  let c = _dFromStr("1e60");
  let d = _dDiv(_D_ONE, b);
  let h = d;
  let i = 1n;
  while (true) {
    const an = _dMul(_dNeg(_dFromInt(i)), _dSub(_dFromInt(i), a));
    b = _dAdd(b, _D_TWO);
    d = _dAdd(_dMul(an, d), b);
    if (_dLt(_dAbs(d), tiny)) d = tiny;
    c = _dAdd(b, _dDiv(an, c));
    if (_dLt(_dAbs(c), tiny)) c = tiny;
    d = _dDiv(_D_ONE, d);
    const delta = _dMul(d, c);
    h = _dMul(h, delta);
    const eps = _dFromStr("1e-" + String(_DP - 10));
    if (_dLe(_dAbs(_dSub(delta, _D_ONE)), eps)) break;
    i += 1n;
    if (i > 20000n) break;
  }
  let q = _dMul(factor, h);
  if (_dLt(q, _D_ZERO)) q = _D_ZERO;
  if (_dGt(q, _D_ONE)) q = _D_ONE;
  return q;
}

function chiSquare2x2(values, id) {
  const [a,b,c,d] = values.map((v) => BigInt(v));
  for (const [name, value] of [["a",a],["b",b],["c",c],["d",d]]) {
    if (value < 0n || value > I32_MAX) fail(`Node ${id}: ${name} must be a non-negative i32 count.`);
  }
  const row1 = a+b, row2 = c+d, col1 = a+c, col2 = b+d;
  const n = row1 + row2;
  if (row1 === 0n || row2 === 0n || col1 === 0n || col2 === 0n)
    fail(`Node ${id}: every row and column total must be non-zero.`);
  const denom = row1 * row2 * col1 * col2;
  const diff = a*d - b*c;
  const numer = n * diff * diff;
  if (numer === 0n) return 1.0;
  // x = chi2/2 = numer/(2*denom) as exact decimal rational
  const x = _dDiv(_dFromInt(numer), _dFromInt(2n * denom));
  const q = _regularizedGammaQHalf(x);
  const result = _dToF64(q);
  if (result === 0.0) fail(`Node ${id}: chi-square p-value underflows to 0.0 in binary64 (Decimal reference nonzero); result is not representable without underflow.`);
  if (!Number.isFinite(result)) fail(`Node ${id}: floating-point result is not finite (overflow or invalid operation).`);
  return result;
}

function pAdjustBonferroni(values, id) {
  const p = values[0];
  if (!Array.isArray(p) || p.length < 1) fail(`Node ${id}: p-value adjustment needs at least 1 element.`);
  const m = p.length;
  return p.map((v, i) => {
    if (!Number.isFinite(v)) fail(`Node ${id}[${i}]: floating-point result is not finite (overflow or invalid operation).`);
    if (v < 0 || v > 1) fail(`Node ${id}: p-value at index ${i} is ${v}; p-values must lie in [0, 1].`);
    const out = Math.min(1.0, v * m);
    if (!Number.isFinite(out)) fail(`Node ${id}: floating-point result is not finite (overflow or invalid operation).`);
    return out;
  });
}

function pAdjustBh(values, id) {
  const p = values[0];
  if (!Array.isArray(p) || p.length < 1) fail(`Node ${id}: p-value adjustment needs at least 1 element.`);
  const m = p.length;
  for (let i = 0; i < m; i++) {
    const x = p[i];
    if (!Number.isFinite(x)) fail(`Node ${id}[${i}]: floating-point result is not finite (overflow or invalid operation).`);
    if (x < 0 || x > 1) fail(`Node ${id}: p-value at index ${i} is ${x}; p-values must lie in [0, 1].`);
  }
  const order = Array.from({length: m}, (_, i) => i).sort((i, j) => (p[i] - p[j]) || (i - j));
  const adjusted = new Array(m).fill(0);
  let running = 1.0;
  for (let rank = m; rank >= 1; rank--) {
    const i = order[rank - 1];
    running = Math.min(running, p[i] * m / rank);
    adjusted[i] = Math.max(running, p[i]); // guard: (p*m)/rank can round 1 ulp below p when rank == m
  }
  return adjusted.map((v) => { if (!Number.isFinite(v)) fail(`Node ${id}: floating-point result is not finite (overflow or invalid operation).`); return v; });
}

function confirmBh(values, id) {
  const [pd, ed, ph, eh, alpha] = values;
  const k = pd.length;
  if (!(k === ed.length && k === ph.length && k === eh.length))
    fail(`Node ${id}: the four arrays must have equal length.`);
  if (k < 1) fail(`Node ${id}: the family needs at least 1 element.`);
  if (!(alpha > 0 && alpha < 1)) fail(`Node ${id}: alpha must be in (0, 1), got ${alpha}.`);
  for (const [name, arr] of [["p_discovery", pd], ["p_holdout", ph]]) {
    for (let i = 0; i < arr.length; i++) {
      const v = arr[i];
      if (!Number.isFinite(v)) fail(`Node ${id}.${name}[${i}]: floating-point result is not finite (overflow or invalid operation).`);
      if (v < 0 || v > 1) fail(`Node ${id}: ${name} values must lie in [0, 1].`);
    }
  }
  for (let i = 0; i < k; i++) {
    if (!Number.isFinite(ed[i])) fail(`Node ${id}.ed[${i}]: floating-point result is not finite (overflow or invalid operation).`);
    if (!Number.isFinite(eh[i])) fail(`Node ${id}.eh[${i}]: floating-point result is not finite (overflow or invalid operation).`);
  }
  const q = pAdjustBh([pd], id);
  const chosen = [];
  for (let i = 0; i < k; i++) if (q[i] <= alpha) chosen.push(i);
  const m = chosen.length;
  const flags = new Array(k).fill(0.0);
  for (const i of chosen) {
    const sameSign = (ed[i] > 0 && eh[i] > 0) || (ed[i] < 0 && eh[i] < 0);
    if (sameSign && ph[i] * m <= alpha) flags[i] = 1.0;
  }
  return flags;
}

function splitPart(values, holdout, id) {
  const [x, percentBig, seed] = values;
  const percent = Number(percentBig);
  if (!Number.isInteger(percent) || percent < 1 || percent > 99)
    fail(`Node ${id}: holdout_percent must be between 1 and 99, got ${percent}.`);
  const n = x.length;
  const h = Math.floor(n * percent / 100);
  if (h < 1 || (n - h) < 1)
    fail(`Node ${id}: cannot split ${n} element(s) at ${percent}% into two non-empty parts.`);
  const order = Array.from({length: n}, (_, i) => i);
  new SplitMix64(seed).shuffle(order);
  const chosen = new Set(order.slice(0, h));
  const out = [];
  for (let i = 0; i < n; i++) if (chosen.has(i) === holdout) { const v = x[i]; if (!Number.isFinite(v)) fail(`Node ${id}: floating-point result is not finite (overflow or invalid operation).`); out.push(v); }
  return out;
}

function fisherExact2x2(values, id) {
  const [a, b, c, d] = values;
  for (const [name, value] of [["a", a], ["b", b], ["c", c], ["d", d]]) {
    if (value < 0n || value > I32_MAX) fail(`Node ${id}: ${name} must be a non-negative i32 count.`);
  }
  const row1 = a + b, row2 = c + d, col1 = a + c, n = row1 + row2;
  if (row1 === 0n || row2 === 0n || col1 === 0n || b + d === 0n)
    fail(`Node ${id}: every row and column total must be non-zero.`);
  const lo = col1 > row2 ? col1 - row2 : 0n;
  const hi = row1 < col1 ? row1 : col1;
  const combinations = hi - lo + 1n;
  const chooseWork = col1 < n - col1 ? col1 : n - col1;
  if (combinations * chooseWork > 2000000n)
    unsupported("Fisher exact table exceeds the browser enumeration-work limit.");
  const denominator = fisherCombination(n, col1);
  const probabilityNumerator = (x) => fisherCombination(row1, x) * fisherCombination(row2, col1 - x);
  const observed = probabilityNumerator(a);
  let numerator = 0n;
  for (let x = lo; x <= hi; x++) {
    const p = probabilityNumerator(x);
    if (p <= observed) numerator += p;
  }
  return ratioToF64(numerator, denominator);
}
// Exact rational value of a finite binary64, used to compare exact Fisher p-values
// against alpha without rounding the probability or alpha to binary64.
function f64ExactRatio(value) {
  const view = new DataView(new ArrayBuffer(8));
  view.setFloat64(0, value);
  const bits = view.getBigUint64(0);
  const negative = (bits >> 63n) !== 0n;
  const exponent = Number((bits >> 52n) & 0x7ffn);
  const fraction = bits & 0xfffffffffffffn;
  if (exponent === 0 && fraction === 0n) return {numerator: 0n, denominator: 1n};
  let significand, scale;
  if (exponent === 0) {
    significand = fraction;
    scale = -1074;
  } else {
    significand = fraction | 0x10000000000000n;
    scale = exponent - 1075;
  }
  if (negative) significand = -significand;
  if (scale >= 0) return {numerator: significand << BigInt(scale), denominator: 1n};
  return {numerator: significand, denominator: 1n << BigInt(-scale)};
}
// Exact Fisher probability-ordering p-value as an unreduced rational number.
function fisherExactRatio(a, b, c, d, id) {
  for (const [name, value] of [["a", a], ["b", b], ["c", c], ["d", d]]) {
    if (value < 0n || value > I32_MAX) fail(`Node ${id}: ${name} must be a non-negative i32 count.`);
  }
  const row1 = a + b, row2 = c + d, col1 = a + c, col2 = b + d, n = row1 + row2;
  if (row1 === 0n || row2 === 0n || col1 === 0n || col2 === 0n)
    fail(`Node ${id}: every row and column total must be non-zero.`);
  if (n > 10000n)
    fail(`Node ${id}: total count ${n} exceeds the 10000-cell limit for exact 2x2 tests.`);
  const lo = col1 > row2 ? col1 - row2 : 0n;
  const hi = row1 < col1 ? row1 : col1;
  const denominator = fisherCombination(n, col1);
  const probabilityNumerator = (x) => fisherCombination(row1, x) * fisherCombination(row2, col1 - x);
  const observed = probabilityNumerator(a);
  let numerator = 0n;
  for (let x = lo; x <= hi; x++) {
    const p = probabilityNumerator(x);
    if (p <= observed) numerator += p;
  }
  return {numerator, denominator};
}
function checkPowerInputs(control, treatment, sampleSize, simulations, seed, alpha, id, workMultiplier) {
  for (const [name, value] of [["control_probability", control], ["treatment_probability", treatment]]) {
    if (!Number.isFinite(value) || value < 0 || value > 1)
      fail(`Node ${id}: ${name} must be a finite number in [0, 1].`);
  }
  if (seed < I32_MIN || seed > I32_MAX)
    fail(`Node ${id}: seed must be a signed i32.`);
  if (sampleSize < 2n || sampleSize > 1000n)
    fail(`Node ${id}: sample_size must be an integer in [2, 1000].`);
  if (simulations < 1n || simulations > BigInt(MAX_PERMUTATIONS))
    fail(`Node ${id}: simulations must be between 1 and ${MAX_PERMUTATIONS}.`);
  if (!Number.isFinite(alpha) || !(alpha > 0 && alpha < 1))
    fail(`Node ${id}: alpha must be finite and strictly between 0 and 1.`);
  const n = Number(sampleSize), count = Number(simulations);
  const work = workMultiplier * count * n * 3;
  if (work > MAX_PERMUTATION_WORK)
    fail(`Node ${id}: power simulation work ${work} exceeds the limit of ${MAX_PERMUTATION_WORK}.`);
  if (work > MAX_POWER_REPLAY_WORK)
    unsupported(`Node ${id}: power simulation work ${work} exceeds the browser replay limit of ${MAX_POWER_REPLAY_WORK}.`);
  return {n, count};
}
const TIE_RTOL = 1e-12;
function atLeastAsExtreme(candidate, observed) {
  return Math.abs(candidate) >= Math.abs(observed) * (1.0 - TIE_RTOL);
}
function checkResampling(b, n, id) {
  if (typeof b !== "bigint" || b < 1n || b > BigInt(MAX_PERMUTATIONS))
    fail(`Node ${id}: permutations must be between 1 and ${MAX_PERMUTATIONS}, got ${b}.`);
  const B = Number(b);
  if (B * n > MAX_PERMUTATION_WORK)
    fail(`Node ${id}: permutations x length = ${B * n} exceeds the work limit of ${MAX_PERMUTATION_WORK}.`);
  return B;
}
function meanDiff(pooled, nx, id) {
  const mx = stableMean(pooled.slice(0, nx));
  const my = stableMean(pooled.slice(nx));
  const out = mx - my;
  if (!Number.isFinite(out)) fail(`Node ${id}: floating-point result is not finite (overflow or invalid operation).`);
  return out;
}
function permutationCorr(values, id) {
  const [x, y, b, seed] = values;
  const {xc, yc, den} = corrSetup(x, y, id);
  const B = checkResampling(b, x.length, id);
  const observed = corrValue(xc, yc, den);
  const rng = new SplitMix64(seed);
  const order = Array.from({length: y.length}, (_, i) => i);
  let count = 0;
  for (let i = 0; i < B; i++) {
    rng.shuffle(order);
    const yPerm = order.map((j) => yc[j]);
    if (atLeastAsExtreme(corrValue(xc, yPerm, den), observed)) count++;
  }
  return (1 + count) / (B + 1);
}
function permutationMeanDiff(values, id) {
  const [x, y, b, seed] = values;
  if (x.length < 2) fail(`Node ${id}: mean-difference test (first sample) needs at least 2 elements, got ${x.length}.`);
  if (y.length < 2) fail(`Node ${id}: mean-difference test (second sample) needs at least 2 elements, got ${y.length}.`);
  const pooled = x.concat(y);
  const B = checkResampling(b, pooled.length, id);
  const observed = meanDiff(pooled, x.length, id);
  const rng = new SplitMix64(seed);
  let count = 0;
  for (let i = 0; i < B; i++) {
    rng.shuffle(pooled);
    if (atLeastAsExtreme(meanDiff(pooled, x.length, id), observed)) count++;
  }
  return (1 + count) / (B + 1);
}
function permutationSpearman(values, id) {
  const [x, y, b, seed] = values;
  if (x.length !== y.length) fail(`Node ${id}: arrays must have equal length (${x.length} vs ${y.length}).`);
  return permutationCorr([rankAverage(x, id), rankAverage(y, id), b, seed], id);
}
function percentileInterval(values, b, alpha) {
  values.sort((a, b2) => (a < b2 ? -1 : a > b2 ? 1 : 0));
  const k = Math.floor((alpha / 2) * b);
  return [values[k], values[b - 1 - k]];
}
function bootstrapCiMean(values, id) {
  const [x, b, seed, alpha] = values;
  if (x.length < 2) fail(`Node ${id}: bootstrap needs at least 2 elements, got ${x.length}.`);
  if (!(alpha > 0 && alpha < 1)) fail(`Node ${id}: alpha must be strictly between 0 and 1, got ${alpha}.`);
  const B = checkResampling(b, x.length, id);
  const rng = new SplitMix64(seed);
  const n = x.length;
  const means = [];
  for (let i = 0; i < B; i++) {
    const sample = new Array(n);
    for (let j = 0; j < n; j++) sample[j] = x[rng.below(n)];
    means.push(stableMean(sample));
  }
  return percentileInterval(means, B, alpha);
}
function bootstrapCiCorr(values, id) {
  const [x, y, b, seed, alpha] = values;
  corrSetup(x, y, id);
  if (!(alpha > 0 && alpha < 1)) fail(`Node ${id}: alpha must be strictly between 0 and 1, got ${alpha}.`);
  const B = checkResampling(b, x.length, id);
  const rng = new SplitMix64(seed);
  const n = x.length;
  const out = [];
  for (let i = 0; i < B; i++) {
    const xs = new Array(n);
    const ys = new Array(n);
    for (let j = 0; j < n; j++) { const idx = rng.below(n); xs[j] = x[idx]; ys[j] = y[idx]; }
    out.push(corrPearson(xs, ys, id));
  }
  return percentileInterval(out, B, alpha);
}
function bootstrapCiMeanDiff(values, id) {
  const [x, y, b, seed, alpha] = values;
  if (x.length < 2) fail(`Node ${id}: bootstrap (first sample) needs at least 2 elements, got ${x.length}.`);
  if (y.length < 2) fail(`Node ${id}: bootstrap (second sample) needs at least 2 elements, got ${y.length}.`);
  if (!(alpha > 0 && alpha < 1)) fail(`Node ${id}: alpha must be strictly between 0 and 1, got ${alpha}.`);
  const B = checkResampling(b, x.length + y.length, id);
  const rng = new SplitMix64(seed);
  const nx = x.length, ny = y.length;
  const out = [];
  for (let i = 0; i < B; i++) {
    const sx = new Array(nx);
    const sy = new Array(ny);
    for (let j = 0; j < nx; j++) sx[j] = x[rng.below(nx)];
    for (let j = 0; j < ny; j++) sy[j] = y[rng.below(ny)];
    const diff = stableMean(sx) - stableMean(sy);
    if (!Number.isFinite(diff)) fail(`Node ${id}: floating-point result is not finite (overflow or invalid operation).`);
    out.push(diff);
  }
  return percentileInterval(out, B, alpha);
}
function medianMidpoint(a, b) {
  if (a === 0.0 && b === 0.0) {
    if (Object.is(a, -0) && Object.is(b, -0)) return -0.0;
    return 0.0;
  }
  if (a === b) return a;
  if ((a < 0) !== (b < 0)) return (a + b) / 2.0;
  return a + (b - a) / 2.0;
}
function bootstrapCiMedian(values, id) {
  const [x, b, seed, alpha] = values;
  if (x.length < 1) fail(`Node ${id}: bootstrap median needs at least 1 element, got ${x.length}.`);
  if (!(alpha > 0 && alpha < 1)) fail(`Node ${id}: alpha must be strictly between 0 and 1, got ${alpha}.`);
  const B = checkResampling(b, x.length, id);
  const rng = new SplitMix64(seed);
  const n = x.length;
  const out = [];
  for (let i = 0; i < B; i++) {
    const sample = new Array(n);
    for (let j = 0; j < n; j++) sample[j] = x[rng.below(n)];
    sample.sort((a, b2) => (a < b2 ? -1 : a > b2 ? 1 : 0));
    const mid = Math.floor(n / 2);
    if (n % 2 === 1) out.push(sample[mid]);
    else {
      const v = medianMidpoint(sample[mid - 1], sample[mid]);
      if (!Number.isFinite(v)) fail(`Node ${id}: floating-point result is not finite (overflow or invalid operation).`);
      out.push(v);
    }
  }
  return percentileInterval(out, B, alpha);
}
function scanCorrP(values, id) {
  const [target, matrix, k, b, seed] = values;
  const cols = scanColumns(target, matrix, k, id);
  const B = checkResampling(b, target.length, id);
  const work = cols.length * B * target.length;
  if (work > MAX_PERMUTATION_WORK)
    fail(`Node ${id}: columns x permutations x length = ${work} exceeds the work limit of ${MAX_PERMUTATION_WORK}.`);
  return cols.map((col, j) => permutationCorr([col, target, b, BigInt(seed) + BigInt(j)], id));
}
function scanSpearmanP(values, id) {
  const [target, matrix, k, b, seed] = values;
  const cols = scanColumns(target, matrix, k, id);
  const B = checkResampling(b, target.length, id);
  const work = cols.length * B * target.length;
  if (work > MAX_PERMUTATION_WORK)
    fail(`Node ${id}: columns x permutations x length = ${work} exceeds the work limit of ${MAX_PERMUTATION_WORK}.`);
  const ry = rankAverage(target, id);
  return cols.map((col, j) => permutationCorr([rankAverage(col, id), ry, b, BigInt(seed) + BigInt(j)], id));
}
function powerSimulation(control, treatment, n, simulations, seed, alphaExact, id) {
  // Python uses int(p * 2**53); both language runtimes round that multiplication to binary64.
  const controlCut = BigInt(Math.trunc(control * 2 ** 53));
  const treatmentCut = BigInt(Math.trunc(treatment * 2 ** 53));
  const rng = new SplitMix64(seed);
  let rejected = 0;
  for (let simulation = 0; simulation < simulations; simulation++) {
    let controlSuccess = 0, treatmentSuccess = 0;
    for (let i = 0; i < n; i++) {
      if ((rng.nextU64() >> 11n) < controlCut) controlSuccess++;
    }
    for (let i = 0; i < n; i++) {
      if ((rng.nextU64() >> 11n) < treatmentCut) treatmentSuccess++;
    }
    const treatmentFailure = n - treatmentSuccess, controlFailure = n - controlSuccess;
    if (treatmentSuccess + controlSuccess === 0 || treatmentFailure + controlFailure === 0)
      continue; // degenerate margins have p = 1, which is never <= alpha in (0, 1)
    const p = fisherExactRatio(BigInt(treatmentSuccess), BigInt(treatmentFailure),
                               BigInt(controlSuccess), BigInt(controlFailure), id);
    if (p.numerator * alphaExact.denominator <= alphaExact.numerator * p.denominator)
      rejected++;
  }
  return rejected / simulations;
}
function powerTwoProportion(values, id) {
  const [control, treatment, sampleSize, simulations, seed, alpha] = values;
  const {n, count} = checkPowerInputs(control, treatment, sampleSize, simulations, seed, alpha, id, 1);
  return powerSimulation(control, treatment, n, count, seed, f64ExactRatio(alpha), id);
}
function mdeTwoProportion(values, id) {
  const [control, targetPower, sampleSize, simulations, seed, alpha] = values;
  if (!Number.isFinite(control) || !(control >= 0 && control < 1))
    fail(`Node ${id}: control_probability must be finite and in [0, 1).`);
  if (!Number.isFinite(targetPower) || !(targetPower > 0 && targetPower < 1))
    fail(`Node ${id}: target_power must be finite and strictly between 0 and 1.`);
  const {n, count} = checkPowerInputs(control, control, sampleSize, simulations, seed, alpha, id, 25);
  const alphaExact = f64ExactRatio(alpha);
  const powerAt = (treatment) => {
    if (!Number.isFinite(treatment) || treatment < 0 || treatment > 1)
      fail(`Node ${id}: treatment_probability must be a finite number in [0, 1].`);
    return powerSimulation(control, treatment, n, count, seed, alphaExact, id);
  };
  let low = 0.0, high = 1.0 - control;
  if (powerAt(1.0) < targetPower)
    fail(`Node ${id}: target power is not reached even at treatment probability 1.`);
  for (let step = 0; step < 24; step++) {
    const middle = (low + high) / 2.0;
    if (powerAt(control + middle) >= targetPower) high = middle;
    else low = middle;
  }
  return high;
}
function roundRatioToEven(numerator, denominator) {
  let quotient = numerator / denominator;
  const remainder = numerator % denominator;
  const twiceRemainder = remainder * 2n;
  if (twiceRemainder > denominator ||
      (twiceRemainder === denominator && (quotient & 1n) === 1n)) quotient++;
  return quotient;
}
// Convert numerator / denominator * 2**-1074 directly to binary64 with one rounding.
function fromRatioUnits(numerator, denominator) {
  if (numerator === 0n) return 0;
  const negative = numerator < 0n;
  const n = negative ? -numerator : numerator;
  let exponent = n.toString(2).length - denominator.toString(2).length;
  if (exponent >= 0) {
    if (n < (denominator << BigInt(exponent))) exponent--;
  } else if ((n << BigInt(-exponent)) < denominator) {
    exponent--;
  }
  let result;
  if (exponent < 52) {
    // Subnormal results are integer multiples of 2**-1074.
    result = Number(roundRatioToEven(n, denominator)) * Number.MIN_VALUE;
  } else {
    const shift = exponent - 52;
    const significand = roundRatioToEven(n, denominator << BigInt(shift));
    result = Number(significand) * (2 ** (shift - 1074));
  }
  return negative ? -result : result;
}
// Match Python's math.fsum partials algorithm when deciding whether the ordinary sum overflows.
function fsumWouldOverflow(values) {
  const partials = [];
  for (const input of values) {
    let x = input, j = 0;
    for (let i = 0; i < partials.length; i++) {
      let y = partials[i];
      if (Math.abs(x) < Math.abs(y)) [x, y] = [y, x];
      const hi = x + y;
      if (!Number.isFinite(hi)) return true;
      const yr = hi - x;
      const lo = y - yr;
      if (lo !== 0) partials[j++] = lo;
      x = hi;
    }
    partials.length = j + 1;
    partials[j] = x;
  }
  let hi = 0;
  for (let i = partials.length - 1; i >= 0; i--) {
    const x = partials[i], y = hi + x;
    if (!Number.isFinite(y)) return true;
    const yr = y - hi, lo = x - yr;
    hi = y;
    if (lo !== 0) {
      if (i > 0 && ((lo < 0 && partials[i - 1] < 0) || (lo > 0 && partials[i - 1] > 0))) {
        const correction = lo * 2, corrected = hi + correction;
        if (correction === corrected - hi) hi = corrected;
      }
      break;
    }
  }
  return !Number.isFinite(hi);
}
function stableMean(values) {
  const {total} = exactUnits(values);
  if (!fsumWouldOverflow(values)) {
    const roundedSum = total < 0n ? -fromUnits(-total) : fromUnits(total);
    if (Number.isFinite(roundedSum)) return roundedSum / values.length;
  }
  return fromRatioUnits(total, BigInt(values.length));
}

const MIN_NORMAL = 2 ** -1022; // sys.float_info.min
function fsum(values) {
  return exactSum(values, false);
}
function rankAverage(values, id) {
  if (values.length < 1) fail(`Node ${id}: rank needs at least 1 element.`);
  const order = values.map((_, i) => i).sort((a, b) => {
    const va = values[a], vb = values[b];
    if (va < vb) return -1;
    if (va > vb) return 1;
    return a - b;
  });
  const ranks = new Array(values.length).fill(0);
  let i = 0;
  while (i < order.length) {
    let j = i;
    while (j + 1 < order.length && values[order[j + 1]] === values[order[i]]) j++;
    // Mean of 1-based ranks i+1 .. j+1 is (i+j)/2 + 1, exact in binary64.
    const meanRank = (i + j) / 2 + 1;
    for (let t = i; t <= j; t++) ranks[order[t]] = meanRank;
    i = j + 1;
  }
  return ranks;
}
function corrSetup(x, y, id) {
  if (x.length !== y.length)
    fail(`Node ${id}: arrays must have equal length (${x.length} vs ${y.length}).`);
  if (x.length < 3) fail(`Node ${id}: correlation needs at least 3 elements, got ${x.length}.`);
  // Preserve the original arithmetic and rounding whenever every centered intermediate is safe.
  try {
    const mx = fsum(x) / x.length;
    const my = fsum(y) / y.length;
    const xc = x.map((a) => a - mx);
    const yc = y.map((b) => b - my);
    const ssx = fsum(xc.map((a) => a * a));
    const ssy = fsum(yc.map((b) => b * b));
    const product = ssx * ssy;
    if (ssx >= MIN_NORMAL && ssy >= MIN_NORMAL &&
        Number.isFinite(ssx) && Number.isFinite(ssy) &&
        product >= MIN_NORMAL && Number.isFinite(product)) {
      const den = Math.sqrt(product);
      const cross = fsum(xc.map((a, i) => a * yc[i]));
      if (den > 0 && Number.isFinite(den) && Number.isFinite(cross)) {
        return {xc, yc, den};
      }
    }
  } catch (_) {
    // Retry after scaling.
  }
  // Correlation is invariant under positive scaling of either input.
  if (!x.every(Number.isFinite) || !y.every(Number.isFinite))
    fail(`Node ${id}: correlation requires finite input values.`);
  let scaleX = 0, scaleY = 0;
  for (const v of x) { const a = Math.abs(v); if (a > scaleX) scaleX = a; }
  for (const v of y) { const a = Math.abs(v); if (a > scaleY) scaleY = a; }
  if (scaleX === 0 || scaleY === 0)
    fail(`Node ${id}: correlation is undefined for a constant array (zero variance).`);
  const scaledX = x.map((v) => v / scaleX);
  const scaledY = y.map((v) => v / scaleY);
  const meanX = fsum(scaledX) / scaledX.length;
  const meanY = fsum(scaledY) / scaledY.length;
  const xc = scaledX.map((v) => v - meanX);
  const yc = scaledY.map((v) => v - meanY);
  const ssx = fsum(xc.map((a) => a * a));
  const ssy = fsum(yc.map((b) => b * b));
  if (ssx === 0 || ssy === 0)
    fail(`Node ${id}: correlation is undefined for a constant array (zero variance).`);
  const den = Math.sqrt(ssx * ssy);
  if (!(den > 0) || !Number.isFinite(den))
    fail(`Node ${id}: scaled correlation denominator is not finite and positive.`);
  return {xc, yc, den};
}
function corrValue(xc, yc, den) {
  const r = fsum(xc.map((a, i) => a * yc[i])) / den;
  return Math.max(-1, Math.min(1, r));
}
function corrPearson(x, y, id) {
  const {xc, yc, den} = corrSetup(x, y, id);
  return corrValue(xc, yc, den);
}
function corrSpearman(x, y, id) {
  if (x.length !== y.length)
    fail(`Node ${id}: arrays must have equal length (${x.length} vs ${y.length}).`);
  return corrPearson(rankAverage(x, id), rankAverage(y, id), id);
}
function scanColumns(target, matrix, k, id) {
  const n = target.length;
  if (!(k >= 1n)) fail(`Node ${id}: columns must be at least 1, got ${k}.`);
  const columns = Number(k);
  if (!Number.isSafeInteger(columns) || BigInt(columns) !== k)
    fail(`Node ${id}: columns must be at least 1, got ${k}.`);
  if (n < 3)
    fail(`Node ${id}: correlation scan needs at least 3 target rows, got ${n}.`);
  if (matrix.length !== n * columns)
    fail(`Node ${id}: matrix has ${matrix.length} element(s); expected rows x columns = ${n} x ${columns}.`);
  const out = [];
  for (let j = 0; j < columns; j++) {
    const col = new Array(n);
    for (let i = 0; i < n; i++) col[i] = matrix[i * columns + j];
    out.push(col);
  }
  return out;
}
function scanCorrR(values, id) {
  const [target, matrix, k] = values;
  return scanColumns(target, matrix, k, id).map((col) => corrPearson(col, target, id));
}
function scanSpearmanR(values, id) {
  const [target, matrix, k] = values;
  return scanColumns(target, matrix, k, id).map((col) => corrSpearman(col, target, id));
}

function varSample(values, id) {
  if (values.length < 2) fail(`Node ${id}: sample variance needs at least 2 elements, got ${values.length}.`);
  try {
    const mean = fsum(values) / values.length;
    const diffs = values.map((v) => v - mean);
    const ss = fsum(diffs.map((v) => v * v));
    if (ss >= MIN_NORMAL && Number.isFinite(ss)) return ss / (values.length - 1);
    if (ss === 0) return 0.0;
  } catch (_) {
    // retry after scaling
  }
  if (!values.every(Number.isFinite)) fail(`Node ${id}: variance requires finite input values.`);
  let scale = 0;
  for (const v of values) { const a = Math.abs(v); if (a > scale) scale = a; }
  if (scale === 0) return 0.0;
  const scaled = values.map((v) => v / scale);
  const mean = fsum(scaled) / scaled.length;
  const ss = fsum(scaled.map((v) => { const d = v - mean; return d * d; }));
  const scaledVar = ss / (values.length - 1);
  const out = (scale * scale) * scaledVar;
  if (!Number.isFinite(out)) fail(`Node ${id}: floating-point result is not finite (overflow or invalid operation).`);
  return out;
}
function stdSample(values, id) {
  if (values.length < 2) fail(`Node ${id}: sample standard deviation needs at least 2 elements, got ${values.length}.`);
  try {
    const v = varSample(values, id);
    if (v >= MIN_NORMAL && Number.isFinite(v)) return Math.sqrt(v);
    if (v === 0) return 0.0;
  } catch (_) {}
  if (!values.every(Number.isFinite)) fail(`Node ${id}: standard deviation requires finite input values.`);
  let scale = 0;
  for (const v of values) { const a = Math.abs(v); if (a > scale) scale = a; }
  if (scale === 0) return 0.0;
  const scaled = values.map((v) => v / scale);
  const mean = fsum(scaled) / scaled.length;
  const ss = fsum(scaled.map((v) => { const d = v - mean; return d * d; }));
  const scaledVar = ss / (values.length - 1);
  const out = scale * Math.sqrt(scaledVar);
  if (!Number.isFinite(out)) fail(`Node ${id}: floating-point result is not finite (overflow or invalid operation).`);
  return out;
}
function cohensD(x, y, id) {
  if (x.length < 2 || y.length < 2) fail(`Node ${id}: Cohen's d needs at least 2 values in each array.`);
  const nx = x.length, ny = y.length;
  try {
    const mx = fsum(x) / nx;
    const my = fsum(y) / ny;
    const ssx = fsum(x.map((v) => { const d = v - mx; return d * d; }));
    const ssy = fsum(y.map((v) => { const d = v - my; return d * d; }));
    const pooled = ssx + ssy;
    if (pooled >= MIN_NORMAL && Number.isFinite(pooled) && Number.isFinite(ssx) && Number.isFinite(ssy)) {
      const denom = Math.sqrt(pooled / (nx + ny - 2));
      const out = (mx - my) / denom;
      if (Number.isFinite(out) && denom !== 0) return out;
    }
  } catch (_) {}
  if (!x.every(Number.isFinite) || !y.every(Number.isFinite)) fail(`Node ${id}: Cohen's d requires finite input values.`);
  let scale = 0;
  for (const v of x) { const a = Math.abs(v); if (a > scale) scale = a; }
  for (const v of y) { const a = Math.abs(v); if (a > scale) scale = a; }
  if (scale === 0) {
    // both constant and same constant => 0/0 in effect size? Python raises; handle via check
  }
  const sx = scale === 0 ? x.slice() : x.map((v) => v / scale);
  const sy = scale === 0 ? y.slice() : y.map((v) => v / scale);
  const mx = fsum(sx) / nx;
  const my = fsum(sy) / ny;
  const ssx = fsum(sx.map((v) => { const d = v - mx; return d * d; }));
  const ssy = fsum(sy.map((v) => { const d = v - my; return d * d; }));
  const pooled = ssx + ssy;
  if (!(pooled > 0) || !Number.isFinite(pooled)) fail(`Node ${id}: Cohen's d is undefined when both samples are constant.`);
  const denom = Math.sqrt(pooled / (nx + ny - 2));
  const out = (mx - my) / denom;
  if (!Number.isFinite(out)) fail(`Node ${id}: floating-point result is not finite (overflow or invalid operation).`);
  return out;
}

function fromUnits(a) {
  const length = a.toString(2).length;
  if (length <= 53) return Number(a) * 2 ** -1074;
  const shift = BigInt(length - 53);
  let q = a >> shift;
  const rest = a - (q << shift), half = 1n << (shift - 1n);
  if (rest > half || (rest === half && (q & 1n) === 1n)) q += 1n;
  return Number(q) * 2 ** (Number(shift) - 1074);
}
function splitRef(ref, id) {
  if (typeof ref !== "string" || !ref.includes(".")) fail(`Node ${id}: references must use node_id.output_name.`);
  const k = ref.indexOf(".");
  const producer = ref.slice(0, k), out = ref.slice(k + 1);
  if (!producer || !out || out.includes(".")) fail(`Node ${id}: invalid reference ${JSON.stringify(ref)}.`);
  return [producer, out];
}

function validateGraph(graph) {
  if (!isObj(graph)) fail("Each graph must be an object.");
  onlyKnown(graph, GRAPH_KEYS, "graph");
  const name = graph.name;
  if (typeof name !== "string" || !hasPythonNonWhitespace(name)) fail("Each graph needs a non-empty name.");
  if (codePointLength(name) > MAX_ID) fail("Graph name too long.");
  const caps = graph.capabilities ?? {};
  if (!isObj(caps)) fail(`Graph ${name}: capabilities must be an object.`);
  if (Object.keys(caps).length > 64) fail(`Graph ${name}: too many capabilities.`);
  for (const [capName, authority] of Object.entries(caps)) {
    if (typeof capName !== "string" || !/^[A-Za-z_][A-Za-z0-9_]*$/.test(capName))
      fail(`Graph ${name}: invalid capability name.`);
    if (typeof authority !== "string" || !/^[A-Z][A-Za-z0-9]*\.[A-Z][A-Za-z0-9]*$/.test(authority))
      fail(`Graph ${name}: capability ${capName} needs an authority like Domain.Access.`);
    if (authority !== "Trace.Write")
      unsupported(`capability authority ${authority} is not supported by the browser verifier`);
  }
  const nodes = graph.nodes;
  if (!Array.isArray(nodes)) fail(`Graph ${name}: nodes must be an array.`);
  if (nodes.length > MAX_NODES) fail(`Graph ${name}: too many nodes.`);
  const byId = new Map();
  for (const node of nodes) {
    if (!isObj(node)) fail(`Graph ${name}: each node must be an object.`);
    onlyKnown(node, NODE_KEYS, "node");
    const id = node.id;
    if (typeof id !== "string" || !hasPythonNonWhitespace(id)) fail(`Graph ${name}: every node needs a non-empty id.`);
    if (codePointLength(id) > MAX_ID) fail(`Graph ${name}: node id too long.`);
    if (byId.has(id)) fail(`Graph ${name}: duplicate node id ${id}.`);
    byId.set(id, node);
  }
  const types = new Map();
  const deps = new Map();
  const refinements = new Map();
  for (const [id, node] of byId) {
    const op = node.op;
    if (typeof op !== "string") fail(`Node ${id}: missing operation.`);
    if (node.version !== 1) fail(`Node ${id}: unsupported operation version.`);
    const inputs = node.inputs ?? {}, outputs = node.outputs, attrs = node.attributes ?? {};
    if (!isObj(inputs) || !isObj(outputs) || !isObj(attrs)) fail(`Node ${id}: inputs/outputs/attributes must be objects.`);
    if (op === "core.i32.trace") {
      if (typeof node.capability !== "string" || !Object.hasOwn(caps, node.capability))
        fail(`Node ${id}: ${op} requires a declared capability (Trace.Write).`);
      if (caps[node.capability] !== "Trace.Write")
        fail(`Node ${id}: capability authority must be Trace.Write.`);
    } else if ("capability" in node) {
      fail(`Node ${id}: ${op} is pure and does not accept a capability.`);
    }
    deps.set(id, new Set());
    if (op === "core.input") {
      if (Object.keys(inputs).length) fail(`Node ${id}: input takes no inputs or attributes.`);
      const attrKeys = Object.keys(attrs);
      const hasRef = Object.hasOwn(attrs, "refinement");
      if (attrKeys.length && !(hasRef && attrKeys.length === 1))
        fail(`Node ${id}: input takes no inputs and only an optional refinement attribute.`);
      if (!sameKeys(outputs, ["value"])) fail(`Node ${id}: input outputs value only.`);
      const t = outputs.value;
      if (!VALUE_TYPES.has(t)) {
        if (OTHER_TYPES.has(t)) unsupported(`input type ${t}`);
        fail(`Node ${id}: unsupported input type.`);
      }
      if (hasRef) refinements.set(id, checkRefinementDecl(attrs.refinement, t, id));
      types.set(id, t);
      continue;
    }
    if (op === "core.const") {
      if (Object.keys(inputs).length) fail(`Node ${id}: const takes no inputs.`);
      if (!sameKeys(outputs, ["value"])) fail(`Node ${id}: const outputs value only.`);
      const attrKeys = Object.keys(attrs);
      const hasRef = Object.hasOwn(attrs, "refinement");
      if (!Object.hasOwn(attrs, "value") || !(attrKeys.length === 1 || (hasRef && attrKeys.length === 2)))
        fail(`Node ${id}: const requires a value attribute and allows only a refinement besides it.`);
      const t = outputs.value, v = attrs.value;
      let cval = null;
      if (t === "i32" || t === "i64" || t === "u64") {
        cval = asInt(v, t);
        if (cval === null) fail(`Node ${id}: expected an ${t} constant.`);
      } else if (t === "f64") {
        if (asF64(v) === null) fail(`Node ${id}: expected a finite numeric constant.`);
      } else if (t === "f64[]") {
        if (asArray(v) === null) fail(`Node ${id}: expected an array of finite numbers.`);
      } else if (t === "bool") {
        if (typeof v !== "boolean") fail(`Node ${id}: expected bool constant.`);
      } else if (OTHER_TYPES.has(t)) unsupported(`constant type ${t}`);
      else fail(`Node ${id}: unsupported constant type.`);
      if (hasRef) {
        const r = checkRefinementDecl(attrs.refinement, t, id);
        if (cval === null) fail(`Node ${id}: invalid refinement: refinement base_type must be i32, i64 or u64.`);
        checkRefinementValue(r, cval, id);
        refinements.set(id, r);
      }
      types.set(id, t);
      continue;
    }
    if (op === REGION_IF_OP) {
      if (!sameKeys(attrs, ["then", "else"])) fail(`Node ${id}: a conditional needs exactly the attributes then and else.`);
      if (typeof attrs.then !== "string" || typeof attrs.else !== "string" || !hasPythonNonWhitespace(attrs.then) || !hasPythonNonWhitespace(attrs.else))
        fail(`Node ${id}: then and else must be non-empty graph names.`);
      if (!Object.hasOwn(inputs, "condition")) fail(`Node ${id}: conditional requires a bool input named condition.`);
      if (!sameKeys(outputs, ["value"]) || !SCALAR_TYPES.has(outputs.value))
        fail(`Node ${id}: a conditional declares one scalar output named value.`);
      for (const ref of Object.values(inputs)) {
        const [p] = splitRef(ref, id);
        if (!byId.has(p)) fail(`Node ${id}: missing producer node ${p}.`);
        deps.get(id).add(p);
      }
      types.set(id, outputs.value);
      continue;
    }
    if (op === LOOP_OP) {
      if (!sameKeys(attrs, ["body", "max_iters", "result"])) fail(`Node ${id}: a loop needs exactly body, max_iters and result.`);
      if (typeof attrs.body !== "string" || typeof attrs.result !== "string") fail(`Node ${id}: body and result must be names.`);
      if (!Number.isInteger(attrs.max_iters) || attrs.max_iters < 1 || attrs.max_iters > MAX_ITERS_LIMIT)
        fail(`Node ${id}: invalid max_iters.`);
      if (!Object.keys(inputs).length) fail(`Node ${id}: a loop needs state inputs.`);
      if (!sameKeys(outputs, ["value"]) || !SCALAR_TYPES.has(outputs.value)) fail(`Node ${id}: a loop declares one scalar output.`);
      for (const ref of Object.values(inputs)) {
        const [p] = splitRef(ref, id);
        if (!byId.has(p)) fail(`Node ${id}: missing producer node ${p}.`);
        deps.get(id).add(p);
      }
      types.set(id, outputs.value);
      continue;
    }
    if (!Object.hasOwn(OPS, op)) unsupported(`operation ${op}`);
    const [names] = OPS[op];
    if (!sameKeys(inputs, names)) fail(`Node ${id}: ${op} inputs must be exactly ${names}.`);
    if (!sameKeys(outputs, ["value"])) fail(`Node ${id}: ${op} must declare one output named value.`);
    if (Object.keys(attrs).length) fail(`Node ${id}: ${op} does not accept attributes.`);
    if (!VALUE_TYPES.has(outputs.value)) {
      if (OTHER_TYPES.has(outputs.value)) unsupported(`type ${outputs.value}`);
      fail(`Node ${id}: unsupported output type.`);
    }
    for (const ref of Object.values(inputs)) {
      const [p] = splitRef(ref, id);
      if (!byId.has(p)) fail(`Node ${id}: missing producer node ${p}.`);
      deps.get(id).add(p);
    }
    types.set(id, outputs.value);
  }
  for (const [id, node] of byId) {
    const op = node.op;
    if (op === "core.const" || op === "core.input") continue;
    if (op === REGION_IF_OP) {
      for (const ref of Object.values(node.inputs)) {
        const [p, o] = splitRef(ref, id);
        if (o !== "value" || !types.has(p)) fail(`Node ${id}: producer ${p} has no output ${o}.`);
      }
      continue; // branch graphs are checked after all graphs are validated
    }
    if (op === LOOP_OP) {
      for (const ref of Object.values(node.inputs)) {
        const [p, o] = splitRef(ref, id);
        if (o !== "value") fail(`Node ${id}: producer ${p} has no output ${o}.`);
      }
      continue; // the body is checked once every graph has been validated
    }
    const [names, expected, outType] = OPS[op];
    const got = names.map((n) => {
      const [p, o] = splitRef(node.inputs[n], id);
      if (o !== "value") fail(`Node ${id}: producer ${p} has no output ${o}.`);
      return types.get(p);
    });
    if (op === "core.bool.select") {
      if (got[0] !== "bool" || got[1] !== got[2]) fail(`Node ${id}: select expects bool, T, T.`);
      if (node.outputs.value !== got[1]) fail(`Node ${id}: select output type must match selected values.`);
    } else {
      if (got.join() !== expected.join()) fail(`Node ${id}: ${op} expects inputs ${expected}, got ${got}.`);
      if (node.outputs.value !== outType) fail(`Node ${id}: incorrect output type for ${op}.`);
    }
  }
  // Match the reference validator: schedule each requires node and its dependencies first.
  // A precondition failure must stop execution before unrelated nodes can fail.
  const requiredRoots = Array.isArray(graph.requires)
    ? graph.requires.filter((id) => typeof id === "string" && byId.has(id)) : [];
  const urgent = new Set();
  const pending = [...requiredRoots];
  while (pending.length) {
    const current = pending.pop();
    if (urgent.has(current)) continue;
    urgent.add(current);
    for (const dep of deps.get(current)) pending.push(dep);
  }

  // Kahn's algorithm with a min-heap matching Python's (urgent-first, code-point id) priority.
  const remaining = new Map([...deps].map(([k, v]) => [k, v.size]));
  const dependents = new Map([...deps.keys()].map((k) => [k, []]));
  for (const [c, ps] of deps) for (const p of ps) dependents.get(p).push(c);
  const lessReady = (a, b) => {
    const priority = (urgent.has(a) ? 0 : 1) - (urgent.has(b) ? 0 : 1);
    return priority !== 0 ? priority < 0 : cmpCodePoints(a, b) < 0;
  };
  const ready = [];
  const pushReady = (value) => {
    let i = ready.length;
    ready.push(value);
    while (i > 0) {
      const parent = (i - 1) >> 1;
      if (!lessReady(value, ready[parent])) break;
      ready[i] = ready[parent];
      i = parent;
    }
    ready[i] = value;
  };
  const popReady = () => {
    const first = ready[0];
    const last = ready.pop();
    if (ready.length) {
      let i = 0;
      while (true) {
        const left = 2 * i + 1, right = left + 1;
        if (left >= ready.length) break;
        const child = right < ready.length && lessReady(ready[right], ready[left]) ? right : left;
        if (!lessReady(ready[child], last)) break;
        ready[i] = ready[child];
        i = child;
      }
      ready[i] = last;
    }
    return first;
  };
  const order = [];
  for (const [id, count] of remaining) if (count === 0) pushReady(id);
  while (ready.length) {
    const cur = popReady();
    order.push(cur);
    for (const c of dependents.get(cur)) {
      remaining.set(c, remaining.get(c) - 1);
      if (remaining.get(c) === 0) pushReady(c);
    }
  }
  if (order.length !== byId.size) fail("Graph " + name + ": dependency cycle detected.");
  // Match the reference validator: a later effect must explicitly depend on the previous trace.
  const maxTraceAncestor = new Map();
  let traceIndex = -1;
  for (const id of order) {
    let best = -1;
    for (const dep of deps.get(id)) {
      const value = maxTraceAncestor.get(dep);
      if (value !== undefined && value > best) best = value;
    }
    if (byId.get(id).op === "core.i32.trace") {
      traceIndex += 1;
      if (traceIndex > 0 && best !== traceIndex - 1)
        fail(`Graph ${name}: nodes both perform trace.write without an explicit ordering dependency.`);
      maxTraceAncestor.set(id, traceIndex);
    } else {
      maxTraceAncestor.set(id, best);
    }
  }
  const outs = graph.outputs ?? {};
  if (!isObj(outs)) fail(`Graph ${name}: outputs must be an object.`);
  for (const [oname, ref] of Object.entries(outs)) {
    if (!hasPythonNonWhitespace(oname)) fail(`Graph ${name}: output names must be non-empty.`);
    const [p, o] = splitRef(ref, `graph output ${oname}`);
    if (o !== "value" || !types.has(p)) fail(`Graph ${name}: invalid graph output reference ${JSON.stringify(ref)}.`);
  }
  const contracts = {};
  for (const kind of ["requires", "ensures"]) {
    const declared = graph[kind] ?? [];
    if (!Array.isArray(declared) || declared.length > MAX_NODES) fail(`Graph ${name}: ${kind} must be an array of node ids.`);
    if (new Set(declared.map(String)).size !== declared.length) fail(`Graph ${name}: duplicate entry in ${kind}.`);
    for (const id of declared) {
      if (typeof id !== "string" || !byId.has(id)) fail(`Graph ${name}: ${kind} refers to an unknown node.`);
      if (types.get(id) !== "bool") fail(`Graph ${name}: ${kind} entry ${id} must be a bool node.`);
    }
    contracts[kind] = declared;
  }
  return { name, byId, order, types, outs, contracts, refinements };
}

function checkLoops([, info], infos) {
  for (const [id, node] of info.byId) {
    if (node.op !== LOOP_OP) continue;
    const { body, result } = node.attributes;
    if (!infos.has(body)) fail(`Node ${id}: unknown body graph.`);
    const [graph, inner] = infos.get(body);
    if (Object.keys(graph.capabilities ?? {}).length || inner.contracts.requires.length || inner.contracts.ensures.length)
      fail(`Node ${id}: a loop body may not declare capabilities or contracts.`);
    if ([...inner.byId.values()].some((n) => n.op === LOOP_OP)) fail(`Node ${id}: loops cannot be nested.`);
    // Match Python loops.validate: every body node and every loop state value must be scalar.
    if ([...inner.types.values()].some((t) => !SCALAR_TYPES.has(t)))
      fail(`Node ${id}: loop bodies may only use scalar values (bool, i32, i64, u64 or f64).`);
    const state = new Map(Object.entries(node.inputs).map(([k, ref]) => [k, info.types.get(splitRef(ref, id)[0])]));
    if ([...state.values()].some((t) => !SCALAR_TYPES.has(t)))
      fail(`Node ${id}: loop state must be bool, i32, i64, u64 or f64 values.`);
    const declared = [...inner.byId].filter(([, n]) => n.op === "core.input").map(([k]) => k);
    if (declared.length !== state.size || declared.some((k) => state.get(k) !== inner.types.get(k)))
      fail(`Node ${id}: body inputs must match the loop's inputs by name and type.`);
    const allowed = new Set(["continue", ...[...state.keys()].map((k) => `next_${k}`)]);
    if (!Object.hasOwn(inner.outs, "continue") || Object.keys(inner.outs).some((k) => !allowed.has(k)))
      fail(`Node ${id}: body must output continue and may output next_<state> only for declared state variables.`);
    for (const [name, ref] of Object.entries(inner.outs)) {
      const [producer, output] = splitRef(ref, id);
      if (output !== "value" || !inner.byId.has(producer))
        fail(`Node ${id}: body output ${name} has invalid reference ${JSON.stringify(ref)}.`);
      const want = name === "continue" ? "bool" : state.get(name.slice(5));
      if (inner.types.get(producer) !== want) fail(`Node ${id}: body output ${name} must be ${want}.`);
    }
    if (!state.has(result)) fail(`Node ${id}: result must name a state variable.`);
    if (node.outputs.value !== state.get(result)) fail(`Node ${id}: loop output type must equal the result state type.`);
  }
}

function checkConditionalRegions([, info], infos) {
  for (const [id, node] of info.byId) {
    if (node.op !== REGION_IF_OP) continue;
    const { then: thenName, else: elseName } = node.attributes;
    if (!info.types.has(splitRef(node.inputs.condition, id)[0]) ||
        info.types.get(splitRef(node.inputs.condition, id)[0]) !== "bool")
      fail(`Node ${id}: condition must be bool.`);
    const argumentTypes = new Map();
    for (const [name, ref] of Object.entries(node.inputs)) {
      if (name === "condition") continue;
      argumentTypes.set(name, info.types.get(splitRef(ref, id)[0]));
    }
    if ([...argumentTypes.values()].some((t) => !SCALAR_TYPES.has(t)))
      fail(`Node ${id}: conditional arguments must be scalar bool/i32/i64/u64/f64 values.`);
    const resultTypes = [];
    for (const [key, branchName] of [["then", thenName], ["else", elseName]]) {
      if (!infos.has(branchName)) fail(`Node ${id}: unknown ${key} region ${JSON.stringify(branchName)}.`);
      const [graph, inner] = infos.get(branchName);
      if (Object.keys(graph.capabilities ?? {}).length || inner.contracts.requires.length || inner.contracts.ensures.length)
        fail(`Node ${id}: conditional regions may not declare capabilities or contracts.`);
      if ([...inner.byId.values()].some((n) => n.op === LOOP_OP))
        fail(`Node ${id}: nested loops are not supported inside conditional regions.`);
      if ([...inner.types.values()].some((t) => !SCALAR_TYPES.has(t)))
        fail(`Node ${id}: conditional regions may only produce scalar bool/i32/i64/u64/f64 values.`);
      const declared = [...inner.byId].filter(([, n]) => n.op === "core.input").map(([name]) => name);
      if (declared.length !== argumentTypes.size ||
          declared.some((name) => argumentTypes.get(name) !== inner.types.get(name)))
        fail(`Node ${id}: ${key} region inputs must match the conditional arguments by name and type.`);
      if (!sameKeys(inner.outs, ["value"])) fail(`Node ${id}: ${key} region must expose exactly one output named value.`);
      const [producer, output] = splitRef(inner.outs.value, id);
      if (output !== "value" || !inner.byId.has(producer))
        fail(`Node ${id}: ${key} region has an invalid value reference.`);
      resultTypes.push(inner.types.get(producer));
    }
    if (resultTypes[0] !== resultTypes[1] || node.outputs.value !== resultTypes[0])
      fail(`Node ${id}: then and else regions must return the declared same result type.`);
  }
}

function checkConditionalRegionNesting(infos) {
  const state = new Map();
  const depthCache = new Map();
  const visit = (name) => {
    const marker = state.get(name) ?? 0;
    if (marker === 1) fail(`Graph ${name}: recursive conditional-region graph reference cycle detected.`);
    if (marker === 2) return depthCache.get(name);
    state.set(name, 1);
    const [, info] = infos.get(name);
    let depth = 0;
    for (const node of info.byId.values()) {
      if (node.op !== REGION_IF_OP) continue;
      for (const child of [node.attributes.then, node.attributes.else])
        depth = Math.max(depth, 1 + visit(child));
    }
    if (depth > MAX_NESTED_REGION_DEPTH)
      fail(`Graph ${name}: conditional-region nesting exceeds ${MAX_NESTED_REGION_DEPTH} levels.`);
    state.set(name, 2);
    depthCache.set(name, depth);
    return depth;
  };
  for (const name of infos.keys()) visit(name);
}

// ---- execution (BigInt so i32 and i64 arithmetic cannot lose precision) ---------------------
function execute(info, provided, infos) {
  const { byId, types, outs, contracts } = info;
  if (!isObj(provided)) fail("Inputs must be an object.");
  const declared = [...byId].filter(([, n]) => n.op === "core.input").map(([id]) => id);
  for (const k of Object.keys(provided)) if (!declared.includes(k)) fail(`Unknown input ${JSON.stringify(k)}.`);
  const val = new Map();
  const refinements = info.refinements ?? new Map();
  for (const id of declared) {
    if (!Object.hasOwn(provided, id)) fail(`Node ${id}: missing input value.`);
    const v = provided[id], t = types.get(id);
    if (t === "bool") {
      if (typeof v !== "boolean") fail(`Node ${id}: input must be bool.`);
      val.set(id, v);
    } else if (t === "f64[]") {
      const a = asArray(v);
      if (a === null) fail(`Node ${id}: input must be an array of finite numbers.`);
      val.set(id, a);
    } else if (t === "f64") {
      const n = asF64(v);
      if (n === null) fail(`Node ${id}: input must be f64.`);
      val.set(id, n);
    } else {
      const n = asInt(v, t);
      if (n === null) fail(`Node ${id}: input must be ${t}.`);
      const r = refinements.get(id);
      if (r) checkRefinementValue(r, n, id);
      val.set(id, n);
    }
  }
  run(info, val, infos, { work: 0 });
  // Ensures are checked after the graph; requires are checked immediately in priority order by run().
  for (const id of contracts.ensures) if (val.get(id) !== true) fail(`postcondition failed: ${id}.`);
  const result = Object.create(null);
  for (const [oname, ref] of Object.entries(outs)) {
    const id = splitRef(ref, oname)[0], v = val.get(id);
    const t = types.get(id);
    result[oname] = t === "f64" ? new F64(v) : t === "f64[]" ? v.map((x) => new F64(x)) : v;
  }
  return result;
}

function loop(node, state, infos, meter) {
  const { body, max_iters: max, result } = node.attributes;
  const [, inner] = infos.get(body);
  for (let advance = 0; ; advance++) {
    meter.work += inner.byId.size;
    if (meter.work > MAX_LOOP_WORK) unsupported("loop is too long to replay in the browser");
    const val = new Map(state);
    run(inner, val, infos, meter);
    const out = (name) => val.get(splitRef(inner.outs[name], node.id)[0]);
    if (out("continue") !== true) return state.get(result);
    if (advance === max) fail(`Node ${node.id}: iteration limit reached while the loop still continues.`);
    state = new Map([...state.keys()].map((k) => [
      k, Object.hasOwn(inner.outs, `next_${k}`) ? out(`next_${k}`) : state.get(k)
    ]));
  }
}

// Evaluates every non-input node into `val`, which already holds the inputs.
function run(info, val, infos, meter) {
  const { byId, order, types } = info;
  const required = new Set(info.contracts.requires);
  const checkRequired = (id) => {
    if (required.has(id) && val.get(id) !== true)
      fail("Graph " + info.name + ": precondition failed: " + id + ".");
  };
  const checked = (r, id) => {
    if (r < I32_MIN || r > I32_MAX) fail(`Node ${id}: i32 overflow.`);
    return r;
  };
  const checked64 = (r, id) => {
    if (r < I64_MIN || r > I64_MAX) fail(`Node ${id}: i64 overflow.`);
    return r;
  };
  const checkedU64 = (r, id) => {
    if (r < U64_MIN || r > U64_MAX) fail(`Node ${id}: u64 overflow.`);
    return r;
  };
  const finite = (r, id) => {
    if (!Number.isFinite(r)) fail(`Node ${id}: floating-point result is not finite.`);
    return r;
  };
  for (const id of order) {
    const node = byId.get(id), op = node.op;
    if (op === "core.input") {
      checkRequired(id);
      continue;
    }
    if (op === "core.const") {
      const t = types.get(id), c = node.attributes.value;
      val.set(id, t === "bool" ? c : t === "f64[]" ? asArray(c) : t === "f64" ? asF64(c) : BigInt(c));
      checkRequired(id);
      continue;
    }
    if (op === REGION_IF_OP) {
      const condition = val.get(splitRef(node.inputs.condition, id)[0]);
      const branchName = condition ? node.attributes.then : node.attributes.else;
      const [, inner] = infos.get(branchName);
      meter.regionWork = (meter.regionWork ?? 0) + inner.byId.size;
      if (meter.regionWork > MAX_REGION_WORK) unsupported("conditional region is too large to replay in the browser");
      const branchValues = new Map();
      for (const [name, branchNode] of inner.byId) {
        if (branchNode.op === "core.input")
          branchValues.set(name, val.get(splitRef(node.inputs[name], id)[0]));
      }
      run(inner, branchValues, infos, meter);
      const [producer] = splitRef(inner.outs.value, id);
      val.set(id, branchValues.get(producer));
      checkRequired(id);
      continue;
    }
    if (op === LOOP_OP) {
      const state = new Map(Object.entries(node.inputs).map(([k, ref]) => [k, val.get(splitRef(ref, id)[0])]));
      val.set(id, loop(node, state, infos, meter));
      checkRequired(id);
      continue;
    }
    const [names] = OPS[op];
    const a = names.map((n) => val.get(splitRef(node.inputs[n], id)[0]));
    let r;
    switch (op) {
      case "core.i32.add.checked": r = checked(a[0] + a[1], id); break;
      case "core.i32.sub.checked": r = checked(a[0] - a[1], id); break;
      case "core.i32.mul.checked": r = checked(a[0] * a[1], id); break;
      case "core.i32.div.checked":
        if (a[1] === 0n) fail(`Node ${id}: division by zero.`);
        r = checked(a[0] / a[1], id); break; // BigInt division truncates toward zero
      case "core.i32.rem.checked":
        if (a[1] === 0n) fail(`Node ${id}: remainder by zero.`);
        r = a[0] % a[1]; break; // sign follows the dividend; INT_MIN rem -1 = 0
      case "core.i32.add.wrapping": r = BigInt.asIntN(32, a[0] + a[1]); break;
      case "core.i32.sub.wrapping": r = BigInt.asIntN(32, a[0] - a[1]); break;
      case "core.i32.mul.wrapping": r = BigInt.asIntN(32, a[0] * a[1]); break;
      case "core.i32.eq": r = a[0] === a[1]; break;
      case "core.i32.ne": r = a[0] !== a[1]; break;
      case "core.i32.lt": r = a[0] < a[1]; break;
      case "core.i32.le": r = a[0] <= a[1]; break;
      case "core.i32.gt": r = a[0] > a[1]; break;
      case "core.i32.ge": r = a[0] >= a[1]; break;
      case "core.bool.and": r = a[0] && a[1]; break;
      case "core.bool.or": r = a[0] || a[1]; break;
      case "core.bool.not": r = !a[0]; break;
      case "core.bool.select": r = a[0] ? a[1] : a[2]; break;
      case "core.i32.trace": r = a[0]; break; // effect assumed; result is the observed value
      case "core.i32.to_f64": r = Number(a[0]); break;
      case "core.stats.fisher_exact": r = fisherExact2x2(a, id); break;
      case "core.stats.chi_square": r = chiSquare2x2(a, id); break;
      case "core.stats.p_adjust.bonferroni": r = pAdjustBonferroni(a, id); break;
      case "core.stats.p_adjust.bh": r = pAdjustBh(a, id); break;
      case "core.stats.confirm.bh": r = confirmBh(a, id); break;
      case "core.stats.split.discovery": r = splitPart(a, false, id); break;
      case "core.stats.split.holdout": r = splitPart(a, true, id); break;
      case "core.stats.power.two_proportion": r = powerTwoProportion(a, id); break;
      case "core.stats.mde.two_proportion": r = mdeTwoProportion(a, id); break;
      case "core.f64a.rank": r = rankAverage(a[0], id); break;
      case "core.f64a.corr.spearman": r = corrSpearman(a[0], a[1], id); break;
      case "core.stats.scan.corr.r": r = scanCorrR(a, id); break;
      case "core.stats.scan.spearman.r": r = scanSpearmanR(a, id); break;
      case "core.stats.scan.corr.p": r = scanCorrP(a, id); break;
      case "core.stats.scan.spearman.p": r = scanSpearmanP(a, id); break;
      case "core.stats.permutation_test.corr": r = permutationCorr(a, id); break;
      case "core.stats.permutation_test.mean_diff": r = permutationMeanDiff(a, id); break;
      case "core.stats.permutation_test.spearman": r = permutationSpearman(a, id); break;
      case "core.stats.bootstrap_ci.mean": r = bootstrapCiMean(a, id); break;
      case "core.stats.bootstrap_ci.corr": r = bootstrapCiCorr(a, id); break;
      case "core.stats.bootstrap_ci.mean_diff": r = bootstrapCiMeanDiff(a, id); break;
      case "core.stats.bootstrap_ci.median": r = bootstrapCiMedian(a, id); break;
      case "core.f64a.var.sample": r = varSample(a[0], id); break;
      case "core.f64a.std.sample": r = stdSample(a[0], id); break;
      case "core.f64a.append": {
        const arr = asArray(a[0]); if (arr === null) unsupported(`Node ${id}: append needs a finite f64[] input.`);
        const v = asF64(a[1]); if (v === null) fail(`Node ${id}: append value must be finite f64.`);
        if (arr.length + 1 > MAX_ARRAY) unsupported(`Node ${id}: f64[] has ${arr.length + 1} elements; the browser verifier supports at most ${MAX_ARRAY}.`);
        r = arr.concat([v]); break;
      }
      case "core.f64a.corr.pearson": r = corrPearson(a[0], a[1], id); break;
      case "core.stats.cohens_d": r = cohensD(a[0], a[1], id); break;
      case "core.f64a.len": r = BigInt(a[0].length); break;
      case "core.f64a.get":
        if (a[1] < 0n || a[1] >= BigInt(a[0].length)) fail(`Node ${id}: index out of range.`);
        r = a[0][Number(a[1])]; break;
      case "core.f64m.transpose": {
        const rows = Number(a[1]), columns = Number(a[2]);
        if (!Number.isSafeInteger(rows) || !Number.isSafeInteger(columns) || rows < 1 || columns < 1 || rows * columns !== a[0].length)
          fail(`Node ${id}: matrix shape does not match data.`);
        const cells = rows * columns;
        if (cells > MAX_ARRAY || cells > MAX_MATRIX_WORK) unsupported(`Node ${id}: matrix cell/work limit exceeded.`);
        r = new Array(cells);
        for (let row = 0; row < rows; row++) for (let column = 0; column < columns; column++)
          r[column * rows + row] = finite(a[0][row * columns + column], id);
        break;
      }
      case "core.f64m.matmul": {
        const rows = Number(a[2]), inner = Number(a[3]), columns = Number(a[4]);
        if (![rows, inner, columns].every(Number.isSafeInteger) || rows < 1 || inner < 1 || columns < 1 || rows * inner !== a[0].length || inner * columns !== a[1].length)
          fail(`Node ${id}: matrix shape does not match data.`);
        const cells = rows * columns, work = rows * inner * columns;
        if (cells > MAX_ARRAY || work > MAX_MATRIX_WORK) unsupported(`Node ${id}: matrix cell/work limit exceeded.`);
        r = new Array(cells);
        for (let row = 0; row < rows; row++) for (let column = 0; column < columns; column++) {
          const products = [];
          for (let k = 0; k < inner; k++) products.push(finite(a[0][row * inner + k] * a[1][k * columns + column], id));
          r[row * columns + column] = finite(exactSum(products, false), id);
        }
        break;
      }
      case "core.f64a.dot": {
        if (a[0].length !== a[1].length)
          fail(`Node ${id}: arrays must have equal length (${a[0].length} vs ${a[1].length}).`);
        const products = new Array(a[0].length);
        for (let i = 0; i < a[0].length; i++)
          products[i] = finite(a[0][i] * a[1][i], id);
        r = finite(exactSum(products), id);
        break;
      }
      case "core.f64a.sum": case "core.f64a.mean": case "core.f64a.min": case "core.f64a.max":
        if (op !== "core.f64a.sum" && !a[0].length) fail(`Node ${id}: needs at least 1 element.`);
        if (op === "core.f64a.sum") r = finite(exactSum(a[0]), id);
        else if (op === "core.f64a.mean") r = finite(stableMean(a[0]), id);
        else if (op === "core.f64a.min") r = a[0].reduce((m, x) => (x < m ? x : m));
        else r = a[0].reduce((m, x) => (x > m ? x : m));
        break;
      case "core.i32.to_i64": r = a[0]; break;
      case "core.i64.to_i32.checked":
        if (a[0] < I32_MIN || a[0] > I32_MAX) fail(`Node ${id}: value does not fit in i32.`);
        r = a[0]; break;
      case "core.i64.add.checked": r = checked64(a[0] + a[1], id); break;
      case "core.i64.sub.checked": r = checked64(a[0] - a[1], id); break;
      case "core.i64.mul.checked": r = checked64(a[0] * a[1], id); break;
      case "core.i64.div.checked":
        if (a[1] === 0n) fail(`Node ${id}: division by zero.`);
        r = checked64(a[0] / a[1], id); break;
      case "core.i64.rem.checked":
        if (a[1] === 0n) fail(`Node ${id}: remainder by zero.`);
        r = a[0] % a[1]; break;
      case "core.i64.eq": r = a[0] === a[1]; break;
      case "core.i64.ne": r = a[0] !== a[1]; break;
      case "core.i64.lt": r = a[0] < a[1]; break;
      case "core.i64.le": r = a[0] <= a[1]; break;
      case "core.i64.gt": r = a[0] > a[1]; break;
      case "core.i64.ge": r = a[0] >= a[1]; break;
      case "core.i64.to_u64.checked":
        if (a[0] < 0n) fail(`Node ${id}: value does not fit in u64.`);
        r = a[0]; break;
      case "core.u64.to_i64.checked":
        if (a[0] > I64_MAX) fail(`Node ${id}: value does not fit in i64.`);
        r = a[0]; break;
      case "core.u64.add.checked": r = checkedU64(a[0] + a[1], id); break;
      case "core.u64.sub.checked": r = checkedU64(a[0] - a[1], id); break;
      case "core.u64.mul.checked": r = checkedU64(a[0] * a[1], id); break;
      case "core.u64.div.checked":
        if (a[1] === 0n) fail(`Node ${id}: division by zero.`);
        r = checkedU64(a[0] / a[1], id); break;
      case "core.u64.rem.checked":
        if (a[1] === 0n) fail(`Node ${id}: remainder by zero.`);
        r = a[0] % a[1]; break;
      case "core.u64.eq": r = a[0] === a[1]; break;
      case "core.u64.ne": r = a[0] !== a[1]; break;
      case "core.u64.lt": r = a[0] < a[1]; break;
      case "core.u64.le": r = a[0] <= a[1]; break;
      case "core.u64.gt": r = a[0] > a[1]; break;
      case "core.u64.ge": r = a[0] >= a[1]; break;
      case "core.f64.add": r = finite(a[0] + a[1], id); break;
      case "core.f64.sub": r = finite(a[0] - a[1], id); break;
      case "core.f64.mul": r = finite(a[0] * a[1], id); break;
      case "core.f64.div":
        if (a[1] === 0) fail(`Node ${id}: division by zero.`);
        r = finite(a[0] / a[1], id); break;
      case "core.f64.neg": r = -a[0]; break;
      case "core.f64.abs": r = Math.abs(a[0]); break;
      case "core.f64.sqrt":
        if (a[0] < 0) fail(`Node ${id}: square root of a negative number.`);
        r = Math.sqrt(a[0]); break;
      case "core.f64.eq": r = a[0] === a[1]; break;
      case "core.f64.ne": r = a[0] !== a[1]; break;
      case "core.f64.lt": r = a[0] < a[1]; break;
      case "core.f64.le": r = a[0] <= a[1]; break;
      case "core.f64.gt": r = a[0] > a[1]; break;
      case "core.f64.ge": r = a[0] >= a[1]; break;
      default: unsupported(`operation ${op}`);
    }
    val.set(id, r);
    checkRequired(id);
  }
}

// ---- public API -----------------------------------------------------------------------------
function rejectDuplicateObjectKeys(text) {
  const objects = [];
  let i = 0;
  while (i < text.length) {
    const ch = text[i];
    if (ch === '"') {
      const start = i++;
      while (i < text.length) {
        if (text[i] === "\\") { i += 2; continue; }
        if (text[i] === '"') { i++; break; }
        i++;
      }
      const token = text.slice(start, i);
      let next = i;
      while (next < text.length && /\s/.test(text[next])) next++;
      if (text[next] === ":" && objects.length) {
        const key = JSON.parse(token);
        const keys = objects[objects.length - 1];
        if (keys.has(key)) fail("Duplicate JSON object key " + JSON.stringify(key) + ".");
        keys.add(key);
      }
      continue;
    }
    if (ch === "{") objects.push(new Set());
    else if (ch === "}") objects.pop();
    i++;
  }
}

function parseReceipt(text) {
  preflightJsonTokens(text);
  JSON.parse(text); // reject invalid JSON before rewriting any number
  rejectDuplicateObjectKeys(text);
  // JSON.parse cannot tell 1 from 1.0, so each float literal is tagged with an unguessable key first.
  const tag = globalThis.crypto.randomUUID();
  const marked = text.replace(/"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g, (t) => {
    if (t[0] === '"') return t;
    if (/[.eE]/.test(t)) return `{"${tag}":"${t}"}`;
    if (t.length > 20) unsupported("integer wider than 64 bits");
    const n = BigInt(t);
    return n > 2n ** 53n - 1n || n < 1n - 2n ** 53n ? `{"${tag}i":"${t}"}` : t;
  });
  return JSON.parse(marked, (_, v) => {
    if (isObj(v) && Object.hasOwn(v, tag)) return new F64(Number(v[tag]));
    return isObj(v) && Object.hasOwn(v, `${tag}i`) ? BigInt(v[`${tag}i`]) : v;
  });
}

/** Verify a parsed receipt. Returns {status: "verified"|"failed"|"unsupported", problems, contracts}.
 *  status "verified" means REPRODUCES. `contracts` is "none" (unchecked), "holds" or "violated"; a
 *  "violated" receipt reproducibly shows the program's own ensure failing, it is not a success. */
function checkTrustedBase(value) {
  if (!isObj(value) || !sameKeys(value, ["validator", "numericKernel", "runtime"]))
    fail("'trustedBase' must be an object with exactly validator, numericKernel, and runtime.");
  for (const field of ["validator", "numericKernel", "runtime"]) {
    const entry = value[field];
    if (!isObj(entry) || !sameKeys(entry, ["name", "version"]))
      fail(`trustedBase.${field} must be an object with exactly name and version.`);
    for (const key of ["name", "version"]) {
      const item = entry[key];
      if (typeof item !== "string" || !hasPythonNonWhitespace(item) || codePointLength(item) > 256)
        fail(`trustedBase.${field}.${key} must be a non-empty string of at most 256 characters.`);
    }
  }
}

function checkAssumptionsShape(value) {
  if (!Array.isArray(value)) fail("'assumptions' must be an array.");
  for (let i = 0; i < value.length; i++) {
    const item = value[i], where = `assumptions[${i}]`;
    if (!isObj(item) || !sameKeys(item, ["node", "op", "effects", "assumption"]))
      fail(`${where} must be an object with exactly node, op, effects, and assumption.`);
    if (typeof item.node !== "string" || !hasPythonNonWhitespace(item.node) || codePointLength(item.node) > 256)
      fail(`${where}.node must be a non-empty string of at most 256 characters.`);
    if (item.op !== "core.i32.trace")
      fail(`${where}.op must be a supported effectful operation.`);
    if (!Array.isArray(item.effects) || item.effects.length !== 1 || item.effects[0] !== "trace.write")
      fail(`${where}.effects must match the operation's declared effects.`);
    if (item.assumption !== EFFECT_ASSUMPTION && item.assumption !== LEGACY_EFFECT_ASSUMPTION)
      fail(`${where}.assumption must be a recognized receipt effect assumption.`);
  }
}

function expectedAssumptions(info) {
  const steps = [];
  for (const [id, node] of info.byId)
    if (node.op === "core.i32.trace")
      steps.push({ node: id, op: node.op, effects: ["trace.write"], assumption: EFFECT_ASSUMPTION });
  steps.sort((a, b) => cmpCodePoints(a.node, b.node));
  return steps;
}

export async function verifyReceipt(receipt) {
  const problems = [];
  let outcome = "none";
  try {
    const v2 = isObj(receipt) && receipt.format === FORMAT_V2;
    const v3 = isObj(receipt) && receipt.format === FORMAT_V3;
    if (!isObj(receipt) || (receipt.format !== FORMAT && !v2 && !v3))
      return { status: "failed", problems: [`Not a ${FORMAT}, ${FORMAT_V2}, or ${FORMAT_V3} receipt.`], contracts: "none" };
    const required = ["graph", "module", "inputs", "result", "digests", "backends",
      ...(v2 ? ["contracts"] : []), ...(v3 ? ["trustedBase", "assumptions"] : [])];
    for (const k of required)
      if (!(k in receipt)) return { status: "failed", problems: [`Missing field ${k}.`], contracts: "none" };
    if (!v3 && ("trustedBase" in receipt || "assumptions" in receipt))
      fail("Only a 0.3 receipt may carry trustedBase or assumptions.");
    if (!Array.isArray(receipt.backends) || receipt.backends.length !== 2 ||
        receipt.backends[0] !== "interpreter" || receipt.backends[1] !== "python")
      return { status: "failed", problems: ["'backends' must be exactly ['interpreter', 'python']."], contracts: "none" };
    if (typeof receipt.graph !== "string" || !hasPythonNonWhitespace(receipt.graph)) fail("'graph' must be a non-empty string.");
    if (!isObj(receipt.module)) fail("'module' must be an object.");
    if (!isObj(receipt.inputs)) fail("'inputs' must be an object.");
    if (!isObj(receipt.result)) fail("'result' must be an object.");
    if (!v2 && !v3 && "contracts" in receipt) return { status: "failed", problems: ["A 0.1 receipt cannot carry contract verdicts."], contracts: "none" };
    if ((v2 || "contracts" in receipt) && !isObj(receipt.contracts)) fail("'contracts' must be an object.");
    if (v3) {
      checkTrustedBase(receipt.trustedBase);
      checkAssumptionsShape(receipt.assumptions);
    }
    const d = receipt.digests;
    if (!isObj(d)) return { status: "failed", problems: ["'digests' must be an object."], contracts: "none" };
    const expectedDigestKeys = ["module", "inputs", "result", ...("contracts" in receipt ? ["contracts"] : []),
      ...(v3 ? ["trustedBase", "assumptions"] : [])];
    if (!sameKeys(d, expectedDigestKeys)) fail("'digests' must contain exactly the fields required by the receipt version.");
    for (const k of expectedDigestKeys)
      if (d[k] !== (await digest(receipt[k]))) problems.push("Digest mismatch for " + k + ".");
    const mod = receipt.module;
    if (!isObj(mod) || mod.format !== "nova.graph/0.1") fail("Unsupported or missing module format.");
    onlyKnown(mod, MODULE_KEYS, "module");
    onlyKnown(receipt, RECEIPT_KEYS, "receipt");
    if (!Array.isArray(mod.graphs) || !mod.graphs.length) fail("Module must contain a non-empty graphs array.");
    if (mod.graphs.length > MAX_GRAPHS) fail("Too many graphs.");
    const totalNodes = mod.graphs.reduce(
      (total, graph) => total + (isObj(graph) && Array.isArray(graph.nodes) ? graph.nodes.length : 0), 0
    );
    if (totalNodes > MAX_TOTAL_NODES)
      fail(`Module has more than ${MAX_TOTAL_NODES} nodes in total.`);
    const infos = new Map();
    for (const g of mod.graphs) {
      const info = validateGraph(g);
      if (infos.has(g.name)) fail(`Duplicate graph name ${g.name}.`);
      infos.set(g.name, [g, info]);
    }
    for (const entry of infos.values()) checkLoops(entry, infos);
    for (const entry of infos.values()) checkConditionalRegions(entry, infos);
    checkConditionalRegionNesting(infos);
    if (!infos.has(receipt.graph)) fail(`Unknown graph ${String(receipt.graph).slice(0, 40)}.`);
    const [, info] = infos.get(receipt.graph);
    const declared = info.contracts.ensures;
    if (v2 && !declared.length) fail("A 0.2 receipt requires a graph with ensures.");
    if (!v2 && !v3 && declared.length) fail("The graph has ensures; its receipt must be nova.receipt/0.2.");
    if (v3) {
      if (declared.length && !("contracts" in receipt))
        fail("A 0.3 receipt for a graph with ensures must carry contracts.");
      if (!declared.length && "contracts" in receipt)
        fail("A 0.3 receipt may carry contracts only for a graph with ensures.");
      const normalizedAssumptions = receipt.assumptions.map(item =>
        item.assumption === LEGACY_EFFECT_ASSUMPTION
          ? { ...item, assumption: EFFECT_ASSUMPTION }
          : item
      );
      if (canonical(normalizedAssumptions) !== canonical(expectedAssumptions(info)))
        fail("Trusted assumptions do not match the effectful steps of the graph.");
    }
    if (v2 || (v3 && declared.length)) {
      // Same transformation as the Python side: ensures become recorded verdicts (requires still abort).
      const outs2 = { ...info.outs };
      for (const id of declared) {
        const name = ENSURE_PREFIX + id;
        if (name in outs2) fail(`Output name ${JSON.stringify(name)} is reserved for contract verdicts.`);
        outs2[name] = `${id}.value`;
      }
      const got = execute({ ...info, outs: outs2, contracts: { requires: info.contracts.requires, ensures: [] } }, receipt.inputs, infos);
      const verdicts = Object.create(null);
      for (const id of declared) { verdicts[id] = got[ENSURE_PREFIX + id]; delete got[ENSURE_PREFIX + id]; }
      const holds = declared.every((id) => verdicts[id] === true);
      const block = { ensures: declared, verdicts, outcome: holds ? "holds" : "violated" };
      if (canonical(block) !== canonical(receipt.contracts)) problems.push("Contract verdicts do not reproduce in the browser verifier.");
      if (canonical(got) !== canonical(receipt.result)) problems.push("Result does not reproduce in the browser verifier.");
      outcome = problems.length ? "none" : block.outcome;
    } else {
      const got = execute(info, receipt.inputs, infos);
      if (canonical(got) !== canonical(receipt.result)) problems.push("Result does not reproduce in the browser verifier.");
    }
  } catch (e) {
    if (e instanceof Unsupported) return { status: "unsupported", problems: [e.message], contracts: "none" };
    if (e instanceof Failed) problems.push(e.message);
    else if (e instanceof RangeError) problems.push("Receipt too deeply nested.");
    else throw e;
  }
  return { status: problems.length ? "failed" : "verified", problems, contracts: problems.length ? "none" : outcome };
}

function utf8ByteLengthUpTo(text, limit) {
  let bytes = 0;
  for (let i = 0; i < text.length; i++) {
    const code = text.charCodeAt(i);
    if (code <= 0x7f) bytes += 1;
    else if (code <= 0x7ff) bytes += 2;
    else if (code >= 0xd800 && code <= 0xdbff && i + 1 < text.length &&
             text.charCodeAt(i + 1) >= 0xdc00 && text.charCodeAt(i + 1) <= 0xdfff) {
      bytes += 4;
      i += 1;
    } else bytes += 3;
    if (bytes > limit) return bytes;
  }
  return bytes;
}

/** Verify receipt text exactly as stored. f64 receipts need this entry point, not verifyReceipt. */
export async function verifyReceiptText(text) {
  if (typeof text === "string" && utf8ByteLengthUpTo(text, MAX_RECEIPT_TEXT_BYTES) > MAX_RECEIPT_TEXT_BYTES) {
    return {
      status: "unsupported",
      problems: [`Receipt text exceeds the ${MAX_RECEIPT_TEXT_BYTES}-byte verifier limit.`],
      contracts: "none",
    };
  }
  let receipt;
  try {
    receipt = parseReceipt(text);
  } catch (e) {
    if (e instanceof Unsupported) return { status: "unsupported", problems: [e.message], contracts: "none" };
    if (e instanceof Failed) return { status: "failed", problems: [e.message], contracts: "none" };
    return { status: "failed", problems: ["Receipt is not valid JSON."], contracts: "none" };
  }
  return verifyReceipt(receipt);
}
