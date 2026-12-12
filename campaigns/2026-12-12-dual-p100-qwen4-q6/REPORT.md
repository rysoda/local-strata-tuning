# Dual P100 Qwen4 UD-Q6_K_XL tuning

Status: **complete**. Native Q6: **original preset restored; Startup unchanged**.

Qwen4 GGUF, 256K, int8 KV, full routing, high default effort, CPU vision, Q8_0 PLE, Windows CUDA 12 engine 0.1.77 / Control 0.1.78. Both P100s at PCIe 3 x8. [Research and selection criteria](PLAN.md).

| Run | Decode tok/s | 16K-target prefill tok/s | Split layer | Smokes | Min free MiB GPU0/1 | Status |
|---|---:|---:|---:|---|---|---|
| default | 69.31 | 951.17 | 21 | — | 1275/1429 | complete |
| prefill-pipe | 65.67 | 947.19 | 21 | — | 1285/1437 | complete |
| split-20 | 65.05 | 930.76 | 20 | — | 1285/1431 | complete |
| mtp-2 | 66.79 | 947.94 | 21 | — | 1289/1441 | complete |
| mtp-4 | 72.73 | 952.57 | 21 | — | 1271/1423 | complete |
| prefill-8192 | 75.05 | 799.50 | 21 | — | 1276/1428 | complete |
| reserve-1024 | 71.90 | 956.68 | 21 | — | 1029/1181 | complete |
| pipeline-2 | 79.91 | 950.17 | 21 | — | 1319/1473 | complete |
| combined | 79.77 | 955.41 | 21 | — | 1289/1447 | complete |
| ref-a | 72.86 | 977.51 | 21 | 7/7 | 1262/1414 | complete |
| candidate-a | 70.57 | 980.53 | 21 | — | 1275/1433 | complete |
| candidate-b | 78.96 | 953.40 | 21 | 7/7 | 1289/1447 | complete |
| ref-b | 71.64 | 953.94 | 21 | — | 1285/1435 | complete |

Selected **ref-a**. Confirmation reference mean of run medians: **72.25 decode / 965.73 prefill tok/s**.
Challenger `combined`: **74.76 / 966.97 tok/s** (+3.5% / +0.1%).
Longest recall actual API tokens: `{'ref-a': 230108, 'candidate-b': 230108}`.

Manual profile: `qwen4-ud-q6-dual-p100-tuned-256k`. Stop the already-running server on 8080 before using it. In PowerShell:

```powershell
$env:STRATA_NO_PRESET="1"
strata serve --profile qwen4-ud-q6-dual-p100-tuned-256k --host 127.0.0.1 --port 8080
```

No Startup or default changes.

Actual prefill tokens: 11,977–12,261. Maximum reported reuse: 0.

Quick screens are descriptive, not significance claims. Structured output/tool/needle smokes are not comprehensive quality equivalence. Generated code is not executed.
