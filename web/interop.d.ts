/** NOVA JS/TS/WASM interop binding surface (U6-4). */

export type NovaOwnership = 'copied' | 'handle';
export type NovaErrorMode = 'throw' | 'result';
export type NovaScalarType = 'i32' | 'i64' | 'u64' | 'bool';
export type NovaValueType = NovaScalarType | 'f64[]';

export interface NovaBinding {
  export: string;
  signature: string;
  ownership?: NovaOwnership;
  error_mode?: NovaErrorMode;
}

export interface NovaInteropDescriptor {
  format: 'nova.js-interop/0.1';
  status: 'complete' | 'partial';
  ownership: NovaOwnership[];
  errors: NovaErrorMode[];
  wasm: {
    abi: 'nova-wasm-export/0.1';
    exports: { entry: string; memory: string; outputs: string };
    scalarTypes: NovaScalarType[];
    arrayTypes: ['f64[]'];
    status: string;
  };
}

export interface NovaProgram {
  wasmBase64?: string;
  wasmBytes?: Uint8Array | ArrayBuffer | number[];
  wasm?: Uint8Array | ArrayBuffer | number[];
  graph?: string;
  entry?: string;
  params: Array<[string, NovaValueType]>;
  outputs: Array<[string, NovaValueType]>;
  sites?: Array<{ message: string; code: string; category: string }>;
}

export interface NovaF64ArrayArg {
  pointer: number;
  length: number;
  data: string;
}

export interface NovaWasmJob {
  wasmBase64?: string;
  wasm?: string;
  types: NovaValueType[];
  args: Array<number | string | boolean | bigint | NovaF64ArrayArg>;
  outs: NovaValueType[];
  sites?: Array<{ message: string; code: string; category: string }>;
}

export interface NovaBindingError {
  message: string;
  code: string;
  category: string;
  wasm_status?: number;
}

export interface NovaRunResult<T = Record<string, unknown> | unknown[]> {
  ok: boolean;
  status: number;
  outputs?: T;
  error?: NovaBindingError;
}

export declare const NOVA_JS_INTEROP_FORMAT: 'nova.js-interop/0.1';
export declare function validateBinding(binding: NovaBinding): boolean;
export declare function describeInterop(): NovaInteropDescriptor;
export declare function decodeScalarOutput(valueStr: string, type: NovaScalarType): number | boolean | string;
export declare function instantiateNovaWasm(wasmBytes: Uint8Array | ArrayBuffer | ArrayLike<number>): WebAssembly.Instance;
export declare function runNovaProgram(program: NovaProgram, inputs?: Record<string, unknown>): NovaRunResult<Record<string, unknown>>;
export declare function runNovaWasmJob(job: NovaWasmJob): NovaRunResult<unknown[]>;
