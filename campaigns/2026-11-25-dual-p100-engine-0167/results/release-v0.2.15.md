# Strata 0.2.15: fixes in the app and the Terminal

The app and the Terminal are 0.2.15. Control is 0.1.61. The engines stay at 0.1.60: the same files as in 0.2.14, which the update feed downloads from the 0.2.14 release. The update feed is sequence 127.
The Intel Arc engine and the DGX Spark engine stay at 0.1.59; the DGX Spark keeps its update feed (sequence 123).

## What changes for you

- Nothing to do. Update as usual (see Updating below). Your models, chats and settings stay.
- The engine is not downloaded again: `strata update` and the app replace the app and the Terminal only.
- There are no new settings.

## Fixed

**The app**
- **The app no longer starts llama.cpp's llama-server.** In 0.2.14 a model added with "Use a local GGUF…" could load through a llama-server program found on the PC (in `STRATA_LLAMA_SERVER`, on PATH, or in /opt/homebrew/bin or /usr/local/bin), and the app loaded it again by itself at its next start. Strata now loads models only on its own engine. Such a model shows: "Strata runs models only on its own engine, so this model can't load here. Open Models and choose a model there, or use "Use a local GGUF…" for a file you already have." Checked on the packaged Linux app with a stand-in llama-server named in `STRATA_LLAMA_SERVER` and first on PATH: 0.2.14 started it after Load (1 start); 0.2.15 started it 0 times, at Load and at its next start.
- **Drafting Off in the app no longer downloads the draft layer.** In 0.2.14 the app's install asked for the MTP draft layer (about 5 GB) even with Drafting set to Off, on a Mac too. (Checked by the app's tests; not timed on a PC.)
- **A Drafting choice made on the app's Models screen is kept after the app restarts.** In 0.2.14 the app saved the choice at the start of a Load and wrote the model's settings back without it once the model was ready. After a restart the Models screen showed "Auto (recommended)", and a model set to Off loaded with the DFlash2 drafter. On a Linux PC (Tesla P100, IQ3_XXS) with no MTP draft layer on disk, each choice was made, loaded, and loaded again after an app restart: Off (no drafter, ready in 104 s after the restart), DFlash2 (113 s) and MTP (116 s); the Models screen showed the choice each time.
- **The app's note "There is no internet connection, so the draft layer can't be downloaded now" appears only when the model starts without a drafter.** In 0.2.14 it could stay on screen after a drafter had been found or downloaded.
- **Qwen3.6 35B-A3B on a first run.** On a clean Linux PC (2x RTX A6000, 77 MB/s), the first-run install of UD-Q4_K_XL downloaded 23.75 GB and finished in 320 to 340 s, and the bar never stood at 99%. In 0.2.14 this install stopped after 4 seconds.
  - The download no longer stops with "this engine (99.0.0) does not run Qwen3.6-35B-A3B yet" while the engine is still being downloaded beside it, and a failed install no longer cancels the engine download.
  - Pictures stay on: with no engine on the PC yet, the app now installs the engine first and then the model, so the picture reader (`mmproj-F16.gguf`, 899,283,584 B) is downloaded with it. On the same PC the install took 350 s, the model loaded with pictures on, and a picture of a red square was answered "It is a red square." (the picture reader started in 0.8 s, using 1,325 MiB of graphics memory).
  - The progress bar no longer stops at 99% after the last file. It reaches 100% when every file is in. While the 22.85 GB model file is checked, the bar shows that check ("Preparing files…") instead of a download figure.
  - The picture reader's part of the bar counts what has arrived. In 0.2.14 it showed 98 to 99% when 16 to 48% of it had arrived.
  - When every file is in but the engine for the PC is not ready, the setup screen now says so: "Your model is downloaded, but the engine for this PC isn't ready yet. Open Settings > About to install it."

