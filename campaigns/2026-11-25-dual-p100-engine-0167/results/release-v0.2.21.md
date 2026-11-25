# Strata 0.2.21

The app and the Terminal are 0.2.21. All three engine families (`strata-engine`, `strata-inkling` and `strata-hy4`) and Control are updated to 0.1.67 on every supported platform and backend.

## What changes for you

- **Inkling 2 Mini is much faster on most cards.** Compared with 0.2.20 on the same machines:
  - **Long conversations:**
    - RTX 4090 after a 32K prompt: 92 instead of 29 tok/s (UD-Q4_K_XL) and 92 instead of 20 tok/s (SQ-20).
    - RTX 5090 Laptop 24 GB after a 30K prompt: 72 instead of 44 tok/s.
  - **Smaller cards:**
    - RTX 3060 Ti 8 GB, SQ-10: 43 instead of 11 tok/s.
    - RTX 5070 12 GB, SQ-10: 68 instead of 12.5 tok/s.
  - **Prompt reading:**
    - RTX 5090: 6,967 instead of 3,923 tok/s (UD-Q4_K_XL), 9,019 instead of 7,568 tok/s (SQ-20).
    - DGX Spark: +12% to +58%.
  - **Many users at once:**
    - RTX 5090 with 64 requests: 1,040–1,134 tok/s in total, 6–27% above 0.2.20.
    - 8 users: 15–27% faster on the RTX 4090, the RTX 5090 and the RTX 5090 Laptop.
  - **AMD RX 7900 XT, UD-IQ3_XXS:** 66 instead of 4.9 tok/s.
- **Agent sessions reuse their prompt** on every backend, Apple Silicon included. Long agent sessions no longer re-read the whole prompt on every turn.
- **The DSpark drafter works with Unsloth's re-uploaded GGUF model files.** 0.2.20 could not start UD models with the drafter on. Unsloth's new separate drafter file (`dspark-Inkling-2-Mini-Q8_0.gguf`, uploaded 23 November) is not read yet; Strata's own drafter download is not affected.
  - A single request is now sent to the slot the drafter runs in, so it gets the drafter's speed even with 2 to 4 slots. On an RTX 5090 Laptop with 2 to 3 slots: agent sessions 85 → 142–152 tok/s, chat 87 → 120 tok/s.
  - When the request lands in that slot, code is about 2x and chat about 1.4x faster.
  - At startup a short test decides whether the drafter is turned on for your card. The first start of a new setup takes about 3 minutes longer because of it.
