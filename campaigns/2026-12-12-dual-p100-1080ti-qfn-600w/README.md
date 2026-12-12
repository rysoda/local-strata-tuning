# QFN IQ3_S on three GPUs: 500 W vs 600 W

[Report](REPORT.md) · [Manifest](manifest.json) · [Plan](PLAN.md) · [Notes](NOTES.md) · [Checkpoint](state/queue-state.json)

QFN boot model, isolated from the installed preset, with the 1080 Ti as a small first-stage Helper. Compare 180/180/140 W with 200/200/200 W using two concurrent chats. This is not a QFN dual-P100 versus three-card measurement.

**Complete:** 600 W did not meaningfully improve two-chat throughput. Restored the original caps and offline state. Nothing deployed; the checkpoint is evidence, not a restart command.
