// NOVA receipt verifier for browsers and Node (no dependencies, no network, no server).
//
// It re-executes a `nova.receipt/0.1` receipt locally and checks every SHA-256 digest.
// Scope: i32, bool and scalar f64 programs. Anything else (i64, arrays, statistics, capabilities,
// effects) is reported as "unsupported", never as "verified".
//
// What "verified" means: the claimed result is reproducible from the embedded program and
// inputs. It does not say who made the receipt or that the program tests the right claim.

const FORMAT = "nova.receipt/0.1";
const FORMAT_V2 = "nova.receipt/0.2";
const ENSURE_PREFIX = "ensure:";
const I32_MIN = -(2n ** 31n);
const I32_MAX = 2n ** 31n - 1n;
const MAX_NODES = 100000;
const MAX_GRAPHS = 64;
const MAX_ID = 256;

class Failed extends Error {}
class Unsupported extends Error {}
const fail = (m) => { throw new Failed(m); };
const unsupported = (m) => { throw new Unsupported(m); };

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
const GRAPH_KEYS = new Set(["name", "nodes", "outputs", "capabilities", "requires", "ensures"]);
const NODE_KEYS = new Set(["id", "op", "version", "inputs", "outputs", "attributes", "capability"]);
const RECEIPT_KEYS = new Set(["format", "graph", "module", "inputs", "result", "digests", "backends", "contracts"]);
const onlyKnown = (obj, allowed, what) => {
  for (const k of Object.keys(obj)) if (!allowed.has(k)) unsupported(`unknown ${what} field ${JSON.stringify(k).slice(0, 40)}`);
};
const OTHER_TYPES = new Set(["i64", "u32", "u64", "f32", "f64[]"]);
const SCALAR_TYPES = new Set(["i32", "bool", "f64"]);
OPS["core.i32.to_f64"] = [["value"], ["i32"], "f64"];
for (const n of ["add", "sub", "mul", "div"]) OPS[`core.f64.${n}`] = [["left", "right"], ["f64", "f64"], "f64"];
for (const n of ["neg", "abs", "sqrt"]) OPS[`core.f64.${n}`] = [["value"], ["f64"], "f64"];
for (const n of ["eq", "ne", "lt", "le", "gt", "ge"]) OPS[`core.f64.${n}`] = [["left", "right"], ["f64", "f64"], "bool"];

