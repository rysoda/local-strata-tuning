# 600 W vs 500 W: small mixed-load gain, no short-chat gain

**Complete screening; no deployment.** Both arms used the same three-GPU 6/17/17 placement, with the 1080 Ti as first Helper and P100 GPU1 as Main. A = 180/180/140 W. B = 200 W per GPU. Two slots on Qwen4 UD-Q6_K_XL engine 0.1.77/Control 0.1.78, 262144 context setting, Q8_0 PLE, int8 KV/32768 resident cells, full routing, high effort, CPU vision, prefill 4096, explicit 1280 MiB reserve, MTP depth 3 with no per-slot override. This changes all three caps together, not a per-GPU or allocation search.

| Arm | Short pair aggregate tok/s | Mixed pair aggregate tok/s | Mixed sampled GPU-board total mean / peak |
|---|---:|---:|---:|
| A1 500 W | 86.57 | 37.21 | 290.3 / 408.5 W |
| B1 600 W | 82.89 | 38.39 | 306.3 / 431.8 W |
| B2 600 W | 86.91 | 38.35 | 304.8 / 432.0 W |
| A2 500 W | 86.57 | 37.01 | 287.6 / 414.6 W |
| **500 W → 600 W pooled** | **86.57 → 84.90 (−1.9%)** | **37.11 → 38.37 (+3.4%)** | **288.9 / 414.6 → 305.5 / 432.0 W** |

Mixed long-prompt median time to first generated token improved from **12.44 to 11.84 s** (0.59 s). Pooled per-stream mixed decode medians were **18.66 / 46.91 → 19.32 / 47.64 tok/s**; short were **48.93 / 46.09 → 47.69 / 47.78 tok/s** (arrival position, not pinned slot). Short combined speed varied at 600 W, and the timed samples never showed the cap active for short requests. Mixed timed samples flagged software caps on GPUs 0/1/2 in 7/9/8 of 76 samples at 500 W vs 4/3/1 of 73 at 600 W. Mean mixed GPU draw increased by **16.6 W**; not an energy-efficiency or whole-system power result. The user's **540 W** previous wall reading was from the earlier 500 W run, not this 600 W test.

Four timed pairs per workload per cap setting. The same 49/50-token short prompts (no reported reuse) and 10,458-token uncached long prompt were used; the short stream in mixed pairs had 46 reused prompt tokens in every arm. All timed completions were 384 reasoning tokens, not finished visible answers. Gains are descriptive, not statistical significance, completed-answer speed or quality equivalence. No BetterBench, tool or near-capacity validation was run. The higher cap is a small mixed-load improvement, not a reason to change the default.

After the run, verified original **250/250/330 W** and that Strata/port 8080 were offline as found. No launcher, preset, or Startup changes. [A1](results/A1.json) · [B1](results/B1.json) · [B2](results/B2.json) · [A2](results/A2.json) · [checkpoint](state/queue-state.json). `python scripts/summarize.py` lists token counts, sampled board draw and per-stream timing.
