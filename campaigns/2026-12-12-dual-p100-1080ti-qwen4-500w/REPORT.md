# GTX 1080 Ti helper at 500 W: small short-pair win, little mixed-load gain

**Complete screening; no deployment recommendation.** Every arm used board caps of **180 W / 180 W / 140 W**. A used two P100s, with the 1080 Ti display-only. B ran layers 0–5 on the 1080 Ti, 6–22 on P100 GPU0, and 23–39 plus the head on P100 GPU1. Qwen4 UD-Q6_K_XL engine 0.1.77/Control 0.1.78, exact same weights, two sessions, 262144 context setting, Q8_0 PLE, int8 KV, full routing, high effort, 4096 prefill, 32768 resident cells, 1280 MiB reserve, MTP depth 3 with no per-slot MTP override.

| Arm | Short pair aggregate tok/s | Mixed pair aggregate tok/s | Max sampled GPU-board total |
|---|---:|---:|---:|
| A1 dual P100 | 81.65 | 36.48 | 415.3 W |
| B1 plus 1080 Ti | 86.57 | 36.89 | 398.0 W |
| B2 plus 1080 Ti | 82.66 | 36.96 | 461.6 W |
| A2 dual P100 | 81.72 | 36.37 | 355.6 W |
| **A → B pooled means** | **81.68 → 84.61 (+3.6%)** | **36.42 → 36.92 (+1.4%)** | — |

Aggregate rate is total generated tokens divided by elapsed time from the first request to the last generated token. Each arm ran two pairs per scenario. Short requests were 49/50 prompt tokens without reported reuse. Mixed load sent the 10,458-token uncached prompt once the shorter stream began generating; the shorter prompt had 46 cached tokens on both setups. All timed streams consumed the 384-token generation limit as **reasoning tokens**; no visible answer TTFT was measured. These are decode and mixed-workload performance screens, not complete-answer timing.

| Pooled stream median | Dual P100 | +1080 Ti |
|---|---:|---:|
| Short pair, per-stream decode tok/s | 45.03 / 44.99 | 47.89 / 47.12 |
| Short pair, per-stream first generated token, s | 0.88 / 0.86 | 0.91 / 0.94 |
| Mixed pair, per-stream decode tok/s (short / long prompt) | 18.31 / 45.14 | 18.56 / 46.74 |
| Mixed pair, long prompt first generated token, s | 12.52 | 12.52 |

The extra GPU increased reported expert residency from **84% to 98%**. It had **2942 MiB** free after loading in both timed B runs. The measured PCIe host-to-device probe was about 3.1 GB/s on the x4 1080 Ti vs 6.3–6.4 GB/s on the x8 P100s. These facts do not separately establish the cause of the modest speed gain. Neither measured arm reached the 500 W total in sampled board telemetry. Peaks include startup and are not matched wall-power readings, energy efficiency, or PSU/transient validation.

Keep the dual-P100 configuration as the default. The modest short-pair gain varied across repeats (one B short pair was slower than both A runs), and mixed-load latency barely changed. No secondary BetterBench or functional/tool/near-capacity validation was run, so there is no deployment recommendation. The active QFN LAN service was restored, caps returned to **250 / 250 / 330 W**, and no Startup or launcher changes were made.

Raw evidence: [A1](results/A1.json) · [B1](results/B1.json) · [B2](results/B2.json) · [A2](results/A2.json) · [preflight](results/power-cap-preflight.json) · [checkpoint](state/queue-state.json). Run `python scripts/summarize.py` from this campaign for per-stream tokens, timings and overlap. Setup blocks and recovery are documented in the [work log](NOTES.md).