**The Terminal**
- **A drafter you choose stays chosen.** After a restart without a drafting word, a saved MTP or DFlash2 now holds, as Off already did in 0.2.14.1, and a saved Auto stays Auto. On Strix Halo and on a Tesla P100, all 8 starts below ran the drafter that was chosen (see the table under Updating).
- **`strata update --backend amd` on a PC with an NVIDIA and an AMD card** picked nothing ("The feed has no engine package for this PC"). It now reads the AMD card and picks its package (seen with an RTX 3080 and an RX 6700 XT). `strata components engines` no longer marks an installed engine for the PC's other card "not for this computer"; switching to it says "Engine <version> is now in use. Models you start from now on run on it."
- **When the engine's test start fails because Linux lacks a system library,** the update now names it: "The engine needs the system library <name>, and this computer does not have it.", followed by the install command for that Linux (apt, dnf or pacman). The engine's output is kept in `.updates/logs/test-start-<version>.log`. Before, the update said only "The engine program did not run on this computer". (See Known problems for the Linux AMD engines and libatomic.)
- **The drafter lookup checks the feed sequence** this PC has already accepted, so an older feed cannot hand it an older drafter. Without internet the lookup stays silent.

**For people who build Strata**
- The GitHub checks are green again on Windows and macOS: the CPU CMake preset builds with MSVC, the Python tool tests pass on a Windows checkout (line endings) and on a Mac, and the Windows config snapshot gets twice the time.

## Known problems

The engines are the 0.2.14 files, so the engine items of the 0.2.14 notes still hold:

- **Radeon on Linux (R9700): the driver pauses the card at times,** for 115 to 810 ms in engine starts. The engine prints "the graphics driver paused the GPU for N ms". Count on 11-14: 22 such lines in 25 starts.
- **Radeon R9700 on Linux: one engine start stalled** on its first prompt and the driver reset the card (IQ3_S, 4 KiB memory pages). The engine stopped itself after 60 seconds without progress. It happened once on 11-14, and we have not found the cause.
- **Radeon 780M on Linux (experimental opt-in): the GPU can reset on the first request after a start** ("MES failed to respond", then "GPU reset"; it recovers). With 0.2.14's setting: 2 resets in 43 starts on the test PC.
- **Linux, AMD Radeon RX 6000, RX 7900 and RX 9000 engines: they need the system library libatomic.so.1,** which the engine's bundled librocm_sysdeps_numa.so.1 loads. On a Linux system without it (seen in a container), the engine does not start. 0.2.15's update names the missing library and the package to install, for example `sudo apt install libatomic1`. The next engine build bundles the library. The Strix Halo and NVIDIA engines do not need it.
- **Mac: for a model whose list entry has no draft layer, the plan and the start say "Drafting: MTP" while nothing drafts.** The fix comes in the next release.
- **Peer mode (`--peer-device`, two cards) can fault on its first request,** in about 4% of fresh starts.
- **Radeon gfx1201: DFlash2 chosen by hand can stall on the prompt** (11 of 50 engines on 0.2.11). Auto picks MTP on these cards.
- **The first launch of a fresh install takes minutes** while the model and its drafter are prepared: 221 s on Strix Halo with DFlash2, and 762 s when MTP is chosen there (it includes the 5.2 GB MTP download and about 11 minutes of preparing it). Later launches took 51 to 59 s on that PC.
- **Not measured in 0.2.15:** the app's in-app update on Windows and on the Mac (measured on Linux); a model on the Mac app and Terminal 0.2.15 (both are signed and notarised by Apple, and the app's self-test passed 12 of 12 steps); the Qwen3.6 first-run install through the app's window (it ran through the app's own install interface, on a Linux PC with no desktop).

## Updating

- **App:** the in-app update offers 0.2.15, or download the installer below. On a Linux PC (Tesla P100, IQ3_XXS), the 0.2.14 AppImage found 0.2.15 under Settings > About, replaced itself and opened again by itself about 6 s after the update was confirmed. The chat was kept, and the model loaded again with DFlash2 in 197 s (184 s before the update).
- **Terminal:** run `strata update`. From a fresh 0.2.14.1 install on the same PC, `strata update` took 18 s: Control 0.1.60.1 to 0.1.61, the engine unchanged. The engine folders, the settings and the launch records were byte-identical before and after, and DFlash2 stayed the drafter after a restart.
- **Intel Arc (Linux) and the DGX Spark stay at 0.1.59.**

