# Work log

- 00:13 local: active native `Qwen4 Default UD-Q6 256K` confirmed ready, both P100s populated, no downloads. Installed executable is the Qwen4 GGUF `strata.exe`, not `strata-q4-lite.exe`. Startup auto split is 21/19, P100 PCIe 3 x8/x8. Native logs report ~91% of expert pairs GPU-resident and around 99% runtime decode hits. Control raises the setup's nominal 512 MiB reserve to 1280 MiB and uses MTP depth 3; tune against these effective defaults, not the setup skeleton.
- The campaign owns only its test processes. The as-found preset is backed up privately, interrupted for exclusive testing, and restored afterwards; unrelated prior worktree artifacts are not published with this campaign.
