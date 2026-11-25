# Dual P100 decode tuning on installed engine 0.1.59 — work log and checkpoint

## Current checkpoint

- Phase: complete. Ten valid benchmarks, two reviewed exclusions; all original artifacts preserved. Queue cannot repeat completed work.
- Selected 24/24 + pipeline2 + last-card MTP (explicit STRATA_MTP_STAGE0=0), reserves640/896 unchanged, no projection. Candidate confirmations 44.660/47.632 decode and 347.259/347.571 prefill; nearby reference31.696/345.886.
- Reference and candidate each passed7/7 smoke checks including230146 actual API prompt tokens. Candidate B max76/71C, sampled minfree526/738MiB, no sampled thermal flags. Generated code not executed.
- All owned test processes stopped; original installed profile/Startup byte/equality checks passed at finalization. Separate ready launcher: `launchers/Run-Dual-P100-Tuned.cmd`; archived queue no longer resumable.
- All listed test PIDs are historical; check actual command lines and port8080 before any deployment. `tools/launch.py ... --check` validates without starting anything.

## Ready-profile deployment and final validation

After all test processes exited and port8080 was confirmed free, launched the separate ready profile using `python tools/launch.py 2026-11-13-dual-p100-decode-tuning`. It is now the user deployment, not a benchmark queue. Recorded launcher PID14620, server4588, engine15068 are historical identifiers only; inspect current command lines before stopping anything. Runtime config is ignored `configs/private/recommended.runtime.json`, localhost8080, log `state/deployment.server.log` and `results/recommended.engine.log`. HTTP health200; actual engine command confirms split24/pipeline2/no projection, context262144, engine0.1.59, idle. Deployment health/metrics saved in results/. Original installed profile and boot launcher remain unchanged; future logon will still use old36/12 projected settings unless separately updated.

Repository validation passed (16 campaigns,648 original artifacts/checkpoints), all12 shared unit tests passed, ready launcher `--check` passed. Completed runner exercised and exited without launching. Reviewed exclusion phase standardized to `invalid` for repository count validation; original samples unchanged. Unrelated existing cooling-log working-tree changes were not edited or reverted.

## Post-completion Startup update — user requested

Installed Startup now matches `launchers/Startup-Dual-P100-Tuned.cmd`: waits30 seconds after sign-in, calls the tested direct-profile launcher, split24/pipeline2/MTP-last/no projection, localhost8080. Old Startup saved privately as `configs/private/startup-before-tuned-boot.bat`. Original installed model profile unchanged. Actual installed batch `--check` passed and bytes match repository template; currently running server stayed healthy and was not restarted. No reboot/logon test. See BOOT_UPDATE.md. Earlier unchanged-Startup statements describe measurement-time history, before this explicitly authorized post-completion update.

## User-requested shutdown after Startup update

Closed the current tuned user server after rechecking live listener4588, launcher14620, their parent/child relationship and the exact campaign/runtime command lines. Stopped only that verified process tree (including engine15068 and vision1256). Verified port8080 closed, no Strata/vision processes, and both GPUs down to9MiB used. Startup entry remains enabled and unchanged by shutdown; no server currently running at this checkpoint. PIDs are historical, not future kill instructions.

## Subsequent user-requested network + projection deployment

User requested network serving with the usual API key and existing experimental projection kept ON. Preserved the intermediate local-only Startup privately (`startup-before-network-projection.bat`). Installed Startup and matching repository template now call `Run-Dual-P100-Network.cmd` / `scripts/launch_network.py`. Wrapper derives from the unchanged projection-free recommendation, copies the exact original installed projection arguments, reads the usual installed key privately and binds0.0.0.0:8080. Explicit engine/Control and tuned24/24/pipeline2/MTP-last/256K/int8/full experts retained; overrides sanitized; no installed model profile edit. Projection runtime remains ignored/private and separate from benchmark profiles.

No live server/listener existed before launching. New console PID1052 and server14576 recorded at launch are historical only. Verified wildcard listener, loaded256K, actual split24/pipeline2/project-mode/original-vector command; authenticated model list HTTP200 via127.0.0.1 and172.27.73.6; unauthenticated HTTP401. Runtime key equals installed usual key (never printed). Installed Startup --check passed and bytes match template. Tests were local-machine connections, not remote-device/firewall proof; no firewall change. No new benchmark or projection-enabled quality claim. User network/projection server left running. See BOOT_UPDATE.md for current behavior; preceding localhost/no-projection deployment notes are historical.

## Post-driver startup investigation — 2026-11-14

User reported startup trouble after driver repair. Live inspection found NVIDIA576.57; both P100s TCC, ordered CUDA0/PCI01:00.0 (UUID bab5c751…) and CUDA1/PCI02:00.0 (UUID3b23cf72…), followed by WDDM1080Ti CUDA2/PCI04:00.0. Direct CUDA driver initialization succeeded and enumerated the same order. No existing Strata/Python server or8080 listener was present. Current Startup/network launcher dry check passed. No driver, card mode, original profile, Startup or launcher changes were made.