What we ran on the release files (this release's Controls and installers, through a test copy of its update feed; the engines came from the 0.2.14 release as they will for you):

| PC | Install | First start and drafter | Chats |
|---|---|---|---|
| Linux, 2x RTX A6000, Gyro-S | `install.sh`, 2 s; engine download 673 MB in 19 s | 138 s, DFlash2 (its 1.2 GB drafter downloaded on this start); output 146.2 tokens per second, 345 of 549 drafted tokens accepted | 3-turn recall and one tool use passed |
| Windows, Strix Halo, UD-Q4_K_XL | `install.ps1`, 4 s; engine download 275 MB in 37 s | 221 s, DFlash2 (prepares its drafter once); a restart takes 56 to 59 s | 3-turn recall in 16 s and one tool use in 4 s passed |
| Linux, Tesla P100 16 GB, IQ3_XXS | `install.sh`; the CUDA 12 engine | 131 s, DFlash2 (its drafter downloaded on this start) | 3-turn recall and one tool use passed |

- **The Windows installer:** installed as a standard user (no administrator) in 16 s on Strix Halo; its self-test passed 13 of 13 steps; uninstalling took 24 s and removed the program and its entry.
- **A chosen drafter after a restart (Strix Halo, UD-Q4_K_XL, Terminal):** each choice, then a restart with no drafting word:

| Chosen | First start | Restart, no word |
|---|---|---|
| MTP | MTP, 762 s (downloads and prepares the 5.2 GB MTP layer) | MTP, 52 s |
| DFlash2 | DFlash2, 51 s | DFlash2, 51 s |
| Off | no drafter, 51 s | no drafter, 51 s |
| Auto | DFlash2, 52 s | DFlash2, 52 s |

  A chat passed after each of the 8 starts. The same 8 starts on a Linux PC with a Tesla P100 (IQ3_XXS, Terminal): MTP 71 s then 65 s, DFlash2 65 then 67 s, Off 63 then 63 s, Auto (DFlash2) 71 then 108 s; each restart ran the drafter chosen before it, and every chat passed.

## Downloads

22 files, 2,264,729,261 bytes in all. Names, sizes and SHA-256 are in `SHA256SUMS.txt`.

- App installers for Windows (`Strata-0.2.15-windows-x64-setup.exe`), Linux (`Strata-0.2.15-linux-x86_64.AppImage`) and the Mac (`Strata-0.2.15-macos-arm64.dmg`), with `.sig` files for the in-app update (`Strata.app.tar.gz` for the Mac).
- Control 0.1.61 for Windows, Linux and the Mac; Control 0.1.59 for the DGX Spark (the same file as in 0.2.14).
- The DGX Spark engine and its DeepSeek engine, 0.1.59 (the same files as in 0.2.14).
- The feeds, `latest.json`, `install.sh`, `install.ps1`, `install-manifest.txt` and `SHA256SUMS.txt`.

The engines 0.1.60 and the two drafter files stay on the 0.2.14 release, and the Intel Arc engine and the DeepSeek engines for Windows, Linux and the Mac on the 0.2.13 release; the update feed downloads them from there.

| File | Bytes |
|---|---|
| Strata-0.2.15-windows-x64-setup.exe | 111,469,924 |
| Strata-0.2.15-linux-x86_64.AppImage | 302,934,520 |
| Strata-0.2.15-macos-arm64.dmg | 166,925,177 |
| Strata.app.tar.gz | 166,796,125 |
| strata-control-0.1.61-windows-x86_64.zip | 70,894,921 |
| strata-control-0.1.61-linux-x86_64.tar.gz | 97,550,582 |
| strata-control-0.1.61-macos-arm64.tar.gz | 48,715,939 |
| strata-control-0.1.59-linux-aarch64.tar.gz | 84,017,332 |
| strata-engine-0.1.59-linux-aarch64-cuda-cuda13.tar.gz | 660,873,738 |
| strata-dsv41-0.1.59-linux-aarch64-cuda-cuda13.tar.gz | 554,500,302 |


---

Strata is free and open source. If it runs well on your PC, a coffee keeps the work on it going:

<a href="https://buymeacoffee.com/strataengine"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me A Coffee" height="50"></a>
