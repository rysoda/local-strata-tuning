# Dual P100: engine 0.1.67 vs 0.1.72

[Campaign index](../../README.md) · [Plan and upstream review](PLAN.md) · [Report](REPORT.md) · [Work log](NOTES.md) · [Manifest](manifest.json)

Fresh, engine-only comparison on the current two P100s, not an update to the completed 0.1.67 campaign. Keep Qwen3.8-Flash-Next IQ3_S, 256K, full expert routing, MTP and int8 KV. Fixed Control 0.1.72 and isolated localhost test profiles with projection off. The projected default is separate. The benchmark supervisor restored 0.1.67 after the comparison; the user later opted to switch the native preset to 0.1.72. See the [report](REPORT.md) for deployment verification and rollback.

From the repository root, `python campaigns/2026-12-03-dual-p100-engine-0172/scripts/run.py` reports state without inference. `--run` interrupts the verified native preset and owns its restoration; only use it during an approved outage. If active, do not launch another supervisor or use `strata launch`; create `state/STOP` to pause after the current run. Check live processes and port 8080 before resuming; an ambiguous state or extra listener requires manual review, not state deletion. Under `results/`, each run retains raw BetterBench evidence and sampled GPU telemetry. Never publish `configs/private/`.
