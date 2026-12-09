# Work log

- 2026-12-09: Detected Control 0.1.78 with both Qwen CUDA12 engines (0.1.72 and 0.1.73); installed native model and runtime were still pinned to 0.1.72. No active server/listener was found. Verified P100s at PCIe 3 x8/x8. Preserved existing unrelated logs and untracked files. Captured raw local help, frozen inputs and private deployment snapshots before launch. The fresh A/B is not a historical cross-Control comparison.
- The supervisor checkpoint is `state/queue-state.json` and the live log is `state/supervisor.log`. Historical PIDs in artifacts are not ownership proof. Failed attempts remain in the campaign.
