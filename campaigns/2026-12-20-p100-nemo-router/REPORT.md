# 256K router tests

Phase: complete; current: None. No automatic deployment.

Arm | Sampled tok/s | Output | MTP % | VRAM hit % | Short decode | 12K decode | BetterBench decode
---|---:|---:|---:|---:|---:|---:|---:
reference | 48.6154 | 1834 | 68.2569 | 61.6422 | 49.216 | 44.9016 | -
compact | 46.8167 | 1834 | 67.4886 | 60.5502 | 47.891 | 45.0434 | -
diagnostic | 38.1976 | 383 | 62.2881 | 65.0751 | - | - | -
depth2 | 44.6685 | 1834 | 49.7824 | 60.934 | 47.333 | 41.3078 | -
depth2-promo | 45.7779 | 1834 | 50.8801 | 65.3829 | 46.695 | 40.2701 | -
depth1-promo | 47.8446 | 1834 | 65.4644 | 68.4622 | 47.879 | 43.3197 | -
compact-repeat | 47.9788 | 1834 | 66.2738 | 61.892 | 47.972 | 44.774 | 52.413
reference-repeat | 47.3493 | 1834 | 64.7799 | 61.791 | 48.399 | 42.8186 | 51.643

Diagnostic forces stream synchronizations; exclude from speed comparisons. Raw responses are stored, never executed.

## Decision: retain the original Vision binary

Two sustained runs per binary averaged 47.98 tok/s original and 47.40 compact (−1.2%). Small improvement in the separate quick BetterBench decode median (51.64 to 52.41) conflicts with that result; prefill fell from 367.04 to 363.08. Each BetterBench arm had five decode and eight prefill measurements. Depth and promotion variants in the dual table used the compact binary. Short reasoning samples varied even between baseline repeats; exact equivalence is not established. The compact image tests at both depths and mock tool round trip passed. No near-limit test or deployment of the experimental binary. Peak sampled temperature was 76 C. Dual promotion reduced minimum available host memory from approximately 25 GiB to 6.5 GiB.

## One P100, original binary, 262144 fixed KV

| Settings | Sustained decode | 12K decode | VRAM hit | MTP accept |
|---|---:|---:|---:|---:|
| Profile, depth 1 | 35.75 | 36.31 | 20.86% | 64.87% |
| Profile, depth 2, promotion 3 cap 4 | 33.18 | 32.42 | 27.22% | 49.89% |

See [single checkpoint](state/single.json). Original depth 1 dual was 34% faster than single on the same coding request, with ~61.7% expert hits versus 20.9%. Fixed allocation left only 45/512 expert slots per layer on one card, versus the author's reported 75 with elastic allocation. Both single runs retained CPU vision. Linux uses another CPU and workload; this does not isolate Windows overhead. The 1834 measured generated tokens followed a 71-token prompt. Same seed does not guarantee identical token streams.

## Profiling

Original dual, 192 instrumented steps: 36.43 ms trunk verification, including 10.52 ms CPU wait, 8.67 ms GDP, 6.00 ms GPU MoE and 2.42 ms router. These are synchronization-heavy diagnostics, not additive speedup estimates. Prioritize cold-expert CPU execution and GDP kernels before further router work.
