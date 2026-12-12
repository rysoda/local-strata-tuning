# QFN at 600 W: no throughput gain over 500 W

**Complete screening; no deployment.** Qwen3.8-Flash-Next IQ3_S, Windows CUDA12 engine 0.1.72 and Control 0.1.78. Both arms used the same two-slot 8/20/20 layer placement: GTX 1080 Ti first, P100 GPU0 second, P100 GPU1 as Main. The native projection, full routing, int8 KV/32768 resident cells, 262144 context, CPU vision, QFN reasoning defaults and MTP depth 4 were held fixed. The engine reported inherited `--pipeline-windows 2` inactive with batch slots in all four runs. Display-card free VRAM after load was 1690–2237 MiB.

| Arm | Short pair aggregate tok/s | Mixed pair aggregate tok/s | Mixed sampled GPU-board total mean / peak |
|---|---:|---:|---:|
| A1 180/180/140 W | 46.37 | 17.48 | 284.3 / 473.5 W |
| B1 200/200/200 W | 40.22 | 17.09 | 296.7 / 458.5 W |
| B2 200/200/200 W | 46.77 | 17.87 | 297.8 / 432.6 W |
| A2 180/180/140 W | 46.40 | 17.41 | 283.2 / 384.1 W |
| **500 W → 600 W pooled** | **46.38 → 43.49 (−6.2%)** | **17.44 → 17.48 (+0.2%)** | **283.7 / 473.5 → 297.3 / 458.5 W** |

One 600 W short repeat matched the 500 W repeats; the other was slower. These results don't establish that more power caused a slowdown, but they show no reliable gain. Mixed long-prompt median time to first generated token was **29.62 → 28.55 s** (1.07 s faster), with virtually unchanged aggregate throughput. The higher caps used **13.5 W more average sampled board power** in mixed load; single highest samples were variable and do not establish wall power. No previous wall-meter result was reused as a QFN measurement.

Short prompts were 80/79 actual tokens, uncached; in mixed pairs the short prompt had 75 reused tokens and the long prompt 10,488 uncached tokens. All streams hit a 384-token generation cap, with variable reasoning/visible-token proportions. Not a complete-answer benchmark. No BetterBench, functional-tool, or near-capacity tests. Both arms used all three cards; this test does not answer whether the 1080 Ti beats dual P100s for QFN. Keep the existing default rather than raise caps on this evidence.

Verified original **250/250/330 W** after cleanup and Strata offline as found. No launcher, preset, or Startup changes. [A1](results/A1.json) · [B1](results/B1.json) · [B2](results/B2.json) · [A2](results/A2.json) · [checkpoint](state/queue-state.json).
