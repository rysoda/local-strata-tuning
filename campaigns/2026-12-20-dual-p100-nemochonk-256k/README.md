# NemoChonk 95B on both P100s at 256K

Find a decode-first daily configuration for the locally built Windows NemoChonk engine, using the existing dual-P100 Qwen Flash Next 256K launcher and tuning campaigns as deployment/workload reference. The installed Qwen profile, permissions, startup, power caps, driver, GPUs and model files are unchanged.

- [Live results and readiness](REPORT.md) · [Plan](PLAN.md) · [Work log](NOTES.md)
- The first native reference loaded a 262,144-token fixed cache with MTP depth 2 and measured **46.53 decode / 360.72 prefill tok/s** on BetterBench 0.6.1 (5/8 valid samples). That test's prefill prompts contained about 12.2K actual tokens; allocation is not proof of 256K recall.
- `state/supervisor.log` shows progression; `state/queue-state.json` is the durable checkpoint. `results/<run>/` contains exact arguments, raw completions/client timings, per-GPU telemetry and engine logs. No prompts or generated code are executed.

## Resume and launch

No competing benchmark queue or Qwen process should be active. A `state/STOP` file pauses between child processes; remove it only once the previous worker is stopped. Resume with `python scripts/run.py` from this directory. The lock prevents a second worker, and the runner refuses ambiguous interrupted or failed attempts. Inspect the live process, port ownership and checkpoint before resuming; never terminate historical PIDs blindly. `python scripts/report.py` refreshes the report without touching GPU state.

`python scripts/launch.py --check` reports whether a candidate passed deployment checks, without starting inference. After validation, use `C:\ai\launchers\NemoChonk - Dual P100 256K.cmd` (or `python scripts/launch.py`) for the separate localhost-only NemoChonk endpoint (`http://127.0.0.1:18120/v1`). The native endpoint does not authenticate clients; keep it on loopback. The live QFN plan uses int8 KV, MTP, CPU vision, and LAN on port 8080. The native Pixtral helper is stubbed out on Windows in this build. An authenticated LAN front end and a Windows vision port would be separate work; keep QFN for those capabilities.
