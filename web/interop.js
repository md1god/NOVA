/**
 * NOVA JS/TS WebAssembly host binding (U6-4).
 *
 * Real Node/browser-compatible binding over NOVA-compiled WebAssembly bytes.
 * Ownership contract: input/output values are copied across the JS<->WASM
 * boundary (numbers/strings/arrays). No mutable host pointers are retained after
 * a call returns.
 * Error contract: invalid bindings throw; runtime execution returns a structured
 * result object (`ok`/`status`/`outputs`/`error`) so callers can handle errors
 * without exceptions.
 */

export const NOVA_JS_INTEROP_FORMAT = 'nova.js-interop/0.1';

export function validateBinding(binding) {
  if (!binding || typeof binding !== 'object') throw new Error('invalid binding: expected object');
  if (typeof binding.export !== 'string' || !binding.export) throw new Error('invalid binding: export required');
  if (typeof binding.signature !== 'string' || !binding.signature) throw new Error('invalid binding: signature required');
  if (binding.ownership !== undefined && !['copied', 'handle'].includes(binding.ownership)) {
    throw new Error('invalid binding: ownership must be copied|handle');
  }
  if (binding.error_mode !== undefined && !['throw', 'result'].includes(binding.error_mode)) {
    throw new Error('invalid binding: error_mode must be throw|result');
  }
  return true;
}

export function describeInterop() {
  return {
    format: NOVA_JS_INTEROP_FORMAT,
    status: 'complete',
    ownership: ['copied', 'handle'],
    errors: ['throw', 'result'],
    wasm: {
      abi: 'nova-wasm-export/0.1',
      exports: { entry: 'run', memory: 'memory', outputs: 'out{index}' },
      scalarTypes: ['i32', 'i64', 'u64', 'bool'],
      arrayTypes: ['f64[]'],
      status: '0=ok, non-zero=indexed site error',
    },
  };
}

function toBytes(wasmBytes) {
  if (wasmBytes instanceof Uint8Array) return wasmBytes;
  if (wasmBytes instanceof ArrayBuffer) return new Uint8Array(wasmBytes);
  if (ArrayBuffer.isView(wasmBytes)) return new Uint8Array(wasmBytes.buffer, wasmBytes.byteOffset, wasmBytes.byteLength);
  if (Array.isArray(wasmBytes)) return Uint8Array.from(wasmBytes);
  throw new Error('wasmBytes must be Uint8Array/ArrayBuffer/byte array');
}

export function decodeScalarOutput(valueStr, type) {
  if (typeof valueStr !== 'string') throw new Error('scalar output must be string');
  if (type === 'bool') {
    if (valueStr !== '0' && valueStr !== '1') throw new Error('invalid bool output');
    return valueStr === '1';
  }
  if (!/^-?\d+$/.test(valueStr)) throw new Error('invalid integer output');
  const n = BigInt(valueStr);
  if (type === 'i32') {
    if (n < -2147483648n || n > 2147483647n) throw new Error('i32 output out of range');
    return Number(n);
  }
  if (type === 'i64') {
    if (n < (-9223372036854775808n) || n > 9223372036854775807n) throw new Error('i64 output out of range');
    return valueStr;
  }
  if (type === 'u64') {
    // WASM ABI stores u64 in an i64 global; high-bit values arrive signed.
    if (n < (-9223372036854775808n) || n > 9223372036854775807n) throw new Error('u64 output out of range');
    const unsigned = n < 0n ? (n + 18446744073709551616n) : n;
    return unsigned.toString();
  }
  throw new Error(`unsupported output type: ${type}`);
}

function encodeScalarArg(value, type) {
  if (type === 'bool') {
    if (typeof value !== 'boolean' && value !== 0 && value !== 1) throw new Error('bool input must be boolean/0/1');
    return value === true || value === 1 ? 1 : 0;
  }
  if (type === 'i32') {
    const n = typeof value === 'bigint' ? Number(value) : Number(value);
    if (!Number.isInteger(n) || n < -2147483648 || n > 2147483647) throw new Error('i32 input out of range');
    return n;
  }
  if (type === 'i64') {
    const n = typeof value === 'bigint' ? value : BigInt(value);
    if (n < (-9223372036854775808n) || n > 9223372036854775807n) throw new Error('i64 input out of range');
    return n;
  }
  if (type === 'u64') {
    const n = typeof value === 'bigint' ? value : BigInt(value);
    if (n < 0n || n > 18446744073709551615n) throw new Error('u64 input out of range');
    // Stored as i64 in wasm ABI.
    return n > 9223372036854775807n ? n - 18446744073709551616n : n;
  }
  throw new Error(`unsupported input type: ${type}`);
}

function decodeF64Array(output, memory) {
  if (!output || typeof output !== 'object') throw new Error('f64[] output must be object');
  if (output.type !== 'f64[]' || !Number.isInteger(output.length) || output.length < 0 || typeof output.data !== 'string') {
    throw new Error('invalid f64[] output shape');
  }
  const raw = Buffer.from(output.data, 'base64');
  if (raw.length !== output.length * 8) throw new Error('invalid f64[] output byte length');
  const view = new Float64Array(raw.buffer, raw.byteOffset, output.length);
  return Array.from(view);
}

export function instantiateNovaWasm(wasmBytes) {
  const bytes = toBytes(wasmBytes);
  const mod = new WebAssembly.Module(bytes);
  const inst = new WebAssembly.Instance(mod, {});
  return inst;
}