// An f64 is kept apart from an integer because canonical JSON writes 2.0 and 2 differently.
class F64 { constructor(v) { this.v = v; } }
const isObj = (v) => v !== null && typeof v === "object" && !Array.isArray(v) && !(v instanceof F64);
const sameKeys = (obj, keys) => {
  const a = Object.keys(obj).sort();
  const b = [...keys].sort();
  return a.length === b.length && a.every((k, i) => k === b[i]);
};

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
  if (typeof name !== "string" || !name.trim()) fail("Each graph needs a non-empty name.");
  if (name.length > MAX_ID) fail("Graph name too long.");
  const caps = graph.capabilities ?? {};
  if (!isObj(caps)) fail(`Graph ${name}: capabilities must be an object.`);
  if (Object.keys(caps).length) unsupported("capabilities/effects are not supported by the browser verifier");
  const nodes = graph.nodes;
  if (!Array.isArray(nodes)) fail(`Graph ${name}: nodes must be an array.`);
  if (nodes.length > MAX_NODES) fail(`Graph ${name}: too many nodes.`);
  const byId = new Map();
  for (const node of nodes) {
    if (!isObj(node)) fail(`Graph ${name}: each node must be an object.`);
    onlyKnown(node, NODE_KEYS, "node");
    const id = node.id;
    if (typeof id !== "string" || !id.trim()) fail(`Graph ${name}: every node needs a non-empty id.`);
    if (id.length > MAX_ID) fail(`Graph ${name}: node id too long.`);
    if (byId.has(id)) fail(`Graph ${name}: duplicate node id ${id}.`);
    byId.set(id, node);
  }
  const types = new Map();
  const deps = new Map();
  for (const [id, node] of byId) {
    const op = node.op;
    if (typeof op !== "string") fail(`Node ${id}: missing operation.`);
    if (node.version !== 1) fail(`Node ${id}: unsupported operation version.`);
    const inputs = node.inputs ?? {}, outputs = node.outputs, attrs = node.attributes ?? {};
    if (!isObj(inputs) || !isObj(outputs) || !isObj(attrs)) fail(`Node ${id}: inputs/outputs/attributes must be objects.`);
    if ("capability" in node) unsupported("capabilities/effects are not supported by the browser verifier");
    deps.set(id, new Set());
    if (op === "core.input") {
      if (Object.keys(inputs).length || Object.keys(attrs).length) fail(`Node ${id}: input takes no inputs or attributes.`);
      if (!sameKeys(outputs, ["value"])) fail(`Node ${id}: input outputs value only.`);
      const t = outputs.value;
      if (!SCALAR_TYPES.has(t)) {
        if (OTHER_TYPES.has(t)) unsupported(`input type ${t}`);
        fail(`Node ${id}: unsupported input type.`);
      }
      types.set(id, t);
      continue;
    }
    if (op === "core.const") {
      if (Object.keys(inputs).length) fail(`Node ${id}: const takes no inputs.`);
      if (!sameKeys(outputs, ["value"])) fail(`Node ${id}: const outputs value only.`);
      if (!sameKeys(attrs, ["value"])) fail(`Node ${id}: const requires exactly one value attribute.`);
      const t = outputs.value, v = attrs.value;
      if (t === "i32") {
        if (typeof v !== "number" || !Number.isSafeInteger(v) || BigInt(v) < I32_MIN || BigInt(v) > I32_MAX)
          fail(`Node ${id}: expected an i32 constant.`);
      } else if (t === "f64") {
        if (!(v instanceof F64 ? Number.isFinite(v.v) : Number.isSafeInteger(v))) fail(`Node ${id}: expected a finite numeric constant.`);
      } else if (t === "bool") {
        if (typeof v !== "boolean") fail(`Node ${id}: expected bool constant.`);
      } else if (OTHER_TYPES.has(t)) unsupported(`constant type ${t}`);
      else fail(`Node ${id}: unsupported constant type.`);
      types.set(id, t);
      continue;
    }
    if (!Object.hasOwn(OPS, op)) unsupported(`operation ${op}`);
    const [names] = OPS[op];
    if (!sameKeys(inputs, names)) fail(`Node ${id}: ${op} inputs must be exactly ${names}.`);
    if (!sameKeys(outputs, ["value"])) fail(`Node ${id}: ${op} must declare one output named value.`);
    if (Object.keys(attrs).length) fail(`Node ${id}: ${op} does not accept attributes.`);
    if (!SCALAR_TYPES.has(outputs.value)) {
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
  // Kahn's algorithm
  const remaining = new Map([...deps].map(([k, v]) => [k, v.size]));
  const dependents = new Map([...deps.keys()].map((k) => [k, []]));
  for (const [c, ps] of deps) for (const p of ps) dependents.get(p).push(c);
  const order = [];
  const ready = [...remaining].filter(([, n]) => n === 0).map(([k]) => k);
  while (ready.length) {
    const cur = ready.pop();
    order.push(cur);
    for (const c of dependents.get(cur)) {
      remaining.set(c, remaining.get(c) - 1);
      if (remaining.get(c) === 0) ready.push(c);
    }
  }
  if (order.length !== byId.size) fail(`Graph ${name}: dependency cycle detected.`);
  const outs = graph.outputs ?? {};
  if (!isObj(outs)) fail(`Graph ${name}: outputs must be an object.`);
  for (const [oname, ref] of Object.entries(outs)) {
    if (!oname.trim()) fail(`Graph ${name}: output names must be non-empty.`);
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
  return { byId, order, types, outs, contracts };
}

// ---- execution (BigInt so i32 multiplication cannot lose precision) ------------------------
function execute(graph, info, provided) {
  const { byId, order, types, outs, contracts } = info;
  if (!isObj(provided)) fail("Inputs must be an object.");
  const declared = [...byId].filter(([, n]) => n.op === "core.input").map(([id]) => id);
  for (const k of Object.keys(provided)) if (!declared.includes(k)) fail(`Unknown input ${JSON.stringify(k)}.`);
  const val = new Map();
  for (const id of declared) {
    if (!(id in provided)) fail(`Node ${id}: missing input value.`);
    const v = provided[id], t = types.get(id);
    if (t === "bool") {
      if (typeof v !== "boolean") fail(`Node ${id}: input must be bool.`);
      val.set(id, v);
    } else if (t === "f64") {
      const n = v instanceof F64 ? v.v : v;
      if (typeof n !== "number" || !Number.isFinite(n)) fail(`Node ${id}: input must be f64.`);
      val.set(id, n);
    } else {
      if (typeof v !== "number" || !Number.isSafeInteger(v) || BigInt(v) < I32_MIN || BigInt(v) > I32_MAX)
        fail(`Node ${id}: input must be i32.`);
      val.set(id, BigInt(v));
    }
  }
  const checked = (r, id) => {
    if (r < I32_MIN || r > I32_MAX) fail(`Node ${id}: i32 overflow.`);
    return r;
  };
  const finite = (r, id) => {
    if (!Number.isFinite(r)) fail(`Node ${id}: floating-point result is not finite.`);
    return r;
  };
  for (const id of order) {
    const node = byId.get(id), op = node.op;
    if (op === "core.input") continue;
    if (op === "core.const") {
      const t = types.get(id), c = node.attributes.value;
      val.set(id, t === "bool" ? c : t === "f64" ? (c instanceof F64 ? c.v : c) : BigInt(c));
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
      case "core.i32.to_f64": r = Number(a[0]); break;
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
  }
  // Contracts are run-time checks: a failed one stops the run, so no valid receipt can exist for it.
  for (const id of contracts.requires) if (val.get(id) !== true) fail(`precondition failed: ${id}.`);
  for (const id of contracts.ensures) if (val.get(id) !== true) fail(`postcondition failed: ${id}.`);
  const result = {};
  for (const [oname, ref] of Object.entries(outs)) {
    const id = splitRef(ref, oname)[0], v = val.get(id);
    result[oname] = typeof v === "bigint" ? Number(v) : types.get(id) === "f64" ? new F64(v) : v;
  }
  return result;
}

// ---- public API -----------------------------------------------------------------------------
function parseReceipt(text) {
  JSON.parse(text); // reject invalid JSON before rewriting any number
  // JSON.parse cannot tell 1 from 1.0, so each float literal is tagged with an unguessable key first.
  const tag = globalThis.crypto.randomUUID();
  const marked = text.replace(/"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g, (t) => {
    if (t[0] === '"') return t;
    if (/[.eE]/.test(t)) return `{"${tag}":"${t}"}`;
    if (BigInt(t) > 2n ** 53n || BigInt(t) < -(2n ** 53n)) unsupported("integer outside the exact-number range");
    return t;
  });
  return JSON.parse(marked, (_, v) => (isObj(v) && Object.hasOwn(v, tag) ? new F64(Number(v[tag])) : v));
}

/** Verify a parsed receipt. Returns {status: "verified"|"failed"|"unsupported", problems, contracts}.
 *  status "verified" means REPRODUCES. `contracts` is "none" (unchecked), "holds" or "violated"; a
 *  "violated" receipt reproducibly shows the program's own ensure failing, it is not a success. */
export async function verifyReceipt(receipt) {
  const problems = [];
  let outcome = "none";
  try {
    const v2 = isObj(receipt) && receipt.format === FORMAT_V2;
    if (!isObj(receipt) || (receipt.format !== FORMAT && !v2)) return { status: "failed", problems: [`Not a ${FORMAT} or ${FORMAT_V2} receipt.`], contracts: "none" };
    for (const k of ["graph", "module", "inputs", "result", "digests", ...(v2 ? ["contracts"] : [])])
      if (!(k in receipt)) return { status: "failed", problems: [`Missing field ${k}.`], contracts: "none" };
    if (!v2 && "contracts" in receipt) return { status: "failed", problems: ["A 0.1 receipt cannot carry contract verdicts."], contracts: "none" };
    const d = receipt.digests;
    if (!isObj(d)) return { status: "failed", problems: ["'digests' must be an object."], contracts: "none" };
    for (const k of ["module", "inputs", "result", ...(v2 ? ["contracts"] : [])])
      if (d[k] !== (await digest(receipt[k]))) problems.push(`Digest mismatch for ${k}.`);
    const mod = receipt.module;
    if (!isObj(mod) || mod.format !== "nova.graph/0.1") fail("Unsupported or missing module format.");
    onlyKnown(mod, MODULE_KEYS, "module");
    onlyKnown(receipt, RECEIPT_KEYS, "receipt");
    if (!Array.isArray(mod.graphs) || !mod.graphs.length) fail("Module must contain a non-empty graphs array.");
    if (mod.graphs.length > MAX_GRAPHS) fail("Too many graphs.");
    const infos = new Map();
    for (const g of mod.graphs) {
      const info = validateGraph(g);
      if (infos.has(g.name)) fail(`Duplicate graph name ${g.name}.`);
      infos.set(g.name, [g, info]);
    }
    if (!infos.has(receipt.graph)) fail(`Unknown graph ${JSON.stringify(receipt.graph)}.`);
    const [g, info] = infos.get(receipt.graph);
    const declared = info.contracts.ensures;
    if (v2 && !declared.length) fail("A 0.2 receipt requires a graph with ensures.");
    if (!v2 && declared.length) fail("The graph has ensures; its receipt must be nova.receipt/0.2.");
    if (v2) {
      // Same transformation as the Python side: ensures become recorded verdicts (requires still abort).
      const outs2 = { ...info.outs };
      for (const id of declared) {
        const name = ENSURE_PREFIX + id;
        if (name in outs2) fail(`Output name ${JSON.stringify(name)} is reserved for contract verdicts.`);
        outs2[name] = `${id}.value`;
      }
      const got = execute(g, { ...info, outs: outs2, contracts: { requires: info.contracts.requires, ensures: [] } }, receipt.inputs);
      const verdicts = {};
      for (const id of declared) { verdicts[id] = got[ENSURE_PREFIX + id]; delete got[ENSURE_PREFIX + id]; }
      const holds = declared.every((id) => verdicts[id] === true);
      const block = { ensures: declared, verdicts, outcome: holds ? "holds" : "violated" };
      if (canonical(block) !== canonical(receipt.contracts)) problems.push("Contract verdicts do not reproduce in the browser verifier.");
      if (canonical(got) !== canonical(receipt.result)) problems.push("Result does not reproduce in the browser verifier.");
      outcome = problems.length ? "none" : block.outcome;
    } else {
      const got = execute(g, info, receipt.inputs);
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

/** Verify receipt text exactly as stored. f64 receipts need this entry point, not verifyReceipt. */
export async function verifyReceiptText(text) {
  let receipt;
  try {
    receipt = parseReceipt(text);
  } catch (e) {
    if (e instanceof Unsupported) return { status: "unsupported", problems: [e.message], contracts: "none" };
    return { status: "failed", problems: ["Receipt is not valid JSON."], contracts: "none" };
  }
  return verifyReceipt(receipt);
}
