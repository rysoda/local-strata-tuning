# Engine 0.1.67 vs 0.1.72

Projection-free, otherwise matched dual P100 24/24 split, IQ3_S, 256K, full routing, int8 KV, MTP. Same Control 0.1.72 and BetterBench 0.6.1.

| Run | Engine | Decode tok/s | Prefill tok/s | Quality |
|---|---|---:|---:|---|
| old-a | 0.1.67 | 45.86 | 419.82 | — |
| new-a | 0.1.72 | 48.66 | 416.54 | — |
| new-b | 0.1.72 | 54.66 | 419.12 | 7/7 |
| old-b | 0.1.67 | 52.24 | 420.07 | 7/7 |

Means of the two per-run medians per arm:
- Decode: 49.05 → 51.66 tok/s (+5.3%).
- Prefill: 419.95 → 417.83 tok/s (-0.5%).

Quick runs are screening; compare the two individual medians per engine before attributing small differences. Smoke checks are not comprehensive quality equivalence. No projection-enabled performance or quality claim.

Queue: **complete**. The benchmark supervisor restored native 0.1.67 before the later deployment below.

## Native deployment

At the user's request, switched the native default to **engine 0.1.72 CUDA12**. Only the executable path changed in the installed model base and native runtime; the preset, Startup, existing projection, model/settings and API key were retained (`last_used` is updated by native launch). Actual executable, effective arguments, authenticated model listing and authenticated chat verified. The service remains running. This was a deployment smoke check, not a projection-enabled performance or quality comparison. [Switch evidence](results/native-0172-switch-20261203-135055.json).

Rollback if needed: stop the verified `Dual P100 Tuned 256K` native deployment, restore `installed.json` and `native-runtime.json` from the private `before-native-0172-20261203-135055/` backup to their original installed/runtime paths, then run `strata launch` and verify the actual executable. Do not copy the backup into shareable configs.
