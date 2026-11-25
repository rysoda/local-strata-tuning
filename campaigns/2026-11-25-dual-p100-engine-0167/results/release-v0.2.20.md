# Strata 0.2.20

The app and the Terminal are 0.2.20. All three engine families (`strata-engine`, `strata-inkling`, and `strata-hy4`) and Control are updated to 0.1.66 across every supported platform and backend. The update feeds are sequence 132 (shared) and 128 (`linux-aarch64`).

## What changes for you

- **Unified 4-tier GPU + RAM + CPU + SSD Mixture-of-Experts execution across Qwen3.8-Flash-Next, HY-4 Flash, and Inkling 2 Mini — down to 4 GiB GPUs.**
  - All three MoE families now share Strata's adaptive 4-tier planner: dense trunk + elastic/quantized KV on GPU (with automatic `--kv-offload auto` host KV offloading for 32K+ context on mid-VRAM cards), hot experts in remaining VRAM (down to `0` VRAM experts cleanly on **4 GiB / 6 GiB** WDDM & Linux GPUs), cold experts in pageable RAM with persistent SIMD CPU worker compute + async PCIe miss-sharing, and SSD Engram / expert streaming — plus first-class **GPU+SSD only** (`--ssd-experts --ram-experts-gb 0`) and **CPU+SSD only** modes.
  - **Multi-GPU `--layer-split auto` (`2..4` GPUs)** now works seamlessly across Qwen3.8-Flash-Next, HY-4 Flash, and Inkling 2 Mini.
- **Major Unsloth GGUF & Strata Quant speedups across every hardware tier (`4 GB` to `32 GB+`, DGX Spark, Strix Halo, Apple Metal, AMD RDNA2/3/3.5/4, Intel Arc SYCL, NVIDIA Pascal–Blackwell):**
  - **Lossless direct `GGUF_RAW` Inkling 2 Mini execution (`UD-Q4_K_XL`, `Q8_0`, `UD-IQ4_XS`, `UD-IQ3_XXS`, `UD-Q6_K_XL`, `UD-Q5_K_XL`, `UD-Q3_K_XL`, `UD-Q2_K_XL`)** with fixed DSpark speculative drafter (**`9.5x` speedup, `6.5 -> 61.9 tok/s` on 12 GB GPUs**; **`73.4 tok/s` multi-buffer `SQ-15`/`SQ-20` on Apple Silicon**).
  - **NVIDIA CUDA (`sm_60..sm_121`, including Tesla V100 `sm_70`):** all 13 Unsloth expert pairs enabled in fused `EXP_MODE=8` (**`1.04x–1.67x`** faster MoE decode, up to **`2.58x`** down projection) + 10 INT8 Tensor Core dense formats (**`1.78x–3.26x`** faster DFlash2 verify & chunked prefill).
  - **Apple Silicon Metal:** native `IQ3_XXS`, `Q2_K`, `Q3_K`, `Q8_0`, `NVFP4`, and halved-load `W8<IQ4_XS/IQ4_NL>` across decode and ragged `moe_mm` prefill (**up to `526 GB/s` / `89.9%` peak bandwidth and `6,769 tok/s` prefill on M5 Max**).
  - **AMD HIP (`RDNA2 / RDNA3 / RDNA3.5 Strix Halo / RDNA4`):** unified Wave32 WMMA prefill (**`70.7 TFLOPS` dense, `28.5–36.7 TFLOPS` fused dequant-to-LDS**) + 6-op `v_perm_b32` LUT16 Wave32 DP4A decode (**`451–583 GB/s`**).
  - **Intel Arc SYCL (`Alchemist` & `Battlemage`):** hoisted multi-token `Split<TY>`/`KqSplit<TY>` + SG16 XMX SLM decoders (**`1.37x–2.73x` faster across `IQ3_XXS`, `Q8_0`, `IQ4_XS`, `Q4_K`, and `NVFP4`**).
  - **CPU Cold-Expert SIMD & Tier Sizing:** **`5.59x–5.95x`** faster `quantize_q8_K`, **`+16.5%..+54.8%`** faster AVX2/AVX-512 cold-expert dot kernels (`Q8_0 +54.8%`, `IQ4_XS +32.7%`, `Q4_K +26.6%`), and exact heterogeneous Unsloth per-layer slot sizing (`#4870`, `#6354`).
- **HY-4 Flash `4.27x` hybrid RAM+VRAM boost & Intel Raptor Lake crash fix (`strata-hy4` 0.1.66 across all 15 platforms):**
  - Boosts `RTX 5090 + 128 GB DDR5` `SQ-64` generation **`30 -> 128.25 tok/s` (`4.27x`)** and Intel Arc Pro B70 SYCL prefill **`4.11x`**.
  - Fixes `0xC000001D` `STATUS_ILLEGAL_INSTRUCTION` crashes on Intel 12th/13th/14th-Gen Alder Lake & Raptor Lake CPUs (`#6541`, `#6570`, `0` EVEX `zmm` instructions in AVX2 translation units).
