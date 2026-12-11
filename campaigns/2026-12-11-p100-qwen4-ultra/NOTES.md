# Work log

- 17:06 local: existing campaign histories left closed; worktree already held unrelated old logs and local scripts, kept outside this publication. P100s at idle, both x8 TCC; desktop on the 1080 Ti x4. Online research distinguished GGUF from standalone `.strata`.
- 17:07: `strata downloads` showed no queued jobs, but a live Control `setup.py` launched by the user's session was downloading Q8_0 PLE. Did not touch that process.
- 17:10: Ultra and Q8_0 PLE ready. Native `Q4 Ultra 256K default` came up with exactly one inference slot and without MTP. Its config had GPU roles `[0,1]`, but startup forwarded no GPU IDs and `nvidia-smi` showed only GPU 0 loaded (15,670 MiB vs idle 9 MiB on GPU 1). The engine reported 3,388 GPU-resident and 6,852 pinned-host experts, and the 20.3 GiB Q8_0 PLE locked in RAM.
- Requested the official optional MTP asset with the installed setup's `--no-start --mtp on` in a campaign-private install directory; did not edit the existing preset. The isolated benchmark keeps the native no-MTP default as a reference.
