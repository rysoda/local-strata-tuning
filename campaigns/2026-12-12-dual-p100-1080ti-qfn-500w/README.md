# QFN IQ3_S: two P100s vs adding the GTX 1080 Ti at 500 W

[Report](REPORT.md) · [Manifest](manifest.json) · [Plan](PLAN.md) · [Notes](NOTES.md) · [Checkpoint](state/queue-state.json)

Both arms use caps of 180/180/140 W. A leaves the GTX 1080 Ti display-only and both P100s do inference; B uses all three. Two concurrent chats, identical model/quality settings, and a first-stage reserve appropriate for each setup. A separate [500 vs 600 W QFN campaign](../2026-12-12-dual-p100-1080ti-qfn-600w/REPORT.md) tested cap settings with all three GPUs.

**Complete:** the 1080 Ti improved short-pair throughput by 12.1% with essentially unchanged mixed throughput. Original caps and offline state restored. Nothing deployed; the checkpoint is evidence, not a restart command.
