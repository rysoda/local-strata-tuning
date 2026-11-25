# Current native Strata deployment — engine 0.1.67

Open a **new PowerShell window** and run:

```powershell
strata launch
```

It selects **Dual P100 Tuned 256K**, starts the native server/UI and uses the selected tuning. No auto-retuning or model download. Windows sign-in Startup still waits30seconds then runs that same command; no separate direct-server/dashboard wrapper. The small PowerShell default selector from the previous deployment remains unchanged, and explicit presets/management commands still pass through. `-NoProfile` shells need to dot-source `%LOCALAPPDATA%/Strata/tuning/Strata-Default.ps1` to get the bare-command default.

## Active configuration

- Inference: **engine0.1.67 CUDA12**; native Terminal hands over to installed **Control0.1.68**. No updater/download was needed.
- Two P10016GB TCC, CUDA0→CUDA1, **24/24 trimmed layer split**, GPU1/Main; display1080Ti explicitly excluded.
- **Pipeline windows2**, MTP on the last card (`STRATA_MTP_STAGE0=0`), spec4/min-p0.5.
- **`--prefill-pipe 1`** balances the existing auto chunk count. **`--prompt-cache-spread`** retains checkpoints spread through agent history; no claim of fresh-prefill speed from that cache policy.
- **262144 context**, IQ3_S target weights unchanged, **int8 KV**, resident32768, full expert routing and existing reasoning. Reserves **640/896MiB**.
- LAN **0.0.0.0:8080**, usual API key unchanged, **original experimental projection retained** (same file,strength1.0,layers4–44,project/per-layer). Projection is deployment behavior requested previously, not the optimization/reference quality arm.
- Rejected screens (MTP-first,pattn,downws,full arena pin,wide CPU share,dependency-schedule-off) are not carried into the default. Native preset dated2026-11-25 records manual BetterBench tuning; automatic tuner stays Skip, no stale tuned-preset overlay.

Scientific profile/launcher remains separate: [Run-Dual-P100-0167-Tuned.cmd](../../launchers/Run-Dual-P100-0167-Tuned.cmd) is **localhost/no projection** and refuses occupied8080. Do not start it alongside the native server. Historical launchers stay available for historical versions, not current Startup.

## Validation and limits

- Fresh-shell `strata launch --plan` and installed `strata-start.bat --check`: correct preset,256K,MTP,no downloads,tuning Skip and selected options.
- Native launch reached ready; actual process command verified **0.1.67**, split24,pipeline2,prefill-pipe1,spread-cache and original projection. Listener on all interfaces8080.
- Authenticated models,chat and actual tool-call formatting HTTP200; missing API key401; key equality checked privately. Generated tool was **not executed**. Original key-bearing `launch/iq3_s-128k.json` untouched.
- Separate projected diagnostic: **47.72decode /418.82prefill tok/s** (one quick run, all5+8samples). Original projected diagnostic44.82/343.35. These single-run diagnostic differences are not significance or quality equivalence, and full7/7smokes were **without projection**.
- Native serving left running as user deployment. No benchmark/test engine left. No reboot/sign-in or second-device/firewall test. Visual rendering still needs user confirmation.
- Long-context stress on full-quality reference/candidate reached80°Cwith software thermal limiting; timed benchmarks had none. No cooling/clock/pagefile changes made. Candidate minimum sampled free VRAM548/974MiB is conditional headroom, not a guarantee. Picture helper held fixed during text comparisons; picture understanding not benchmarked.

## Paths and rollback

- Installed model base: `%LOCALAPPDATA%/Strata/install/strata-iq3_s.json`.
- Native preset: `%APPDATA%/Strata/launch-presets/dual-p100-tuned-256k.json`.
- Native runtime: `%LOCALAPPDATA%/Strata/launch/dual-p100-tuned-256k.json`.
- Engine log: campaign `state/native-deployment.engine.log`.
- Deployment evidence: `results/native-deployment-{install,validation}.json`; raw projected diagnostic in `results/deployment-projected.*`.
- Private pre-apply backup: `configs/private/before-native-0167-20261125-171501/` (installed-model + native-preset). Initial original artifacts also preserved under `configs/private/original-*`. **Never publish these credentials.**

Rollback only after stopping the verified current native server:

`strata launch --stop --preset "Dual P100 Tuned 256K"`

Restore `installed-model.json` and `native-preset.json` from that private backup to the paths above, then run `strata launch` again. Engine0.1.59 remains installed. Startup/PowerShell selector did not change, so no launcher rollback is needed. Do not overwrite a live server's runtime file or kill processes by historical PIDs.

Deployment installer `scripts/deploy.py` is one-time and refuses repetition; old campaign installers would restore old settings, so do not rerun them for ordinary launching. Completed measurement state must never be cleared to force a rerun.