- **Fixes:**
  - long-conversation crash (#6905);
  - Qwen "layer 0 never rang" on RTX 30-series and newer (#6713);
  - repeated engine crashes now stop after three tries with a clear message instead of restarting forever;
  - downloads are pinned so Unsloth re-uploads no longer break setup, and both GGUF layouts are accepted;
  - Inkling on CPUs with AVX-512 has a faster path, and AVX2-only CPUs keep working.
- **Qwen3.8-Flash-Next and HY-4 Flash:**
  - **Qwen:** one accuracy fix in prompt reading (#6776). It changes the order of one sum, so some answers can differ from 0.2.20 after a few tokens; the first-token choice was the same on every prompt we checked, and speed is the same.
  - **HY-4 Flash:** gives the same output as 0.2.20 in our checks on Strix Halo and on CPU.

## Known limits

- **Default slots:** on 24 GB RTX 40 / 50 cards the app now starts with 1 slot, which gives the best speed for one person and for long documents. You can raise it in the app.
- **32 slots is for short requests.** With long prompts (3K tokens and up) at 32 slots, each long request can wait several minutes for its first token. On cards up to 24 GB, and on the RTX 5090 at 64K context, a 32-slot start can fail to load. For long documents use 8 slots or fewer.
- **AMD RX 7900 XT / 7900 XTX with SQ-20:** decode is about 7% below 0.2.20. Workaround: `--vram-experts-gb 13.2 --ram-experts-gb 2.5`.
- **AMD 12 GB cards (RX 6700 XT class), Inkling:** about 13% below 0.2.20. Workaround: `--vram-experts-gb 8.5`.
- **Many slots:** with 16 or more slots on NVIDIA, the first reply after a long prompt is slightly less exact than with fewer slots. This was already the case in 0.2.20.

## Updating

- **App:** the in-app update offers 0.2.21, or download the installer below.
- **Terminal:** run `strata update`.
- **A clone of the repository:** run `UPDATE.bat` (Windows) or `./setup.sh --update`.

## Downloads

Total: 64 files, 13,380,684,413 bytes.

All `strata-engine`, `strata-inkling`, and `strata-hy4` 0.1.67 packages are freshly built and included directly in this release. Unchanged DFlash2 drafter packs stay on the 0.2.16 release and frozen DeepSeek 0.1.59 engines stay on the 0.2.13 release; the signed update feed resolves them automatically.

| File | Bytes |
|---|---|
| install-manifest.txt | 545 |
| install.ps1 | 16,236 |
| install.sh | 12,331 |
| latest.json | 2,134 |
| SHA256SUMS.txt | 6,967 |
| Strata-0.2.21-linux-x86_64.AppImage | 300,874,232 |
| Strata-0.2.21-linux-x86_64.AppImage.sig | 428 |
| Strata-0.2.21-macos-arm64.dmg | 161,649,421 |
| Strata-0.2.21-windows-x64-setup.exe | 110,822,947 |
| Strata-0.2.21-windows-x64-setup.exe.sig | 428 |
| strata-control-0.1.67-linux-aarch64.tar.gz | 78,661,725 |
| strata-control-0.1.67-linux-x86_64.tar.gz | 94,744,578 |
| strata-control-0.1.67-macos-arm64.tar.gz | 45,913,581 |
| strata-control-0.1.67-windows-x86_64.zip | 67,951,846 |
| strata-engine-0.1.67-linux-aarch64-cuda-cuda13.tar.gz | 584,549,716 |
| strata-engine-0.1.67-linux-x86_64-cuda-cuda12.tar.gz | 782,727,173 |
| strata-engine-0.1.67-linux-x86_64-cuda-cuda13.tar.gz | 593,438,681 |
| strata-engine-0.1.67-linux-x86_64-hip-halo.tar.gz | 270,351,405 |
| strata-engine-0.1.67-linux-x86_64-hip-rx6000.tar.gz | 191,895,212 |
| strata-engine-0.1.67-linux-x86_64-hip-rx7900.tar.gz | 276,791,289 |
| strata-engine-0.1.67-linux-x86_64-hip-rx9070.tar.gz | 638,192,328 |
| strata-engine-0.1.67-linux-x86_64-sycl.tar.gz | 189,250,285 |
| strata-engine-0.1.67-macos-arm64-metal.tar.gz | 2,791,521 |
| strata-engine-0.1.67-windows-x86_64-cuda-cuda12.tar.gz | 754,363,448 |
| strata-engine-0.1.67-windows-x86_64-cuda-cuda13.tar.gz | 494,708,745 |
| strata-engine-0.1.67-windows-x86_64-hip-rdna2.tar.gz | 167,428,763 |
| strata-engine-0.1.67-windows-x86_64-hip-rdna3.tar.gz | 220,409,979 |
| strata-engine-0.1.67-windows-x86_64-hip-rx9070.tar.gz | 537,060,987 |
| strata-feed-linux-aarch64.json | 4,391 |
| strata-feed-linux-aarch64.json.sig | 151 |
| strata-feed.json | 37,347 |
| strata-feed.json.sig | 151 |
| strata-hy4-0.1.67-linux-aarch64-cuda-cuda13.tar.gz | 552,969,111 |
| strata-hy4-0.1.67-linux-x86_64-cuda-cuda12.tar.gz | 618,581,267 |
| strata-hy4-0.1.67-linux-x86_64-cuda-cuda13.tar.gz | 447,664,657 |
| strata-hy4-0.1.67-linux-x86_64-hip-halo.tar.gz | 96,239,795 |
| strata-hy4-0.1.67-linux-x86_64-hip-rx6000.tar.gz | 98,501,591 |
| strata-hy4-0.1.67-linux-x86_64-hip-rx7900.tar.gz | 108,173,982 |
| strata-hy4-0.1.67-linux-x86_64-hip-rx9070.tar.gz | 99,904,955 |
| strata-hy4-0.1.67-linux-x86_64-sycl.tar.gz | 98,303,452 |
| strata-hy4-0.1.67-macos-arm64-metal.tar.gz | 449,692 |
| strata-hy4-0.1.67-windows-x86_64-cuda-cuda12.tar.gz | 590,378,138 |
| strata-hy4-0.1.67-windows-x86_64-cuda-cuda13.tar.gz | 426,276,406 |
| strata-hy4-0.1.67-windows-x86_64-hip-rdna2.tar.gz | 56,293,313 |
| strata-hy4-0.1.67-windows-x86_64-hip-rdna3.tar.gz | 60,531,083 |
| strata-hy4-0.1.67-windows-x86_64-hip-rx9070.tar.gz | 57,614,077 |
| strata-hy4-0.1.67-windows-x86_64-hip-strix.tar.gz | 53,393,148 |
| strata-inkling-0.1.67-linux-aarch64-cuda-cuda13.tar.gz | 544,793,302 |
| strata-inkling-0.1.67-linux-x86_64-cuda-cuda12.tar.gz | 616,149,715 |
| strata-inkling-0.1.67-linux-x86_64-cuda-cuda13.tar.gz | 440,413,326 |
| strata-inkling-0.1.67-linux-x86_64-hip-halo.tar.gz | 93,816,747 |
| strata-inkling-0.1.67-linux-x86_64-hip-rx6000.tar.gz | 94,149,970 |
| strata-inkling-0.1.67-linux-x86_64-hip-rx7900.tar.gz | 96,399,298 |
| strata-inkling-0.1.67-linux-x86_64-hip-rx9070.tar.gz | 94,507,599 |
| strata-inkling-0.1.67-linux-x86_64-sycl.tar.gz | 90,823,193 |
| strata-inkling-0.1.67-macos-arm64-metal.tar.gz | 832,717 |
| strata-inkling-0.1.67-windows-x86_64-cuda-cuda12.tar.gz | 588,490,782 |
| strata-inkling-0.1.67-windows-x86_64-cuda-cuda13.tar.gz | 419,139,591 |
| strata-inkling-0.1.67-windows-x86_64-hip-rdna2.tar.gz | 51,873,649 |
| strata-inkling-0.1.67-windows-x86_64-hip-rdna3.tar.gz | 54,068,695 |
| strata-inkling-0.1.67-windows-x86_64-hip-rx9070.tar.gz | 52,209,190 |
| strata-inkling-0.1.67-windows-x86_64-hip-strix.tar.gz | 51,565,846 |
| Strata.app.tar.gz | 161,516,751 |
| Strata.app.tar.gz.sig | 404 |

## 0.2.21.1 (Control update, 24 November)

This update changes only Strata Control (version 0.1.68), the part that sets up and starts your models. The app installers and the engines (0.1.67) stay as they are, so the app still says 0.2.21. Your models and settings are not touched.

- **AMD graphics cards, Inkling 2 Mini, long conversations (#7022).** Setup now keeps room on the card for the first 32K tokens of a conversation and no more. Before, it kept room for the whole context you chose, so at 128K on a 16 GB card only 3.9 GiB of the model's experts went on the card and the rest ran on the processor. Now 9.1 GiB go on the card, the same as at 32K. Measured on a Linux RDNA4 card limited to 16 GB, SQ-15 at 128K: answers after a 100K-token document came at 22 instead of 13 tokens per second (24 with the fp8 conversation memory), and reading the 100K-token document took 380 seconds instead of 438. When a very long conversation outgrows the free memory on the card, the engine moves its conversation memory to RAM: that makes the answers slower (5.7 tokens per second at 200K tokens in our test), it does not stop them. 8K and 32K setups plan as before.
- **AMD cards: your choice of fp8 or fp16 conversation memory is planned as chosen.** Setup used to plan with fp16 on cards above 13 GiB even when you had chosen fp8, which gave away room for experts. With fp8 at 128K on the 16 GB card, 10.0 GiB of experts go on the card.
- **AMD cards: a little spare room in the RAM limit.** When a plan fills the card and the RAM and leaves nothing for the SSD, setup now writes the RAM limit a little larger (the bigger of 0.75 GiB or 5 percent of the experts), so the engine does not stream a few dozen experts from the SSD. Measured on the same card at 32K: speed within 1 percent (40.4 against 39.8 tokens per second on code, 47.9 against 47.4 on prose), the first answer starts 8 to 15 percent sooner.
- **Linux Terminal-only installs (#7012).** `strata install` now makes the install folder before it writes the run config. A fresh install used to stop with `FileNotFoundError` on a `.json.tmp` file.
- **Other cards are unchanged.** NVIDIA, Apple, Intel and CPU setups write exactly the same plans as 0.2.21 (we compared 12,960 planned setups and the plans on an RTX 5070). The same goes for AMD unified-memory chips (Strix Halo, Radeon 780M).
- **Not tested on Windows.** The measurements above are from Linux. A Windows card near full memory may slow down earlier than Linux does when the conversation memory outgrows the card.

### How to get it

- **Terminal:** run `strata update`. It installs Control 0.1.68 and says the engine is current.
- **Desktop app:** Settings, Updates, check for updates, then Update. Control is installed and used from the next start of the app. There is no new installer to download. **After the update, quit Strata fully (also from the tray icon) and start it again.** Until then the chat says "Agent work is paused for the Strata update" (#7099). The restart clears it, and the next app update fixes it.
- **New installs** with `install.sh` or `install.ps1` get Control 0.1.68 from the start.

---

Strata is free and open source. If it runs well on your PC, a coffee keeps the work on it going:

<a href="https://buymeacoffee.com/strataengine"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me A Coffee" height="50"></a>




