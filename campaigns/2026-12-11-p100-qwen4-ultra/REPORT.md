# Qwen4 Ultra on Pascal

Campaign status: **running**.

Ultra `.strata`, Q8_0 PLE, 256K max context, int8 KV, full routing, high default effort, pictures and Loop off. Stock standalone `strata-q4-lite` 0.1.77 (CUDA 12), Control 0.1.78. [Research and selection criteria](PLAN.md).

Two Tesla P100 16 GiB TCC cards on PCIe 3 x8 are present; the standalone engine uses one. The 1080 Ti display card is excluded. No target precision, context or reasoning tradeoffs were tested.

| Run | Decode tok/s | 16K-target prefill tok/s | Smokes | GPU / min free MiB / peak °C | Status |
|---|---:|---:|---|---|---|
| default | — | — | — | 0 | benchmark-running |

BetterBench quick results are descriptive screens, not significance claims. Raw benchmark JSON retains all timings, errors and actual token counts. Smoke tests check structured answers, tools and recall, not comprehensive quality equivalence. Generated code is not executed.
