# Dual P100 engine0.1.67 upgrade and tuning

**Selected: installed engine0.1.67 CUDA12 / Control0.1.68, retain24/24 trimmed split + pipeline2 + MTP-last, add `--prefill-pipe 1`.** Retain IQ3_S target weights,262144 context,int8 KV,resident32768,full experts,reasoning,spec4/min-p0.5 and640/896MiB reserves. Add `--prompt-cache-spread` for solo agent checkpoint retention; no claimed fresh-throughput gain from that flag.

**The demonstrated benefit is prefill, not a consistent decode uplift.** All intervening notes were reviewed, not just the latest release. No driver/software upgrade, precision conversion, expert pruning, reduced context/reasoning or projection used as an optimization.

[Release-by-release review](RELEASE_REVIEW.md) · [Plan](PLAN.md) · [Every run](RESULTS.md) · [Work log/recovery](NOTES.md)

## Nearby confirmations: projection-free

Fresh isolated localhost server per run, presets disabled, parallel1. Same Control0.1.68,BetterBench0.6.1,model/pack/expert-profile/workload and driver576.57. Old-engine diagnostic changes only the inference executable; new-engine tuning compares individual settings against the new baseline. The display1080Ti remains excluded from inference.

| Nearby run | Decode tok/s | Prefill tok/s | Core smoke |
|---|---:|---:|---|
| CandidateA: new engine + balanced chunks + spread cache | 47.887 | 420.049 | — |
| New-engine reference, original explicit tuning | 52.030 | 390.811 | 7/7 |
| Old-engine0.1.59 reference, original explicit tuning | 50.030 | 345.239 | — |
| CandidateB | 52.278 | 420.163 | 7/7 |
| **Candidate mean of two per-run medians** | **50.083** | **420.106** | |
| **Change vs nearby old full-quality reference** | **+0.11%, essentially unchanged** | **+21.69%** | |
| **Change vs nearby new-engine reference** | **−3.74% (unresolved with this sampling)** | **+7.50%** | |

The new engine alone raised prefill from345.24 to390.81tok/s (+13.2%) in these nearby screens. Balanced chunking supplies the remaining repeatable prefill improvement. For ~12Kactual-token BetterBench prompts it chooses6144-token balanced chunks rather than8192 plus a short remainder.

**Do not advertise the discovery56.51decode sample, or the first upgrade screen's+14%decode, as the confirmed result.** Candidate confirmations differ by9.2% in decode, and the old reference moved46.46→50.03between screens. BetterBench's unchanged defaults sample at temperature0.7/top-p0.95/top-k20 with no fixed seed; outputs, lengths and draft acceptance differ. Repeated quick medians are screening, not statistical significance. Decode loss/gain from chunking is not established: its flag changes the batched prompt read, not the short code prompts' decode kernels. Keep the simpler chunking-only candidate for stable prefill improvement, not a claimed decode win. A decode-only preference can use the new-engine reference instead; fullpin,pattn and other weak screens are not silently combined.

Exact workload: `--quick --decode --categories code --prefill --no-concurrency --config <repo>/workloads/betterbench-16k.json`. Each accepted benchmark retains5/5code decode and8/8prefill samples, actual counts and errors.16384is a corpus target, not exact model-token count; confirmation prefill prompts are roughly12Kactualtokens. BetterBench flags p99under-sampling; no tail-latency/significance claim.

## What was screened

All rows below are projection-free unless explicitly named. Results are per-run medians, not a hardware ranking.

| Screen | Decode | Prefill | Interpretation |
|---|---:|---:|---|
| Old0.1.59 full-quality initial reference | 46.460 | 346.904 | Fresh upgrade reference, not historical582.99driver result |
| New0.1.67, unchanged explicit settings | 52.929 | 391.891 | Promising first upgrade screen; repeat decode caveat above |
| MTP on first P100 | 42.517 | 390.748 | Retest justified by0.1.63cache fix; still slower, reject |
| Pascal int8 attention `STRATA_PATTN_SM60=1` | 48.548 | 400.566 | Small prefill gain, no demonstrated decode gain |
| `STRATA_DOWN_WS=1` | 50.797 | 391.601 | No worthwhile gain, omit |
| `--prefill-pipe 1` | 56.508 | 420.078 | Repeatable prefill gain; decode discovery maximum not retained as claim |
| PCIe-aware CPU prefill share auto | 50.202 | 382.656 | Enabled10240token/64token-expert rule; our5-worker CPU too small to benefit here |
| Pin full expert arena | 47.702 | 407.425 | Prefill tradeoff, inferior to chunking for decode-first use |
| Chunking + Pascal attention | 47.632 | 427.850 | No convincing decode benefit; choose simpler candidate |
| CPU dependency schedule off | 52.197 | 391.541 | Essentially new baseline; keep new default ON |

Version-pinned pool source confirms dependency scheduling is a new default, while logs show90–94us CPU-miss cost. The P100's seven scheduling defaults were already active, not newly discovered gains. New cache accounting/CPU/fused kernels and prefill arithmetic are engine changes, not individually attributable gains from this experiment.

## All intervening release notes

