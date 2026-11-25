# Engine 0.1.67 tuning — live results

IQ3_S,256K,int8,full experts. Original-projected is separate; all other arms have NO projection.

| Run | Phase | Decode tok/s | Prefill tok/s |
|---|---|---:|---:|
| original-projected | complete | 44.81509441925739 | 343.3507678256802 |
| old-full-screen | complete | 46.460144031051136 | 346.9043128072301 |
| new-full | complete | 52.92884929007446 | 391.8910140107065 |
| mtp-first | complete | 42.51681273324745 | 390.74772430729297 |
| pattn | complete | 48.548483161904755 | 400.5658062405914 |
| downws | complete | 50.796743153643625 | 391.6012729704413 |
| prefill-pipe | complete | 56.508161408933745 | 420.07834545061195 |
| cpu-share | complete | 50.202218138494 | 382.65574198339715 |
| full-pin | complete | 47.70178700685152 | 407.42483374650556 |
| combo-pipe-pattn | complete | 47.6319014464718 | 427.84989587860673 |
| pooldep-off | complete | 52.19744887848846 | 391.5407585355332 |
| confirm-pipe-a | complete | 47.887392516690376 | 420.04850210081804 |
| confirm-new-reference | complete | 52.02993039088572 | 390.81054544212174 |
| confirm-old-reference | complete | 50.02987413112209 | 345.23874636455395 |
| confirm-pipe-b | complete | 52.277944146780705 | 420.16309989407944 |
| deployment-projected | complete | 47.71693732845014 | 418.8162376372402 |
