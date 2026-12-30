# U11-1 — Scientific numerics and deterministic signal helpers

**Status: partial implementation.** The repository contains a library layer for units/uncertainty, checked f64 numeric and matrix operations, X-3 tensor/stream descriptors, and this change adds bounded FIR convolution. These helpers are not all Core graph operations; the signal functions below remain library-only.

## 1. Existing scientific layer

| Area | Existing surface | Boundary |
|---|---|---|
| Units and dimensions | `src/nova/units.py`: seven SI base dimensions, Unit conversion, Quantity arithmetic | Library layer only; not Core value types or registered graph operations. |
| Uncertainty | `Measurement` / `Uncertainty`: absolute standard uncertainty and first-order independent-error propagation | Correlated uncertainty, distributions and higher-order propagation are not modelled. |
| Numeric/linear algebra | `src/nova/numeric.py`: finite f64 arithmetic, arrays, dot/transpose/matmul, statistics and seeded resampling | Pure deterministic operations use the declared f64 and resource contracts. |
| Tensor and stream | `src/nova/tensor.py`: `nova.tensor-descriptor/0.1`, bounded rank/cell count, OBS numeric extraction, window mean/sum | Library layer; no automatic archive-to-executable-graph conversion. |

## 2. New FIR library contract

`src/nova/signal.py` implements `fir_filter(samples, coefficients, mode=...)` and `moving_average(samples, window, mode=...)`.

- Inputs are finite f64 values supplied as bounded lists/tuples. Booleans and non-finite values are rejected.
- Samples are rounded to f64 first, then treated as exact binary rationals during convolution accumulation. Each output is rounded once to f64; non-finite overflow and non-zero underflow are rejected.
- The FIR work budget is `len(samples) * len(coefficients) <= 2,000,000`; the signal, kernel and result lengths are separately bounded.
- `full` returns all zero-extended convolution positions (`n + m - 1`).
- `same` returns `n` outputs, center-cropped from `full` beginning at `floor((m - 1) / 2)`; this explicit convention matters for even-sized kernels.
- `valid` returns only complete-overlap positions (`max(n - m + 1, 0)`).
- No implicit coefficient normalization or unit conversion occurs. `moving_average` constructs a uniform `1/window` f64 coefficient vector and delegates to FIR.

## 3. Determinism and failure rules

The module uses exact `Fraction` accumulation over the already-rounded binary64 inputs, then performs one explicit f64 conversion per result. The result order is fixed by the discrete convolution index. Invalid values fail with validation errors; resource exhaustion fails with `LIMIT_EXCEEDED`/resource category. The operation does not access the filesystem, network, host clock, random state, or device.

## 4. Not implemented

- No FFT/IFFT, complex spectrum format, IIR filter, spectral windows, audio decoding or frequency analysis.
- No Core registry/validator/interpreter/compiled backend operation for these signal helpers.
- No GPU/accelerator kernel, real-time streaming device adapter, or cross-backend bitwise conformance suite.
- Units/uncertainty remain library values; they are not automatically attached to tensor descriptors or graph values.
- Uncertainty propagation assumes independent errors and first-order linearization.

U11-1 remains partial. Do not report full scientific-computing coverage from this library slice.