Full [release review](RELEASE_REVIEW.md) covers app0.2.14–0.2.21, inline0.2.14.1and0.2.21.1, plus baseline0.2.13. Engines span0.1.60,0.1.62–0.1.67;0.1.61was Control-only. Official bodies and v0.2.21source/docs are archived underresults/.

Most relevant findings:

- **0.1.60/0.1.62** replace llama.cpp/ggml prompt kernels with native paths and improve older-NVIDIA prompt processing.
- **0.1.63** fixes stage0-MTP head-cache accounting and explicit-split double trim; expands two-card CPU prefill sharing and dependency scheduling; route-tail skip becomes OFF (we already explicitly kept itOFF).
- **0.1.66** expands fused expert-format coverage down tosm60 and improves CPU expert kernels; long-prompt non-finite fixes are relevant safety improvements.
- **0.1.67** fixes a Qwen prompt reduction-order accuracy issue. Most latest-release headline speedups are Inkling, not this Qwen/P100 setup.
- Blackwell/Ada/Ampere tensor-core figures do not transfer to P100. Nibble layout needs every expert resident in VRAM and cannot fit this32GiB pair. Q8dense conversion, other models, all-cards split engine and routing shortcuts were excluded.
- Batch-slot wide/read-ahead improvements require parallel>=2: excluded from the requested solo workload. Prompt-cache-spread does apply to solo history edits and is kept as a validated integration setting, without a benchmark-derived speed claim.

## Quality, cache reuse, memory and cooling

New-engine reference and candidateB each passed **7/7** identical functional/tool/recall smokes: three mental tracing tasks, one tool call, and recall at **32151,119151and230146actual API prompt tokens**. Generated code was never executed. Target weights/precision,full expert routing,context and reasoning retained. These are smoke checks, not comprehensive intelligence equivalence or proof of bit-identical generation across changed arithmetic.

Candidate's corrected solo-prefix integration check passed **2/2**: second request36080prompttokens reused**22272tokens**, both returned the correct record. This proves reuse works with the selected settings, not a quantified advantage of spread policy over the old one. The reference's earlier optional16075-token test expected a checkpoint before its first16384periodic boundary; changing its end question invalidated its only snapshot. Its raw1/2result is preserved and explicitly excluded as a test-design mistake, not recast as a passing cache test. All7core quality checks and that run's valid benchmark are retained with reviewed reason.

CandidateA/B sampled minimum free VRAM **548MiB GPU0 /974MiB GPU1** (candidateB includes230Kstress); new reference546/972MiB. Conditional on these TCCcards/workload; not a universal OOM guarantee. No accepted engine restart,fatal allocation or non-finite error.

**Cooling limitation:** candidateB reached80/80°Cduring post-benchmark long-context stress, with29/3sampled software-thermal-slowdown flags; reference80/79°C,25/4samples. Their timed BetterBench portions had zero thermal flags and maxima74/75°C(candidate),73/74°C(reference). All samples retained, separated by the first timestamped quality task. No throttled sample was removed from a timed result; long-context throughput is not claimed. More cooling would be useful for sustained long reads, but no fan/clock/privilege/pagefile changes were made.2-second samples are not continuous guarantees.

## Separate projection-enabled deployment

| Isolated deployment diagnostic (existing projection ON) | Decode tok/s | Prefill tok/s |
|---|---:|---:|
| Original as-found engine0.1.59 | 44.815 | 343.351 |
| Selected engine0.1.67 + balanced chunks | 47.717 | 418.816 |

One quick run each: observed +6.5%decode/+22.0%prefill, not a significance or quality claim. Both retain all5+8samples. This is not the full-quality reference; projection stays only because the user explicitly wanted existing deployment behavior. The projection-free7/7quality results do not validate projection.

Scientific ready profile: `configs/private/recommended.json` (redacted copy inshareable/); localhost,no projection. [Scientific launcher](../../launchers/Run-Dual-P100-0167-Tuned.cmd), or `python tools/launch.py 2026-11-25-dual-p100-engine-0167 --check`.

**Native deployment installed and verified; campaign complete (16valid benchmarks).** Ordinary **`strata launch`** in PowerShell still selects **Dual P100 Tuned 256K**, with the same LAN/key/projection and new engine/tuning. Actual command, authenticated models/chat/tool200, unauthenticated401 and key equality verified. Native UI opened and reused the same server/engine without restart; visual rendering needs user confirmation. Startup `--check` passed, no reboot/sign-in or second-device test. Original model/preset backed up privately; original key-bearing launch profile, Startup and selector byte-identical. CPUvision helper held fixed; picture understanding not benchmarked. No benchmark/test process remains; native user deployment is intentionally running. [Deployment and rollback](DEPLOYMENT.md).

## Restart safety and reviewed incidents

One sequential supervisor,Windows byte lock,8080and actual process/command-line checks,frozen inputs and per-run checkpoints; no completed historical campaign restarted. Shared runtime/base filename collision paused between runs, preserved collided runtime and error state, restored exact frozen baseline bytes and added an ID collision guard. Later optional cache expectation and thermal-scope review are documented above and inNOTES.md. Raw results/logs were not rewritten. No blind retry or silently cleared failed evidence.
