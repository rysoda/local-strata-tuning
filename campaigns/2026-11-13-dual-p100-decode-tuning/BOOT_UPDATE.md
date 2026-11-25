# Dual P100 Startup — native launch, network + experimental projection

**Superseded later on2026-11-25:** user requested the new engine and retuning. Current default is engine0.1.67 with balanced prefill/spread checkpoints, retaining the same native command/LAN/key/projection. See [current deployment](../2026-11-25-dual-p100-engine-0167/DEPLOYMENT.md) and [new report](../2026-11-25-dual-p100-engine-0167/REPORT.md). Everything below records the earlier0.1.59 deployment/migration history; do not rerun its installer to launch the current profile.

## Current entry — 2026-11-25

Open a **new PowerShell window** and run **`strata launch`**. It automatically selects the native saved preset **Dual P100 Tuned 256K**, with the normal Strata terminal UI. Windows sign-in Startup now runs that same command after 30 seconds; it no longer starts the direct server/separate dashboard wrappers below.

Strata has no built-in bare-command default-preset option. A small PowerShell profile function ([source](../../launchers/Strata-Default.ps1), installed at `%LOCALAPPDATA%/Strata/tuning/Strata-Default.ps1`) supplies `--preset "Dual P100 Tuned 256K"` only for a default launch. Explicit presets, help, status, stop and other commands pass through. Windows PowerShell and PowerShell 7 user/all-host profiles load it. A `-NoProfile` shell bypasses this default unless the script is dot-sourced. No installed Strata code was patched.

The preset retains tuned24/24 + pipeline2, MTP-last, reserves640/896, full experts, int8 KV,256K, LAN binding, usual API key and existing projection. DFlash2, all-cards split-engine selection and newer prompt-cache-spread defaults are explicitly disabled to preserve the installed engine0.1.59 behavior. Native Terminal hands over to already-installed **Control0.1.68**, while the actual inference executable stays pinned to **engine0.1.59**. This serving-layer change was not benchmarked and does not extend the old quality/performance claims.

The installed model base (`%LOCALAPPDATA%/Strata/install/strata-iq3_s.json`) was updated to the deployment configuration, repairing removed Control0.1.55 paths. Original bytes are preserved in ignored `configs/private/before-native-launch-20261125-140752/installed-model.json`; the original credential-bearing `launch/iq3_s-128k.json` and archived recommendation remain untouched. Subsequent preparation attempts/backups are also preserved, including an intermediate old-schema preset that dropped drafting fields; corrected using the active Control schema before any server launch. Current installed artifacts validated by `scripts/install_native_launch.py` (one-time deployment installer, not a campaign runner).

Validation: fresh PowerShell `strata launch --plan` selects the right preset, reports **MTP / nothing to download / tuning skip**. Native noninteractive launch reached ready; actual process/log confirms engine0.1.59, split24, pipeline2 and existing projection. Authenticated model list/chat HTTP200; unauthenticated model list401; usual key equality checked privately. Opened normal `strata launch` in its own PowerShell console; native UI process is attached and the server/engine PIDs stayed unchanged. Visual rendering needs user confirmation. No reboot/logon or remote-device test, no benchmark rerun. Server left running as the user's native managed deployment.

Dry check: `strata launch --plan`, or installed `strata-start.bat --check`. Stop: `strata launch --stop --preset "Dual P100 Tuned 256K"`.

Rollback: restore original installed-model and Startup backups from the first backup folder, remove the added dot-source lines from both PowerShell user `profile.ps1` files, and remove the new launch preset. Do not change a live server underneath inference; stop it first. Private backups contain credentials: never publish them.

## Historical direct-wrapper deployment (superseded)

## Update recovery — 2026-11-24

An update removed Control0.1.55, leaving its projection path in the installed profile. The network wrapper now resolves a missing vector by exact filename within the deployment's pinned Control data directory (0.1.57); it still refuses if that file is absent. The retained0.1.57 and new0.1.68 vectors have identical SHA-256 `ef0724c5b79297e481017be85769832bc26eb220c984ecba2b0e1b0c8426312b`. Projection strength/mode/range and all tuning remain unchanged. Original installed profile was backed up privately and left unchanged. Launcher `--check` passed; no server was started and no benchmark rerun. Deployment remains pinned to engine0.1.59/Control0.1.57, not the newly installed versions.


