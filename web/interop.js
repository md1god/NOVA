/**
 * NOVA JS/WASM interop scaffold (U6-4).
 * Real host bridge requires generated bindings; this exports a minimal contract.
 */
export function validateBinding(binding) {
  if (!binding || !binding.export || !binding.signature) throw new Error('invalid binding');
  return true;
}

export function describeInterop() {
  return { format: 'nova.js-interop/0.1', status: 'partial', ownership: ['copied', 'handle'], errors: ['throw', 'result'] };
}
