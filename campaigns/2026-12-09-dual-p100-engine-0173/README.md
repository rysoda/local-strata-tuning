# Dual P100: Qwen engine 0.1.73 A/B and tuning

[Campaign index](../../README.md) · [Plan](PLAN.md) · [Release review](RELEASE_REVIEW.md) · [Report](REPORT.md) · [Work log](NOTES.md)

The queue owns localhost-only comparisons with private configs, deployment selection, and verified publication. From the repository root, `python campaigns/2026-12-09-dual-p100-engine-0173/scripts/run.py` prints the checkpoint; `--run` executes a planned or cleanly paused queue. Do not start a competing process. Create `state/STOP` to pause between runs; errors and ambiguous partial runs are preserved, not silently retried. Never publish `configs/private/`.

The recommended standalone localhost profile is separate from the native LAN launch. Once complete, validate it with `python tools/launch.py 2026-12-09-dual-p100-engine-0173 --check`. Native deployment keeps the original key, LAN setting, projection and preset. If rolled forward, the `original-*` private backups are the rollback sources; stop the verified native preset before restoring the installed model config, runtime and Startup batch file. No historical campaign was reopened.
