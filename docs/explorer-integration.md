# Explorer ↔ NOVA observation interoperability

**Status:** Experimental archive contract, v0.1. Not part of the executable NOVA Core Graph.

Explorer integrates with NOVA through an adapter at
[`MDM1.org/Explorer/research/nova-bridge.js`](https://github.com/md1god/MDM1.org/blob/main/Explorer/research/nova-bridge.js).
The adapter stores experiment records in Explorer's existing per-project `reports` store and can export a portable JSON archive.

## Why this is separate from NOVA-IR

The current NOVA v0.1 interpreter validates and executes a small typed graph of constants, checked i32 arithmetic, comparisons, and boolean selection. It does not execute arbitrary sensor streams, audio, model activations, or scientific observations.

For that reason, this integration uses a distinct archive envelope:

- Observation record: `NOVA-OBS/0.1`
- Project archive: `NOVA-OBS-ARCHIVE/0.1`

These formats are **data interchange**, not NOVA programs. They must not be passed to the current `nova` CLI as executable modules.

## Observation record

A record contains:

| Field | Purpose |
| --- | --- |
| `id` | Stable record identifier |
| `format` | `NOVA-OBS/0.1` |
| `kind` | Observation, discovery result, or another declared experiment kind |
| `modality` | One or more measured modalities, e.g. audio or electrical |
| `title`, `observedAt` | Human-facing label and observation time |
| `source` | Device, subject, sensor, or originating process |
| `conditions` | Recorded environmental and experimental conditions |
| `raw` | Preserved JSON data or a reference to an external file |
| `measurements` | Derived measurements, kept separate from raw data |
| `hypothesis`, `analysis` | Interpretations explicitly marked as hypotheses/analysis |
| `references`, `tags`, `limitations` | Provenance, retrieval, and epistemic limits |
| `provenance` | Model, provider, algorithm, version, and execution metadata |

The archive contains `format`, `formatVersion`, `producer`, `project`, `exportedAt`, `recordCount`, `observations`, and a `compatibility` declaration.

## Data and safety rules

1. Preserve measured values and source metadata; do not silently normalize or rewrite raw observations.
2. Keep raw observations, derived measurements, and hypotheses in separate fields.
3. A stored hypothesis is not evidence or a verified conclusion.
4. A numeric vector has no universal semantic meaning by itself. This archive does not assign meanings to arbitrary numbers or claim to remove the need for physical data encoding.
5. Records are JSON-only and limited to 1 MiB each in the current Explorer adapter. Large media belongs in the project's file workspace; store a stable file reference and relevant metadata in the record.
6. Project isolation is enforced by Explorer's `projectId` store partition. Existing Explorer sync and privacy settings govern persistence and sync.
7. Do not include API keys, credentials, or unnecessary personal data in observation payloads.

## Current integration behavior

- Explorer automatically archives multi-model discovery runs.
- Explorer archives acoustic measurements from the resonance experiment and the corresponding model analysis.
- The project Reports view lists NOVA observation records separately from ordinary generated reports.
- Explorer exports a `NOVA-OBS-ARCHIVE/0.1` JSON file for later analysis.
- The adapter can be configured with Explorer's already-open store via `configureStore(store)`.

## Not implemented yet

- A typed tensor/stream operation package for NOVA Core.
- Cross-model latent-state alignment or direct activation exchange.
- A universal semantic space shared by humans, models, animals, plants, or physical systems.

## NOVA-side reader

`nova-obs ARCHIVE.json` (`src/nova/obs.py`) validates an export: exact fields, record count, unique ids, size and depth limits, finite numbers, no duplicate keys. It executes nothing, and a valid file is not evidence that its contents are true or authentic. The fixture `tests/fixtures/explorer-archive.json` is produced by Explorer's own exporter (`tools/make_obs_fixture.js`).

Next step: only after a separate typed operation contract is specified should any observation be converted into a typed graph.
