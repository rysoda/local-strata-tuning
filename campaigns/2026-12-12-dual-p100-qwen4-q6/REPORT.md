# Dual P100 Qwen4 UD-Q6_K_XL tuning

Status: **running**. Native Q6: **isolated tests; original temporarily stopped**.

Qwen4 GGUF, 256K, int8 KV, full routing, high default effort, CPU vision, Q8_0 PLE, Windows CUDA 12 engine 0.1.77 / Control 0.1.78. Both P100s at PCIe 3 x8. [Research and selection criteria](PLAN.md).

| Run | Decode tok/s | 16K-target prefill tok/s | Split layer | Smokes | Min free MiB GPU0/1 | Status |
|---|---:|---:|---:|---|---|---|

Quick screens are descriptive, not significance claims. Structured output/tool/needle smokes are not comprehensive quality equivalence. Generated code is not executed.
