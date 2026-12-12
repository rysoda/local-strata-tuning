# Dual P100 vs dual P100 + GTX 1080 Ti at 500 W GPU caps

[Report](REPORT.md) · [Manifest](manifest.json) · [Plan](PLAN.md) · [Work log](NOTES.md) · [Checkpoint](state/queue-state.json)

Qwen4-35B-A3B UD-Q6_K_XL with two simultaneous chats. Compare the same 180/180/140 W caps with the GTX 1080 Ti display-only vs a small first-stage Helper. Preserve the active boot model, launchers and Startup. No recommendations from startup evidence alone.

**Complete:** the 1080 Ti improved short-pair aggregate throughput by 3.6% and mixed throughput by 1.4% in this small screen. No profile deployed. The original caps and active service were restored. Do not replay the completed queue; the checkpoint is evidence, not a restart command.