Started the unchanged network deployment configuration with uniquely named diagnostic runtime/logs rather than overwriting prior evidence: `configs/private/startup-diagnostic-20261114-203340.json`, `state/startup-diagnostic-20261114-203340.{server,engine}.log`. Server13168, engine2476 and vision2236 were observed live at investigation time; these PIDs are historical identifiers, not future ownership proof. Main engine correctly loaded P100 stages0–23/24–47, pipeline2,256K, existing projection. Startup finished in roughly1–2 minutes, including expert loading/locking. The initial `ggml_cuda_init: ... no CUDA-capable device` line belongs to the separate vision helper, which ran on CPU; it did not prevent main-engine startup and is also present in older successful deployment logs. Startup additionally warned of slow direct PLE reads; no I/O tuning attempted.

Verified wildcard0.0.0.0:8080 listener, authenticated `/v1/models` HTTP200 and actual `/v1/chat/completions` HTTP200 returning `OK` in1.3s (57 prompt/27 completion tokens). No startup failure reproduced; no benchmark or broad quality claim. Left this successfully started server running as the user's deployment. It uses diagnostic log/runtime paths until stopped; ordinary future Startup still uses the unchanged network launcher. No reboot/logon or remote-device test performed.

## User-requested terminal graphs restoration

The direct network server launcher had bypassed `strata launch` and therefore its automatic terminal dashboard. Added a separate read-only attachment using the installed Terminal's `monitor --url http://127.0.0.1:8080` and an environment-only credential sourced privately from the original profile. `launch_network.py` now opens `launchers/Strata-Dashboard.cmd` in a separate console before starting the server. Startup already calls this wrapper, so no installed Startup/profile change was necessary. The log console retains server ownership; quitting the dashboard does not stop serving. No engine/preset/quality/network/projection settings changed.

Verified live listener and campaign process tree before acting; no process stopped or server restarted. Dashboard `--check`, authenticated `--once` (LIVE/READY, both P100s), network launcher `--check` and repository validation passed. Opened the interactive dashboard in a new console against the existing deployment. Visual graph rendering still needs user confirmation; no reboot/logon test or benchmark run.

## Native launch restoration — 2026-11-25, user requested

Replaced logon direct-server/separate-monitor startup with the ordinary native `strata launch` flow. Added a native saved preset **Dual P100 Tuned 256K**, installed tuned deployment as the model base with private original backups, and a small PowerShell profile default-selector (both Windows PowerShell/PowerShell7). Explicit commands/presets pass through. No engine code patch, download, retune, benchmark or historical-state edit. Root installed IQ3_S base previously named removed Control0.1.55 files; deployment now names existing pinned0.1.57 data and engine0.1.59. Old original launch profile/key remains unchanged. First complete rollback backup: `configs/private/before-native-launch-20261125-140752/`; intermediate schema-validation attempts retained in subsequent timestamped folders.

Found that Terminal0.1.47 hands over to already-installed Control0.1.68. Corrected installer to use the active schema so `drafting=mtp` and `split_engine=off` survive saving (initial old-schema dry plan proposed DFlash2; no engine launched with that). Disabled new prompt-cache-spread default for compatibility with pinned0.1.59. New Control generates legitimate fresh argument-layer metadata; validated its effective user-argument merge rather than incorrectly requiring metadata absence. Two preparatory validation failures preserved; corrected before server launch.

Fresh-shell plan confirms correct preset/MTP/no downloads/tuning skip. Native launch reached ready after roughly45s; actual engine command/log confirms split24/pipeline2/projection/256K and pinned0.1.59. Authenticated model list/chat200, unauthenticated models401, original key equality checked without printing. Wildcard8080 server12256, engine14500 and runtime15340 were observed live (historical ownership hints only). Opened bare native launch in its own PowerShell console; native UI process11688, serving PIDs unchanged. UI rendering requires user confirmation. Server remains running as user deployment. No reboot/sign-in or second-device test. Native serving Control0.1.68 differs from measured0.1.57: no performance/quality extrapolation. Current setup/rollback in BOOT_UPDATE.md.

## Run/recovery log

### Override correction (2026-11-13)

The first reference36/split24 attempts completed sample counts but effective engine arguments retained projection and split36: Control merges `user_args` over `args` independently of STRATA_NO_PRESET. The placement check caught split24; review also invalidated reference36 as a projection-free reference. Both marked rejected with explicit notes; raw logs, samples and pre-recovery state preserved. Removed `user_args`, `args_written`, `args_derived`, `launch_set` from isolated baseline only, preserved old baseline/frozen manifest, re-froze revised baseline and added a pre-benchmark effective-command gate. New unique IDs reference36-v2 and split24-v2; no old artifact overwritten. Installed originals and boot launcher untouched. v2 startup confirms no control-vector flags. Supervisor PID 14020 at launch is historical; use live process checks before recovery.

Append dated decisions, unique run IDs, process ownership, errors, preserved interrupted artifacts and exact recovery steps. Never treat historical PIDs as still owned without checking command lines. On completion record final report/profile, quality checks and confirmation that owned servers/benchmarks have stopped.