- **Critical `NVFP4`, Long-Context `NaN` (`#879`), WDDM, & Setup Stability Fixes:**
  - **Fixed `NVFP4` mixed-language / garbled output & `0%` speculative acceptance** (`#6575`, `#6576`, `#6577`, `#6584`, `#6616`, `#6634`) by restoring per-expert `L.s_down` tail scaling in `use_sub8` / multi-token / SYCL / Metal / HIP paths, `L.had_block == 0` guards on fused `EXP_MODE=8`, and 2-byte-aligned mixed-blob loads.
  - **Fixed `24K–45K` long-prompt `#879` non-finite (`NaN`) outputs** (`#6431`) by eliminating `65,535` CUDA/HIP/SYCL/Metal grid-dimension overflow and `0/0` zero-amax quantization, plus automatic `--kv-offload auto` on `strata-inkling` (`32K+` context without VRAM spillover).
  - **Fixed Windows WDDM `0.2.15 -> 0.2.19` regression on 16 GB RTX 4070 Ti SUPER (`IQ3_XXS`)**, RX 9060 XT `NaN` guards, `SQ-20` `'int' object has no attribute 'get'` setup bug, `hy4-flash-sq-64` tokenizer auto-provisioning, and `exit code 3` startup/spill failures (`#6450`–`#6634`).

## Updating

- **App:** the in-app update offers 0.2.20, or download the installer below.
- **Terminal:** run `strata update`.
- **A clone of the repository:** run `UPDATE.bat` (Windows) or `./setup.sh --update`.

## Downloads

Total: 64 files, 13,375,755,296 bytes.

All `strata-engine`, `strata-inkling`, and `strata-hy4` 0.1.66 packages are freshly built and included directly in this release. Unchanged DFlash2 drafter packs stay on the 0.2.16 release and frozen DeepSeek 0.1.59 engines stay on the 0.2.13 release; the signed update feed resolves them automatically.

