# Qwen4 Ultra on Pascal

Campaign status: **stopped — no deployment**. Six single-P100 passes are retained as diagnostics. The user requested dual-P100 only; the in-progress confirmation was interrupted intentionally and has no score.

Ultra `.strata`, Q8_0 PLE, 256K max context, int8 KV, full routing, high default effort, pictures and Loop off. Stock standalone `strata-q4-lite` 0.1.77 (CUDA 12), Control 0.1.78. [Research and selection criteria](PLAN.md).

Two Tesla P100 16 GiB TCC cards on PCIe 3 x8 are present; the standalone engine uses one. The 1080 Ti display card is excluded. No target precision, context or reasoning tradeoffs were tested.

Native Ultra was started by Strata before the test and stopped after verifying its owner. The benchmark starts isolated localhost copies; the original presets and Windows Startup are left unchanged.

| Run | Decode tok/s | 16K-target prefill tok/s | Smokes | GPU / min free MiB / peak °C | Status |
|---|---:|---:|---|---|---|
| default | 7.54 | 83.91 | — | 0 / 606 / 61 | complete |
| chunk-1024 | 7.34 | 89.97 | — | 0 / 605 / 63 | complete |
| mtp-2 | 6.37 | 70.77 | — | 0 / 288 / 61 | complete |
| chunk-2048 | 7.07 | 91.69 | — | 0 / 606 / 64 | complete |
| other-p100 | 7.57 | 83.58 | — | 1 / 606 / 63 | complete |
| reserve-512 | 7.65 | 84.17 | — | 0 / 480 / 63 | complete |
| ref-a | — | — | — | 0 | interrupted |

16K-target runs used 11,964–12,214 actual prompt tokens; BetterBench reports prompt tokens divided by stream time to first token. Maximum reported prompt reuse: 0 tokens.

## Explicit dual-P100 layer-split test

With both P100s visible (`CUDA_VISIBLE_DEVICES=0,1`), the installed executable rejected `--layer-split auto`, `--layer-split 20`, `--split-device 1`, and `--peer-device 1` as unknown options (exit 2). Control also explicitly stripped the split flags from the derived engine command. The original two-card config only populated P100 0. See the [direct parser and Control evidence](results/explicit-layer-split-probe.json).

[Draft layer-split PR #8097](https://github.com/Niko1221/Strata/pull/8097) used a branch-only `STRATA_Q4_SPLIT` setting and staged transfers through host RAM; it was closed with conflicts and tested on Ampere/Linux, not these Pascal cards. The installed binary did not contain that environment variable name. [Expert parallelism proposal #9167](https://github.com/Niko1221/Strata/issues/9167) is a separate, unreleased approach that needs bidirectional CUDA P2P. The [local CUDA driver probe](results/pascal-peer-capability.json) returned support in both directions for these two TCC P100s, so this is a plausible future build candidate, not an installed option or a Pascal validation result. The Qwen4 GGUF engine's documented layer split is for a different build, not a way to pass these options to the installed Ultra executable.

MTP depth 2 did run: the engine metrics recorded MTP and accepted drafts, correcting the initial log-only review. It was still about 16% slower on both measures, and depth 3 was not tested. No recommendation, new profile, or autostart change was made. Both P100s were idle after cleanup and port 8080 had no listener.

BetterBench quick results are descriptive screens, not significance claims. Raw benchmark JSON retains all timings, errors and actual token counts. Smoke tests check structured answers, tools and recall, not comprehensive quality equivalence. Generated code is not executed.
