# Dual P100 Qwen4 UD-Q6_K_XL 256K

[Plan and sources](PLAN.md) · [Live report](REPORT.md) · [Work log](NOTES.md)

The active Qwen4 GGUF build, not the standalone Ultra model. Both P100s must perform inference. Keep weights, full routing, int8 KV, high effort, CPU vision, and 256K context fixed. Any recommendation is a separate manual profile, not a change to Startup or the original preset.

`python campaigns/2026-12-12-dual-p100-qwen4-q6/scripts/run.py` prints the checkpoint. `--run` owns the exclusive queue; `state/STOP` pauses between arms and restores the original native server. Do not retry unreviewed attempts or launch a competing server.