| File | Bytes |
|---|---|
| install-manifest.txt | 545 |
| install.ps1 | 16,236 |
| install.sh | 12,331 |
| latest.json | 2,134 |
| SHA256SUMS.txt | 6,967 |
| Strata-0.2.20-linux-x86_64.AppImage | 300,771,832 |
| Strata-0.2.20-linux-x86_64.AppImage.sig | 428 |
| Strata-0.2.20-macos-arm64.dmg | 161,516,848 |
| Strata-0.2.20-windows-x64-setup.exe | 109,621,975 |
| Strata-0.2.20-windows-x64-setup.exe.sig | 428 |
| strata-control-0.1.66-linux-aarch64.tar.gz | 78,576,646 |
| strata-control-0.1.66-linux-x86_64.tar.gz | 94,663,788 |
| strata-control-0.1.66-macos-arm64.tar.gz | 45,823,532 |
| strata-control-0.1.66-windows-x86_64.zip | 67,853,572 |
| strata-engine-0.1.66-linux-aarch64-cuda-cuda13.tar.gz | 584,529,893 |
| strata-engine-0.1.66-linux-x86_64-cuda-cuda12.tar.gz | 782,739,940 |
| strata-engine-0.1.66-linux-x86_64-cuda-cuda13.tar.gz | 591,563,326 |
| strata-engine-0.1.66-linux-x86_64-hip-halo.tar.gz | 270,342,555 |
| strata-engine-0.1.66-linux-x86_64-hip-rx6000.tar.gz | 191,888,642 |
| strata-engine-0.1.66-linux-x86_64-hip-rx7900.tar.gz | 276,780,592 |
| strata-engine-0.1.66-linux-x86_64-hip-rx9070.tar.gz | 638,192,389 |
| strata-engine-0.1.66-linux-x86_64-sycl.tar.gz | 189,245,164 |
| strata-engine-0.1.66-macos-arm64-metal.tar.gz | 2,786,836 |
| strata-engine-0.1.66-windows-x86_64-cuda-cuda12.tar.gz | 754,388,005 |
| strata-engine-0.1.66-windows-x86_64-cuda-cuda13.tar.gz | 494,695,625 |
| strata-engine-0.1.66-windows-x86_64-hip-rdna2.tar.gz | 167,421,956 |
| strata-engine-0.1.66-windows-x86_64-hip-rdna3.tar.gz | 220,395,581 |
| strata-engine-0.1.66-windows-x86_64-hip-rx9070.tar.gz | 537,054,165 |
| strata-feed-linux-aarch64.json | 4,420 |
| strata-feed-linux-aarch64.json.sig | 151 |
| strata-feed.json | 37,347 |
| strata-feed.json.sig | 151 |
| strata-hy4-0.1.66-linux-aarch64-cuda-cuda13.tar.gz | 552,956,374 |
| strata-hy4-0.1.66-linux-x86_64-cuda-cuda12.tar.gz | 618,573,796 |
| strata-hy4-0.1.66-linux-x86_64-cuda-cuda13.tar.gz | 447,658,381 |
| strata-hy4-0.1.66-linux-x86_64-hip-halo.tar.gz | 96,236,789 |
| strata-hy4-0.1.66-linux-x86_64-hip-rx6000.tar.gz | 98,498,569 |
| strata-hy4-0.1.66-linux-x86_64-hip-rx7900.tar.gz | 108,169,852 |
| strata-hy4-0.1.66-linux-x86_64-hip-rx9070.tar.gz | 99,901,300 |
| strata-hy4-0.1.66-linux-x86_64-sycl.tar.gz | 98,380,586 |
| strata-hy4-0.1.66-macos-arm64-metal.tar.gz | 449,681 |
| strata-hy4-0.1.66-windows-x86_64-cuda-cuda12.tar.gz | 590,372,530 |
| strata-hy4-0.1.66-windows-x86_64-cuda-cuda13.tar.gz | 426,274,413 |
| strata-hy4-0.1.66-windows-x86_64-hip-rdna2.tar.gz | 56,290,376 |
| strata-hy4-0.1.66-windows-x86_64-hip-rdna3.tar.gz | 60,529,065 |
| strata-hy4-0.1.66-windows-x86_64-hip-rx9070.tar.gz | 57,612,650 |
| strata-hy4-0.1.66-windows-x86_64-hip-strix.tar.gz | 53,390,659 |
| strata-inkling-0.1.66-linux-aarch64-cuda-cuda13.tar.gz | 555,367,350 |
| strata-inkling-0.1.66-linux-x86_64-cuda-cuda12.tar.gz | 612,861,422 |
| strata-inkling-0.1.66-linux-x86_64-cuda-cuda13.tar.gz | 438,417,928 |
| strata-inkling-0.1.66-linux-x86_64-hip-halo.tar.gz | 93,717,207 |
| strata-inkling-0.1.66-linux-x86_64-hip-rx6000.tar.gz | 94,032,013 |
| strata-inkling-0.1.66-linux-x86_64-hip-rx7900.tar.gz | 96,248,735 |
| strata-inkling-0.1.66-linux-x86_64-hip-rx9070.tar.gz | 94,393,693 |
| strata-inkling-0.1.66-linux-x86_64-sycl.tar.gz | 90,676,964 |
| strata-inkling-0.1.66-macos-arm64-metal.tar.gz | 791,747 |
| strata-inkling-0.1.66-windows-x86_64-cuda-cuda12.tar.gz | 585,222,130 |
| strata-inkling-0.1.66-windows-x86_64-cuda-cuda13.tar.gz | 417,189,270 |
| strata-inkling-0.1.66-windows-x86_64-hip-rdna2.tar.gz | 51,755,022 |
| strata-inkling-0.1.66-windows-x86_64-hip-rdna3.tar.gz | 53,916,555 |
| strata-inkling-0.1.66-windows-x86_64-hip-rx9070.tar.gz | 52,095,635 |
| strata-inkling-0.1.66-windows-x86_64-hip-strix.tar.gz | 51,464,561 |
| Strata.app.tar.gz | 161,375,639 |
| Strata.app.tar.gz.sig | 404 |

## Thanks

Work from these pull requests is in 0.2.20. Thank you:

- @6700xtdude-gif: #6536
- @baptisterajaut: #6520
- @cobra91: #6406
- @criskurtin: #6451
- @Cyb3rb1ade: #6527
- @ddm187: #6565
- @Drewlius: #6512
- @gcp: #6550
- @kgmkm: #6610
- @li-yifei: #6576, #6577
- @Mark-1982: #6425, #6430
- @midhatn: #6529
- @mnott: #6538, #6539, #6540
- @nmqx: #6581, #6582, #6586
- @noahark: #6554
- @orkun-soylu: #6562
- @rriggs: #6524, #6534
- @Vop3p: #6532, #6549
- @xiangyuT: #6566, #6567
- @YusenZhang0601: #6543, #6544, #6545, #6546, #6547, #6548
- @zapabob: #6571

---

Strata is free and open source. If it runs well on your PC, a coffee keeps the work on it going:

<a href="https://buymeacoffee.com/strataengine"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me A Coffee" height="50"></a>
