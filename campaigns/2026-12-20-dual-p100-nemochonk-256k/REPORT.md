# Dual P100 NemoChonk 256K — results

**Complete; deployment checks passed.** 31 completed owned runs.

All inference arms use native Windows CUDA, two Tesla P100s, 262,144-token fixed KV, the same UD-Q8_K_XL weights and 1080 Ti excluded. MTP settings vary. Engine-owned timings in the screening table are not interchangeable with BetterBench client timings.

## BetterBench (5 coding decode and 8 prefill samples expected)

| Run | Decode tok/s | Prefill tok/s | Valid samples (decode/prefill) |
|---|---:|---:|---:|
| NemoChonk feasibility reference | 46.53 | 360.72 | 5/8 |
| reference-betterbench | 49.23 | 365.24 | 5/8 |
| candidate-betterbench | 51.93 | 369.63 | 5/8 |
| QFN IQ3_S historical 0.1.72 (projection-free mean of two medians) | 53.86 | 419.73 | 5/8 each |

QFN numbers are historical on the same dual-P100 topology, not a contemporaneous A/B. Different tokenizers, model answers and reasoning mean token rates are not answer-throughput or quality parity.

## Decode-first screen

| Run | State | Short decode median | Long decode | Long prefill | Actual long tokens | Short expert hit % | Peak °C |
|---|---|---:|---:|---:|---:|---:|---:|
| reference-a | complete | 39.44 | 31.97 | 304.24 | 12061 | 40.80 | 58 |
| split18 | complete | 39.12 | 35.61 | 299.38 | 12061 | 40.91 | 58 |
| split24 | complete | 39.24 | 36.57 | 306.81 | 12061 | 39.95 | 59 |
| split23 | complete | 37.79 | 36.06 | 308.05 | 12061 | 40.01 | 59 |
| split25 | complete | 38.99 | 34.60 | 305.17 | 12061 | 39.99 | 60 |
| mtp-off | complete | 40.57 | 40.51 | 307.19 | 12061 | 43.19 | 59 |
| mtp1 | complete | 42.41 | 40.68 | 306.61 | 12061 | 39.76 | 59 |
| mtp3 | complete | 33.92 | 31.77 | 309.07 | 12061 | 40.13 | 59 |
| mtp4 | complete | 28.48 | 25.92 | 309.18 | 12061 | 40.16 | 59 |
| mtp5 | complete | 24.64 | 23.70 | 308.76 | 12061 | 40.01 | 60 |
| cpu6 | complete | 40.07 | 40.93 | 278.44 | 12061 | 39.78 | 59 |
| cpu12 | complete | 37.10 | 37.50 | 306.90 | 12061 | 39.85 | 58 |
| promote2 | complete | 47.36 | 42.92 | 314.39 | 12061 | 57.88 | 61 |
| promote4 | complete | 44.94 | 45.20 | 314.22 | 12061 | 58.29 | 61 |
| chunk512 | complete | 42.67 | 42.22 | 309.18 | 12061 | 42.53 | 58 |
| chunk256 | complete | 41.98 | 42.27 | 248.85 | 12061 | 42.92 | 59 |
| reserve640 | complete | 41.60 | 39.73 | 308.50 | 12061 | 37.66 | 59 |
| overlap-off | complete | 42.65 | 41.35 | 313.50 | 12061 | 39.77 | 59 |
| lookup4 | complete | 43.95 | 39.41 | 309.19 | 12061 | 39.78 | 59 |
| cpu-f32 | complete | 34.88 | 34.37 | 236.35 | 12061 | 40.05 | 58 |
| profile | complete | 48.22 | 45.98 | 330.01 | 12061 | 66.99 | 60 |
| combined-a | complete | 47.04 | 42.76 | 308.99 | 12061 | 73.52 | 60 |
| reference-b | complete | 39.70 | 37.95 | 309.98 | 12061 | 40.81 | 58 |
| candidate-b | complete | 48.11 | 44.03 | 329.97 | 12061 | 66.95 | 59 |

## Selection and daily-use checks

Overrides to the frozen reference settings:

```json
{
  "flags": {
    "split": 24,
    "mtp_depth": 1,
    "expert_profile": "C:\\ai\\tuning\\campaigns\\2026-12-20-dual-p100-nemochonk-256k\\configs\\nemochonk-code-train.eprof"
  },
  "env_overrides": {}
}
```

- `reference-at-65k`: 65,534 actual uncached prompt tokens at 292.71 tok/s; 255 reported decode tokens at 36.46 tok/s.
- `candidate-at-65k`: 65,534 actual uncached prompt tokens at 308.91 tok/s; 255 reported decode tokens at 42.27 tok/s.
- `selected-256k` mocked tool-call/return round trip: **pass**.
- `selected-256k`: 258,584 actual prompt tokens; three-key recall **pass**. Cold prefill 284.56 tok/s; follow-up reused 258,582 tokens and decoded at 32.57 tok/s over 191 reported decode tokens; reuse + answer **pass**.
- `parking-4gb-check`: switch-away/resume at 12,066 initial tokens; 0 reused; **fail**.

The native HTTP endpoint is localhost-only and serializes chat requests. No LAN exposure, vision helper, auth changes, power-limit changes, Strata startup changes, or unattended installation. The existing QFN launcher is the rollback.

See `results/` for exact arguments, raw completions/samples and GPU telemetry, and `state/supervisor.log` for progress.