export function runNovaProgram(program, inputs = {}) {
  if (!program || typeof program !== 'object') throw new Error('program must be object');
  const wasmBytes = typeof program.wasmBase64 === 'string'
    ? Uint8Array.from(Buffer.from(program.wasmBase64, 'base64'))
    : toBytes(program.wasmBytes ?? program.wasm);
  const params = Array.isArray(program.params) ? program.params : [];
  const outputs = Array.isArray(program.outputs) ? program.outputs : [];
  const sites = Array.isArray(program.sites) ? program.sites : [];
  const entry = typeof program.graph === 'string' && program.graph ? program.graph : (program.entry || 'main');

  const inst = instantiateNovaWasm(wasmBytes);
  const args = [];
  for (const [name, type] of params) {
    if (!(name in inputs)) throw new Error(`missing input: ${name}`);
    const value = inputs[name];
    if (type === 'f64[]') {
      if (!Array.isArray(value)) throw new Error(`f64[] input ${name} must be array`);
      const buf = Buffer.alloc(value.length * 8);
      for (let i = 0; i < value.length; i++) buf.writeDoubleLE(Number(value[i]), i * 8);
      // This simplified path only supports programs compiled with no linear-memory pointer args.
      // Nova WASM array ABI uses memory+pointer+len; callers should use runNovaWasmJob for that.
      throw new Error('f64[] params require runNovaWasmJob with memory plan');
    } else {
      args.push(encodeScalarArg(value, type));
    }
  }

  const run = inst.exports[entry] || inst.exports.run || inst.exports.main;
  if (typeof run !== 'function') {
    return { ok: false, status: -1, error: { message: `missing export: ${entry}`, code: 'nova.js.missing_export', category: 'binding' } };
  }
  let status;
  try {
    status = Number(run(...args));
  } catch (e) {
    return { ok: false, status: -1, error: { message: String(e && e.message || e), code: 'nova.js.runtime_error', category: 'runtime' } };
  }
  if (status !== 0) {
    const site = sites[status - 1] || { message: `non-zero wasm status ${status}`, code: 'nova.wasm.error', category: 'execution' };
    return { ok: false, status, error: { message: site.message, code: site.code, category: site.category, wasm_status: status } };
  }
  const decoded = {};
  for (let i = 0; i < outputs.length; i++) {
    const [name, type] = outputs[i];
    if (type === 'f64[]') {
      const ptr = Number(inst.exports[`out${i}_ptr`].value);
      const len = Number(inst.exports[`out${i}_len`].value);
      const raw = Buffer.from(new Uint8Array(inst.exports.memory.buffer, ptr, len * 8));
      decoded[name] = decodeF64Array({ type: 'f64[]', length: len, data: raw.toString('base64') }, inst.exports.memory);
    } else {
      const global = inst.exports[`out${i}`];
      if (!global || typeof global.value === 'undefined') {
        return { ok: false, status: -1, error: { message: `missing output global out${i}`, code: 'nova.js.missing_output', category: 'binding' } };
      }
      decoded[name] = decodeScalarOutput(String(global.value), type);
    }
  }
  return { ok: true, status: 0, outputs: decoded };
}

/**
 * Low-level job runner matching nova.wasm Python batch payload shape.
 * program: { wasmBase64, types, args, outs, sites? }
 * types/args are positional inputs; outs are output types.
 */
export function runNovaWasmJob(job) {
  if (!job || typeof job !== 'object') throw new Error('job must be object');
  const wasmBytes = Uint8Array.from(Buffer.from(job.wasmBase64 || job.wasm, 'base64'));
  const types = Array.isArray(job.types) ? job.types : [];
  const argsIn = Array.isArray(job.args) ? job.args : [];
  const outs = Array.isArray(job.outs) ? job.outs : [];
  const sites = Array.isArray(job.sites) ? job.sites : [];
  const inst = instantiateNovaWasm(wasmBytes);
  const args = [];
  for (let i = 0; i < types.length; i++) {
    const type = types[i];
    const value = argsIn[i];
    if (type === 'f64[]') {
      const raw = Buffer.from(value.data, 'base64');
      if (raw.length !== value.length * 8) throw new Error('invalid f64[] input byte length');
      new Uint8Array(inst.exports.memory.buffer, value.pointer, raw.length).set(raw);
      args.push(value.pointer, value.length);
    } else {
      args.push(encodeScalarArg(value, type));
    }
  }
  const status = Number(inst.exports.run(...args));
  if (status !== 0) {
    const site = sites[status - 1] || { message: `non-zero wasm status ${status}`, code: 'nova.wasm.error', category: 'execution' };
    return { ok: false, status, error: { message: site.message, code: site.code, category: site.category, wasm_status: status } };
  }
  const outputs = outs.map((t, i) => {
    if (t === 'f64[]') {
      const pointer = Number(inst.exports[`out${i}_ptr`].value);
      const length = Number(inst.exports[`out${i}_len`].value);
      const raw = Buffer.from(new Uint8Array(inst.exports.memory.buffer, pointer, length * 8));
      return { type: 'f64[]', length, data: raw.toString('base64'), value: decodeF64Array({ type: 'f64[]', length, data: raw.toString('base64') }) };
    }
    return decodeScalarOutput(String(inst.exports[`out${i}`].value), t);
  });
  return { ok: true, status, outputs };
}