Updated after campaign completion by explicit user request. **Current Startup serves on the network with the usual installed API key and the existing experimental projection enabled.** The scientific speed recommendation/results remain projection-free and unchanged.

## Installed entry

`%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\strata-start.bat`

Identical credential-free template: [Startup-Dual-P100-Tuned.cmd](../../launchers/Startup-Dual-P100-Tuned.cmd). It waits30 seconds after **Windows sign-in**, then opens [Run-Dual-P100-Network.cmd](../../launchers/Run-Dual-P100-Network.cmd). This is logon startup, not a pre-login service.

The network wrapper calls `scripts/launch_network.py`, which reuses the tested ready profile and adds only the requested deployment differences:

- Bind **0.0.0.0:8080**, not just localhost. Current machine address: **http://172.27.73.6:8080/**; API base **http://172.27.73.6:8080/v1**. Addresses may change.
- Read the **usual API key** from the original installed `Strata/launch/iq3_s-128k.json`, privately. Refuse network binding if it is missing/disabled. Never print it, regenerate it, or put it on the command line.
- Copy the exact installed projection arguments: original experimental-speed-projection GGUF at strength1.0, layer range4–44, project mode, per-layer direction. Refuse a missing/ambiguous vector instead of substituting one.
- Retain tuned **24/24 trimmed split, pipeline windows2, MTP on last card**, reserves640/896MiB, IQ3_S, **262144 context**, int8 KV, full experts and existing reasoning.

It bypasses `strata launch --preset` and its `user_args` merge, uses pinned installed engine/Control paths and disables saved tuning presets. Old managed-runtime stale-PID records are not consulted. Occupied port8080 causes refusal, never a competing engine or killing an unrelated process. Closing the server/log console stops this directly launched server. The launcher also opens the installed **live graphical terminal dashboard** in a separate console via [Strata-Dashboard.cmd](../../launchers/Strata-Dashboard.cmd). This read-only monitor attaches to localhost using the usual key privately; closing the dashboard does not stop the server. It may show disconnected/loading while the engine starts. Reopen it at any time using that dashboard launcher, without restarting inference.

## Validation and preservation

- Actual installed Startup `--check` passed without writing files or starting a server; its bytes match the repository template.
- Network server launched in its own console after confirming no existing listener. Listener verified at **0.0.0.0:8080**; loaded at256K.
- Authenticated `/v1/models` returned HTTP200 through localhost and172.27.73.6. Missing API key returned HTTP401. Runtime key exactly matched the usual installed key without disclosing it.
- Effective engine command verified split24, pipeline2 and the original projection flags/vector/strength. Original installed model profile remains unchanged.
- These network checks were made from this PC, **not a second device**. Windows Firewall/router policy can still block remote clients; no new firewall or public-network rules were added. No reboot/logon end-to-end test performed.
- Completed benchmark state/results stay historical. The46.15tok/s result and7/7 quality smokes were **without projection**; do not claim them as projection-enabled validation. This deployment was not re-benchmarked.

Private backups: `configs/private/startup-before-tuned-boot.bat` (original36/12 projected Startup) and `configs/private/startup-before-network-projection.bat` (intermediate localhost/no-projection Startup). Credentials never go into the repository. Runtime: `configs/private/network-deployment.runtime.json`; engine log: `state/network-deployment.engine.log`.

## Dry checks and manual launch

Current Startup dry check: installed `strata-start.bat --check`, or:

`python campaigns/2026-11-13-dual-p100-decode-tuning/scripts/launch_network.py --check`

Manual network/projection launch: [Run-Dual-P100-Network.cmd](../../launchers/Run-Dual-P100-Network.cmd).

The separate [Run-Dual-P100-Tuned.cmd](../../launchers/Run-Dual-P100-Tuned.cmd) remains the **localhost, projection-free scientific recommendation**. It is no longer the Startup target.

Rollback by copying the appropriate private Startup backup back to the installed Startup path; that does not change a currently running server. Deployment depends on repository and pinned installed paths remaining in place.
