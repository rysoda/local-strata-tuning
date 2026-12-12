# Three-GPU Qwen4 Q6: 500 W vs 600 W total GPU caps

[Report](REPORT.md) · [Manifest](manifest.json) · [Plan](PLAN.md) · [Notes](NOTES.md) · [Checkpoint](state/queue-state.json)

A uses 180/180/140 W. B uses 200 W per GPU. Both arms include the GTX 1080 Ti as a small first-stage Helper alongside both P100s, at the same model/quality settings and placement. See the [earlier topology comparison](../2026-12-12-dual-p100-1080ti-qwen4-500w/REPORT.md) for dual P100 versus three GPUs at 500 W.

**Complete:** 600 W caps gave +3.4% mixed-pair aggregate throughput and −1.9% short-pair throughput in this screen. Original caps and offline service state verified; nothing deployed. The checkpoint is evidence, not a restart command.
