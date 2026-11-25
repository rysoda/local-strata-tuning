# Engine 0.1.67 upgrade and P100 tuning plan

## Fixed scope

Two P10016GB TCC, PCIe3 x8/x8; GTX1080Ti is present as CUDA2 but excluded from inference (CUDA_VISIBLE_DEVICES=0,1). Current driver576.57 differs from the historical campaign: measure new references, never compare solely to its numbers. Preserve IQ3_S/native shards/pack,262144 context,int8 KV,resident32768,reasoning,full experts, MTP/spec4/min-p0.5,24/24 trimmed split,pipeline2,MTP-last and640/896 reserves. Installed Control0.1.68 and BetterBench0.6.1 fixed throughout; no downloads/software upgrades mid-comparison. Reuse pinned0.1.57 expert-profile file in both arms to keep cache rankings fixed. Original model/profile/preset/Startup saved privately before changes.

## Baselines and sequence

1. Stop only live verified native user deployment with `strata launch --stop --preset "Dual P100 Tuned 256K"`. Verify port/process idle. Do not kill unrelated jobs or reset completed campaigns.
2. `original-projected`: isolated copy of as-found old0.1.59 deployment, same original projection, localhost, presets disabled. Deployment diagnostic only, not full-quality reference.
3. `old-full`: identical configuration without projection, old0.1.59 + current Control0.1.68; fresh full-expert upgrade reference.
4. `new-full`: same full-quality configuration with only executable switched to already-installed0.1.67. This is the fresh tuning baseline; runtime/compiler changes can alter outputs. No old-binary performance claim based on historical numbers.
5. Individual reasoned new-engine screens below. Check startup actually takes each option before benchmarking. Review samples/errors/VRAM/temps after each. Combine only worthwhile settings after screening, then candidate/reference/candidate confirmations on0.1.67.
6. Reference/candidate functional/tool and32K/119K/230K actual-token recall smokes; no generated code execution. Re-evaluate memory after long context. No claim of comprehensive intelligence equivalence.
7. Update native tuned preset/model base to selected new engine/settings only after validation, retaining LAN/usual key/existing projection as separate user deployment. Validate its actual command/authenticated chat, keep rollback copies. Scientific recommendation remains projection-free. Keep `strata launch` and current sign-in Startup UX.

## Research-derived experiments (not a broad sweep)

Full review of official v0.2.14–v0.2.21 notes, including inline0.2.14.1 and0.2.21.1 updates; baseline v0.2.13 also archived. `RELEASE_REVIEW.md` interprets each. Version-pinned0.2.21 older-GPU,details,multi-GPU,settings docs and installed engine help captured under results/. Old pinned research submodule is not used as newer-engine proof.

Initial one-variable screens, all against new-full:

- `pattn`: `STRATA_PATTN_SM60=1`: documented bitwise Pascal int8 prompt attention replacement, measured2–3% prefill benefit on four GP100 dies. Directly relevant to our cards/long context.
- `downws`: `STRATA_DOWN_WS=1`: bitwise shared-memory IQ4_NL/Q2_0 down scheduling; previous engine's gain was weak, but fused expert paths changed in0.1.66. Recheck once, not a parameter sweep.
- `prefill-pipe`: `--prefill-pipe 1`: equalized chunk partitioning to overlap stages; documented GP100 multi-card prefill gains. Keep auto memory-bound chunk allocation; inspect actual chunking.
- `cpu-share`: `STRATA_PREFILL_CPU_SHARE_AUTO=1`: extends PCIe-aware CPU/GPU prompt sharing to any CUDA card, new in0.1.63; two PCIe3 x8 links may benefit, but our6-core CPU can be the bottleneck. Let documented bounded rule pick its limit; no sweep of arbitrary thresholds.
- `full-pin`: `STRATA_ARENA_PIN_GIB=0`: avoid multi-GPU8GiB host-registration cap. Previous version improved prefill but lost decode; new CPU/expert paths warrant one retest. No OS privilege/pagefile/clock changes.
- `pooldep-off` is conditional: only test `STRATA_POOL_DEP=0` if source/startup confirms new dependency scheduling is active and CPU work is material. Small6-core pool differs from upstream22-worker measurement.
- `mtp-first`: `STRATA_MTP_STAGE0=1`. The full0.2.17 engine notes specifically fix first-stage MTP taking the last card's cache (#6084), as well as double trimming with an explicit split (#6149). This directly justifies retesting placement despite the old-engine rejection. Keep all other settings fixed.
- Expert-mode-table alternatives remain conditional on logs/source establishing a non-default relevant path. Do not blindly repeat historical knobs.
- Source PR#5868 establishes later-turn slot-wide/read-ahead requires parallel>=2/batch slots, outside our fixed no-concurrency workflow; exclude instead of enabling concurrency for a gain. Prompt-cache-spread remains applicable to solo history edits and deserves a separate repeat-turn check after fresh-workload screening; no fresh-prefill gain claim from caching.

No target quantization/precision changes, Q8 dense conversion, expert/routing pruning, approximate projection as an optimization, reasoning/context reduction, model replacement or synthetic speed projections. Nibble expert layout needs full expert VRAM residency and cannot fit our32GiB combined VRAM; do not test. All-cards split engine's platform/residency restrictions are unsuitable. New Blackwell/Ampere/Ada tensor-core gains do not transfer automatically to Pascal. Long-context select is already on by default; do not call it a tuning discovery. Prompt-cache spread is a separate agent-session reuse setting, not a fresh-prefill gain: consider enabling at deployment and validate reuse independently.

## Measurement and safety

Exact BetterBench workload: `--quick --decode --categories code --prefill --no-concurrency --config <repo>/workloads/betterbench-16k.json`. Keep every raw sample/count/error;16384 corpus target is not exact model tokens. Quick screens are provisional, not significance. Decode slightly outweighs prefill. New-engine candidate must not be picked on one noisy maximum.

One queue with Windows byte lock; refuse occupied8080/other servers/benchmarks, ambiguous state/orphan evidence/frozen input changes; skip reviewed completed work; STOP between runs; checkpoint before/after every run. Sampling includes all cards but thermal/memory validation concerns the two named P100 UUIDs. Preserve failed attempts, pause on errors, explicit reviewed recovery only. No benchmark-generated code execution. Existing native server currently occupies8080 until explicitly stopped after capture/research.
