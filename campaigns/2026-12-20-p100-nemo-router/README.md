# NemoChonk 256K router and sustained decode

[Live report](REPORT.md) · [Plan](PLAN.md) · [Work log](NOTES.md) · [Checkpoint](state/queue-state.json)

Windows CUDA 12.9, both P100s, production vision executable versus a separate build in `C:\ai\Mistral\p100-20261220-101306\router`. This campaign only measures; it never replaces the live executable or changes the normal Strata preset. The initial session wrapper restores the original LAN launcher on exit. Use `state/STOP` to request a pause between measurements. Raw samples are untrusted model output, not scripts to run.
