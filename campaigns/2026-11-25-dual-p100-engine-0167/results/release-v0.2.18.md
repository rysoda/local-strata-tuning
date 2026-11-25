# Strata 0.2.18

The app and the Terminal are 0.2.18. The engines (`strata-engine` and the new `strata-hy4` shape engine) are 0.1.64 on every platform, and so is Control, the program that installs and updates them. The update feeds are sequence 130 (shared) and 126 (`linux-aarch64`).

## What changes for you

- **Native Tencent Hy4-Flash support (`strata-hy4` 0.1.64).** Run Tencent's 220B-parameter (12B active, 64B Engram lookup, up to 1M context, text + vision) **Hy4-Flash** locally across Windows, Linux, macOS Apple Silicon, and DGX Spark (`linux-aarch64`).
- **Three Strata Quantization packs (`strata-engine/Hy4-Flash-Strata`)**:
  - **SQ-64** (`129.61 GB` on disk including `Engram-Q8`): runs from **64 GiB of RAM** with an 8, 12, or 16 GiB GPU.
  - **SQ-96** (`157.16 GB` on disk): tuned for **96 GiB** systems (including Olares One and 96–128 GiB desktops/laptops).
  - **SQ-128** (`181.23 GB` on disk): closest to BF16 (`0.0879` reasoning mean KL), for **128 GiB+** systems and unified-memory workstations.
  - **Built-in `DFly2` speculative decoding** and **native Vision (`Hy4-Flash-Vision.strata`, 0.93 GB)** are supported out of the box in both the Desktop app and `strata launch`.
- **15 ready-made `strata-hy4` 0.1.64 packages** in `shape_engines`, fetched automatically on demand when you choose a Hy4-Flash pack:
  - **Windows `x86_64`:** `cuda-cuda13`, `cuda-cuda12`, `hip-strix` (`gfx1151`), `hip-rx9070` (`gfx1200`/`gfx1201`), `hip-rdna3` (`gfx1100`–`gfx1103`), `hip-rdna2` (`gfx1030`–`gfx1032`).
  - **Linux `x86_64`:** `cuda-cuda13`, `cuda-cuda12`, `hip-halo` (`gfx1151`), `hip-rx9070`, `hip-rx7900`, `hip-rx6000`, and unified `sycl` (Intel Arc A-series & Battlemage B-series).
  - **macOS `arm64`:** `metal` (Metal 3 & Metal 4 cooperative tensor / residency sets, signed & Apple-notarized).
  - **Linux `aarch64`:** `cuda-cuda13` (NVIDIA Grace Blackwell / DGX Spark GB10).
- **Update as usual.** Your existing Qwen and DeepSeek models, chats, and settings stay untouched.

## Hy4-Flash engine highlights

- **NVIDIA CUDA (`sm_70`–`sm_120`):** `Tree-8` CUDA Graph capture and replay across all 38 recomputed rows (bitwise-exact match with ungraphed execution), `MLA_CAUSAL` split-K batch invariance, 8-thread `384 MiB` bounce hybrid prefill, dynamic `vcache` sizing, and `AVX-VNNI` (`k2_vnni`) `1.5x` faster CPU cold-expert kernels on Arrow Lake / hybrid CPUs. Up to **240 tok/s** decode (`4,015 tok/s` prompt) on RTX PRO 6000 and **90–111 tok/s** (`1,694 tok/s` prompt at 128K context) on RTX 5090.
- **Apple Silicon Metal (`macos-arm64`):** Metal 4 residency sets + cooperative tensor decode/prefill kernels, reaching **69–110 tok/s** decode (`1,215 tok/s` prompt) on M5 Max 128 GB.
- **AMD ROCm / HIP (`gfx1151`, `gfx120x`, `gfx110x`, `gfx103x`):** native RDNA4, RDNA3, RDNA2, and Strix Halo unified-memory execution (**62 tok/s** on R9700 / RX 9070 XT; **51–60 tok/s** on Ryzen AI Max+ 395 Strix Halo 128 GB), plus Windows `FILE_FLAG_NO_BUFFERING` direct cold-SSD streaming.
- **Intel Arc SYCL (`linux-x86_64-sycl`) & DGX Spark (`linux-aarch64`):** unified fat-SPIR-V Intel Arc package and native Grace Blackwell `sm_121` build (**43.9 tok/s** decode, **924 tok/s** prompt on GB10).
- **Desktop App & Terminal (`strata launch`):** Guided Setup and the Models view show hardware-fit badges for `SQ-64`, `SQ-96`, and `SQ-128`, resume partial multi-part HTTP downloads cleanly, attach missing `Hy4-Flash-Vision.strata` when image support is enabled on an existing text pack, and support mid-stream `Stop` + multi-turn recovery and image tool calls.

## Updating

- **App:** the in-app update offers 0.2.18, or download the installer below.
- **Terminal:** run `strata update`.
- **A clone of the repository:** run `UPDATE.bat` (Windows) or `./setup.sh --update`.

## Downloads

Total: 49 files, 10,026,027,889 bytes.

