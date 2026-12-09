# Qwen engine 0.1.72 vs 0.1.73

Projection-free, dual P100 24/24 split, IQ3_S, 256K, full routing, int8 KV and MTP. Fixed Control 0.1.78 and BetterBench 0.6.1.

| Run | Engine | Option | Decode tok/s | Prefill tok/s | Quality |
|---|---|---|---:|---:|---|
| old-a | 0.1.72 | inherited | 54.23 | 419.94 | — |
| new-a | 0.1.73 | inherited | 47.74 | 419.01 | — |
| new-b | 0.1.73 | inherited | 52.73 | 418.74 | 7/7 |
| old-b | 0.1.72 | inherited | 53.49 | 419.53 | 7/7 |
| pipe-off | 0.1.73 | pipe-off | 45.83 | 388.43 | — |
| windows-1 | 0.1.73 | windows-1 | 41.2 | 418.79 | — |

Engine-only means (two run medians each):
- Decode: 53.86 → 50.24 tok/s (-6.7%).
- Prefill: 419.73 → 418.87 tok/s (-0.2%).

Recommendation: **0.1.72 / inherited**. Tested new selection versus old: decode -6.7%, prefill -0.2%.

Quick runs are screening, not proof of significance. Smoke checks are not comprehensive quality equivalence. The native projection is kept separate; no projection-enabled performance claim. Raw JSON retains token counts and sample timings.

Queue: **complete**. Native deployment: **older engine retained; startup unchanged and service left offline as found**.
