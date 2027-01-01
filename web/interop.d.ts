/** NOVA JS/TS/WASM interop binding surface (U6-4). */
export interface NovaBinding {
  export: string;
  signature: string;
  ownership: 'copied' | 'handle';
  error_mode: 'throw' | 'result';
}

export interface NovaInteropDescriptor {
  format: 'nova.js-interop/0.1';
  status: string;
  ownership: string[];
  errors: string[];
}

export declare function validateBinding(binding: NovaBinding): boolean;
export declare function describeInterop(): NovaInteropDescriptor;
