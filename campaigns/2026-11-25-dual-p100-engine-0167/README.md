# Dual P100 engine 0.1.67 upgrade and tuning

[Campaign index](../../README.md) · [Report](REPORT.md) · [Selected arguments explained](SETTINGS.md) · [Every run](RESULTS.md) · [Release-by-release review](RELEASE_REVIEW.md) · [Plan](PLAN.md) · [Work log](NOTES.md) · [Manifest](manifest.json)

**Complete: 16 valid benchmarks, quality checks and native deployment verified.** Selected: engine **0.1.67 CUDA12 / Control 0.1.68**, original **24/24 trimmed split + pipeline2 + MTP-last**, plus **`--prefill-pipe 1`** and spread prompt checkpoints. IQ3_S target weights, **262144 context**, int8 KV, full experts, reasoning and reserves640/896MiB retained.

| Nearby full-quality reference → selected | Old engine0.1.59 | New engine0.1.67 + chunking | Change |
|---|---:|---:|---:|
| Decode tok/s | 50.03 | 50.08 | Essentially unchanged |
| Prefill tok/s | 345.24 | 420.11 | **+21.7%** |

Selected figures are means of two confirmation per-run medians. Against the nearby new-engine-only reference, prefill improves **7.5%**; observed decode is3.7%lower but unresolved with stochastic quick samples. Do not advertise the56.51discovery decode maximum or initial+14%decode screen as confirmed. Candidate decode confirmations47.89/52.28; repeat prefill420.05/420.16. See report for all samples/limits and the decode-first alternative.

New-engine reference and candidate each **7/7** functional/tool/recall smokes, including **230146 actual prompt tokens**. Candidate prefix-reuse **2/2**, second request reuses22272tokens. Generated code never executed. This is not comprehensive quality equivalence or statistical significance. Long-context stress reaches80°Cand software thermal limiting; timed benchmarks were unthrottled. Cooling remains a limitation.

All eight intervening release notes and inline patches reviewed. Relevant native prefill, fused expert/CPU, MTP cache-accounting and long-context fixes motivated a small parameter plan, not a broad sweep. Most headline newer-GPU/other-model speedups do not apply to these P100s. No precision conversion, routing approximation, context cut or model change.

## Launch and privacy

Scientific ready profile: [Run-Dual-P100-0167-Tuned.cmd](../../launchers/Run-Dual-P100-0167-Tuned.cmd), or validate without launching:

`python tools/launch.py 2026-11-25-dual-p100-engine-0167 --check`

This scientific launcher is **localhost/no projection**, refuses an occupied8080and disables saved presets. Normal PowerShell **`strata launch`** now loads this engine/tuning through the native UI/default preset, retaining LAN/usual key/existing projection. [Deployment and rollback](DEPLOYMENT.md). Projection results are separate and are not validated by the projection-free quality smokes. Old engine/profile/preset/Startup/default selector preserved privately for rollback; never publish `configs/private/`.

## Restart safety

`python campaigns/2026-11-25-dual-p100-engine-0167/scripts/run.py` prints state without starting anything. Explicit run IDs start only from a clean paused checkpoint; errors/incomplete evidence refuse resume. Windows lock, actual process/port checks, frozen inputs, unique IDs and per-run checkpoints prevent competing queues. STOP pauses between runs. Do not rerun preparation or clear state. Check actual processes/command lines, never old PIDs. Historical completed campaigns remain closed. State is durably **complete**; the supervisor exits without starting work, even when run IDs are supplied. Only the native user deployment remains running.
