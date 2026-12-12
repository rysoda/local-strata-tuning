# QFN at 500 W: the 1080 Ti helps short pairs, not mixed throughput

**Complete screening; no deployment.** Both arms used **180/180/140 W** board caps. A ran the two P100s at their native 24/24 split and left the GTX 1080 Ti display-only. B ran 8/20/20 on GTX 1080 Ti/P100/P100. The first-stage reserve was 640 MiB on the P100 and 1600 MiB on the display GPU; this compares usable setups, not GPU count at identical reserve. The later reserve remained 896 MiB.

QFN IQ3_S, Windows CUDA12 engine 0.1.72 and Control 0.1.78. Both arms retained 262144 context, int8 KV/32768 cells, full routing, inherited projection and reasoning, CPU vision, and MTP depth 4 with no per-slot override. Effective stage ranges and two slots on each inference GPU were checked. The inherited pipeline-windows option is inactive with batch slots.

| Arm | Short pair aggregate tok/s | Mixed pair aggregate tok/s | Short GPU-board draw mean | Mixed GPU-board draw mean |
|---|---:|---:|---:|---:|
| A1 dual P100 | 41.51 | 17.39 | 233.1 W | 239.1 W |
| B1 plus 1080 Ti | 46.40 | 17.47 | 295.5 W | 282.9 W |
| B2 plus 1080 Ti | 46.53 | 17.38 | 305.8 W | 267.1 W |
| A2 dual P100 | 41.41 | 17.31 | 242.0 W | 240.0 W |
| **A → B pooled** | **41.46 → 46.47 (+12.1%)** | **17.35 → 17.42 (+0.4%)** | **237.6 → 300.6 W** | **239.5 → 274.9 W** |

The short-pair gain repeated. Mixed long-prompt median time to first generated token worsened from **28.13 to 29.67 s** despite higher decode rate after the long request started streaming. Short per-stream median decode rates were **24.70 / 24.67 → 28.75 / 26.09 tok/s**; mixed were **8.72 / 24.00 → 8.74 / 26.88 tok/s** for the short/long stream. The three-card setup drew more sampled GPU-board power in both workloads despite matching nominal caps. No matched AC wall power or PSU conclusion.

Four pairs per workload and topology. Short prompts were 80/79 actual tokens without reuse. In mixed pairs the short prompt had 75 reused tokens and the long prompt 10,488 uncached tokens. All completions hit the 384-token cap; reasoning/visible-token proportions varied. These are descriptive screens, not finished-answer timing or quality equivalence. No BetterBench, functional/tool, or near-capacity validation. No default change recommended from this result alone.

Verified original **250/250/330 W** and Strata offline as found; no launcher, preset, or Startup changes. [Comparison table](../../README.md#two-chat-gpu-comparison) · [A1](results/A1.json) · [B1](results/B1.json) · [B2](results/B2.json) · [A2](results/A2.json) · [checkpoint](state/queue-state.json).
