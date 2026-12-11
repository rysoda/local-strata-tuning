# Qwen4 Ultra on Pascal

Tuning campaign for the installed standalone Qwen4-35B-A3B Ultra engine on a dual-P100 Windows host. It does not change the active/default preset or autostart. **Stopped without deployment:** the installed Ultra engine rejects explicit layer split. See the [plan](PLAN.md), [report](REPORT.md) and [work log](NOTES.md).

Read `state/queue-state.json` or run `python campaigns/2026-12-11-p100-qwen4-ultra/scripts/run.py` for status. The exclusive `scripts/worker.py` runs the queue and publishes on validated completion; never start it alongside another server or benchmark. To pause between runs, create `state/STOP`. Incomplete or ambiguous runs require review, not deletion or automatic replay.