The older DeepSeek engines 0.1.59 for Windows, Linux and the Mac stay on the 0.2.13 release, and the update feed downloads them from there. The two DFlash2 drafter packs (`qwen3.8-flash-next-dflash2.strata1.q4_0-bf16sel.pack` and `...-selq4.pack`, 862 MB together) did not change and stay on the 0.2.16 release; the update feed downloads them from there too.

| File | Bytes |
|---|---|
| install-manifest.txt | 545 |
| install.ps1 | 16,171 |
| install.sh | 12,104 |
| latest.json | 2,134 |
| SHA256SUMS.txt | 5,181 |
| Strata-0.2.18-linux-x86_64.AppImage | 300,505,592 |
| Strata-0.2.18-linux-x86_64.AppImage.sig | 428 |
| Strata-0.2.18-macos-arm64.dmg | 161,177,715 |
| Strata-0.2.18-windows-x64-setup.exe | 109,432,582 |
| Strata-0.2.18-windows-x64-setup.exe.sig | 428 |
| strata-control-0.1.64-linux-aarch64.tar.gz | 78,420,817 |
| strata-control-0.1.64-linux-x86_64.tar.gz | 94,485,451 |
| strata-control-0.1.64-macos-arm64.tar.gz | 45,655,163 |
| strata-control-0.1.64-windows-x86_64.zip | 67,675,044 |
| strata-engine-0.1.64-linux-aarch64-cuda-cuda13.tar.gz | 581,518,581 |
| strata-engine-0.1.64-linux-x86_64-cuda-cuda12.tar.gz | 768,054,574 |
| strata-engine-0.1.64-linux-x86_64-cuda-cuda13.tar.gz | 580,286,484 |
| strata-engine-0.1.64-linux-x86_64-hip-halo.tar.gz | 270,228,559 |
| strata-engine-0.1.64-linux-x86_64-hip-rx6000.tar.gz | 192,881,609 |
| strata-engine-0.1.64-linux-x86_64-hip-rx7900.tar.gz | 276,957,810 |
| strata-engine-0.1.64-linux-x86_64-hip-rx9070.tar.gz | 638,475,355 |
| strata-engine-0.1.64-linux-x86_64-sycl.tar.gz | 188,053,871 |
| strata-engine-0.1.64-macos-arm64-metal.tar.gz | 2,696,355 |
| strata-engine-0.1.64-windows-x86_64-cuda-cuda12.tar.gz | 739,714,160 |
| strata-engine-0.1.64-windows-x86_64-cuda-cuda13.tar.gz | 487,584,992 |
| strata-engine-0.1.64-windows-x86_64-hip-rdna2.tar.gz | 167,557,726 |
| strata-engine-0.1.64-windows-x86_64-hip-rdna3.tar.gz | 220,237,296 |
| strata-engine-0.1.64-windows-x86_64-hip-rx9070.tar.gz | 537,170,435 |
| strata-feed-linux-aarch64.json | 3,723 |
| strata-feed-linux-aarch64.json.sig | 151 |
| strata-feed.json | 26,999 |
| strata-feed.json.sig | 151 |
| strata-hy4-0.1.64-linux-aarch64-cuda-cuda13.tar.gz | 552,768,139 |
| strata-hy4-0.1.64-linux-x86_64-cuda-cuda12.tar.gz | 618,314,095 |
| strata-hy4-0.1.64-linux-x86_64-cuda-cuda13.tar.gz | 447,410,737 |
| strata-hy4-0.1.64-linux-x86_64-hip-halo.tar.gz | 95,796,091 |
| strata-hy4-0.1.64-linux-x86_64-hip-rx6000.tar.gz | 98,014,210 |
| strata-hy4-0.1.64-linux-x86_64-hip-rx7900.tar.gz | 104,826,681 |
| strata-hy4-0.1.64-linux-x86_64-hip-rx9070.tar.gz | 99,512,784 |
| strata-hy4-0.1.64-linux-x86_64-sycl.tar.gz | 95,455,697 |
| strata-hy4-0.1.64-macos-arm64-metal.tar.gz | 405,650 |
| strata-hy4-0.1.64-windows-x86_64-cuda-cuda12.tar.gz | 590,171,835 |
| strata-hy4-0.1.64-windows-x86_64-cuda-cuda13.tar.gz | 426,088,482 |
| strata-hy4-0.1.64-windows-x86_64-hip-rdna2.tar.gz | 56,086,091 |
| strata-hy4-0.1.64-windows-x86_64-hip-rdna3.tar.gz | 60,568,471 |
| strata-hy4-0.1.64-windows-x86_64-hip-rx9070.tar.gz | 57,509,958 |
| strata-hy4-0.1.64-windows-x86_64-hip-strix.tar.gz | 53,260,865 |
| Strata.app.tar.gz | 160,999,513 |
| Strata.app.tar.gz.sig | 404 |

---

Strata is free and open source. If it runs well on your PC, a coffee keeps the work on it going:

<a href="https://buymeacoffee.com/strataengine"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me A Coffee" height="50"></a>
