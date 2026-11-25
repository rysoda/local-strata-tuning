# Selected arguments: what they do

[Campaign summary](README.md) · [Measured results and limitations](REPORT.md) · [Native deployment and rollback](DEPLOYMENT.md) · [Redacted scientific profile](configs/shareable/recommended.json)

These are the selected settings for **engine 0.1.67 / Control 0.1.68**, two P100 16GB cards and Qwen3.8-Flash-Next IQ3_S at 256K context. Some are engine arguments; others are configuration fields or environment variables. Most were retained from the previous tuning—not every row is a newly discovered optimization.

## GPU placement and memory

| Setting | What it does |
|---|---|
| GPUs `0,1` / `CUDA_VISIBLE_DEVICES=0,1` | Uses only the two P100s; excludes the 1080 Ti. |
| `--layer-split 24` | GPU0 handles layers **0–23**, GPU1 handles **24–47** and the output head. |
| `--trim-stage-weights` | Each GPU stores only its own layers' dense weights, freeing VRAM for experts. |
| `--expert-cache auto` | Fits as many expert weights into available VRAM as practical, after other allocations and reserves. |
| `--expert-profile …` | Supplies initial expert-cache rankings. **It does not prune experts.** |
| `--adapt-every 1` | Frequently updates the expert cache to follow the workload. |
| `--vram-reserve-mib 640` | Leaves a **640 MiB allocation reserve** on the first P100. |
| `--vram-reserve-later-mib 896` | Leaves **896 MiB** on the second P100. |

Reserves are allocation targets, not guaranteed minimum free VRAM under every workload. Candidate stress checks sampled at least 548/974 MiB free; see the report for memory and cooling limits.

## Prompt processing and generation

| Setting | What it does |
|---|---|
| `--prefill auto` | Chooses a prompt-processing chunk size that fits available memory. |
| **`--prefill-pipe 1`** | Balances the existing chunk count across the GPU stages. Roughly 12K-token benchmark prompts used two roughly 6K chunks instead of 8K plus a smaller remainder. This delivered the repeatable additional prefill gain. |
| `--pipeline-windows 2` | Overlaps speculative verification windows across the two cards—not two simultaneous requests. |
| `--mtp …` / `drafting=mtp` | Loads the existing draft layer, which proposes tokens for the target model to verify. Uses MTP rather than DFlash2. |
| `--spec 4` | Sets the normal MTP draft window to four tokens; prompt lookup can extend it. |
| `--spec-min-p 0.5` | Controls how confident the drafter must be before extending its proposal. It is not the target model's sampling temperature. |
| `--prompt-cache-spread` | Keeps checkpoints distributed through conversation history, helping reuse after earlier history edits. No fresh-prefill throughput gain is attributed to this flag. |
| `--pool-tasks 36` | Divides CPU expert work into tasks. **This is not 36 CPU threads.** |
| `STRATA_MTP_STAGE0=0` | Keeps MTP on the **last P100**, which tested better than first-card placement. |

`--prefill-pipe 1` selects balanced chunking; the `1` does not mean one GPU or one pipeline window. Against the nearby new-engine-only reference, the selected configuration improved prefill by **7.5%**; its decode effect was unresolved with the quick samples. The overall old-engine-to-selected comparison improved prefill by **21.7%**, with decode essentially unchanged. Do not attribute the entire upgrade gain to this flag.

## Context and quality

| Setting | What it does |
|---|---|
| `--max-context 262144` | Retains **256K context capacity**. |
| `--kv int8` | Uses the existing 8-bit attention cache. Target model weights are unchanged. |
| `--kv-resident 32768` | Keeps a 32K-cell working portion per QSA layer in VRAM, backed by the full cache in pinned RAM. **It does not limit context to 32K.** |
| `STRATA_ROUTE_PRIOR=0` | Disables that routing approximation. |
| `STRATA_ROUTE_TAIL_SKIP=0` | Disables rarely used expert skipping; retains full expert routing. |

The inherited `STRATA_PCIE_BALANCE=1` concerns balancing CPU computation against PCIe transfers for expert misses. The documented per-layer optimization is single-GPU-specific; it is not credited as a gain in this layer-split campaign. The engine also has its own measured PCIe-share rules.

Existing reasoning behavior is retained. Reference and candidate each passed seven functional/tool/recall smoke checks, including 230146 actual prompt tokens. These checks are not comprehensive intelligence equivalence or a guarantee of bit-identical answers across engine versions.

## Native serving configuration

| Setting | What it does |
|---|---|
| `parallel=1` | Serves one inference request at a time; other requests can queue. |
| `split_engine=off` | Disables the alternative all-cards split engine. **It does not disable our 24/24 layer split.** |
| `--vision` / CPU image encoder | Retains image-input support using the CPU helper. Picture understanding was not benchmarked in this text campaign. |
| Host `0.0.0.0`, port `8080` | Makes the native deployment available on the LAN, subject to firewall/network policy. |
| Existing API key | Keeps authentication and the usual client credential. The key is stored privately, not in this guide. |
| Tuning `skip` | Loads the saved manual tuning without launching an automatic tuning session. |

Normal PowerShell **`strata launch`** selects **Dual P100 Tuned 256K**, with the native UI. Sign-in Startup uses the same command. Explicit management commands and other named presets still pass through.

## Existing projection: deployment only

| Setting | What it does |
|---|---|
| `--control-vector-scaled …:1.0` | Loads the existing experimental projection vector at strength **1.0**. |
| `--control-vector-layer-range 4 44` | Applies it to layers **4–44**, inclusive. |
| `--cvec-mode project` | Projects out the specified residual-stream direction rather than adding the vector. |
| `--cvec-dir per-layer` | Uses each layer's own direction. |

**Projection can change answers.** It was retained by prior explicit user request, not introduced as a tuning optimization. The full-quality benchmark confirmations and seven-check smokes were **without projection**. The separate projection-enabled deployment received its own quick diagnostic and live chat/tool/authentication checks; those are not comprehensive quality validation.

The scientific launcher remains **localhost/no projection**, unlike the normal LAN deployment. See [deployment details](DEPLOYMENT.md) before choosing a launcher.

## Model asset arguments

`--pack`, `--native`, `--ple-gguf`, and the tokenizer configuration identify the existing model assets. The second GGUF supplies the required PLE data; it is not an optional speed switch. No target-weight conversion or model replacement was performed.
