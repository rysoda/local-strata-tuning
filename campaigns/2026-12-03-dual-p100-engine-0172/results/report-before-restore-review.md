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

Queue: **error**. Native deployment: **restore/verification needs review**.
