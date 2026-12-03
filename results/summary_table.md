| Exp | Description | k | Hit@k (95% CI) | Recall@k | MRR | nDCG@k | Clarify Ask / False-Ask | p50 (ms) | p95 (ms) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `E0` | *NOT RUN / BLOCKED* | - | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| `E1` | Dense retrieval only (BAAI/bge-m3) | 5 | 0.872 [0.812, 0.932] | 0.421 | 0.785 | 0.630 | 0.0% / 0.0% | 535.0 | 602.7 |
| `E2` | BM25 lexical retrieval only | 5 | 0.752 [0.675, 0.829] | 0.321 | 0.642 | 0.531 | 0.0% / 0.0% | 390.9 | 401.1 |
| `E3` | Hybrid RRF (K=60), no reranker | 5 | 0.889 [0.829, 0.940] | 0.533 | 0.786 | 0.689 | 0.0% / 0.0% | 674.1 | 1097.2 |
| `E4` | *NOT RUN / BLOCKED* | - | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| `E5_k20` | Hybrid RRF K=20 (no reranker - blocked) | 6 | 0.897 [0.838, 0.949] | 0.561 | 0.764 | 0.726 | 0.0% / 0.0% | 986.7 | 1160.8 |
| `E5_k60` | Hybrid RRF K=60 (no reranker - blocked) | 6 | 0.872 [0.803, 0.932] | 0.546 | 0.746 | 0.700 | 0.0% / 0.0% | 986.3 | 1149.1 |
| `E5_k100` | Hybrid RRF K=100 (no reranker - blocked) | 6 | 0.863 [0.795, 0.923] | 0.525 | 0.716 | 0.678 | 0.0% / 0.0% | 989.3 | 4074.3 |
| `E6_k3` | Final k=3, pool=50 (no reranker - blocked) | 3 | 0.786 [0.709, 0.863] | 0.362 | 0.728 | 0.617 | 0.0% / 0.0% | 639.9 | 1095.3 |
| `E6_k5` | Final k=5, pool=50 (no reranker - blocked) | 5 | 0.855 [0.786, 0.914] | 0.490 | 0.743 | 0.648 | 0.0% / 0.0% | 919.4 | 1097.8 |
| `E6_k8` | Final k=8, pool=50 (no reranker - blocked) | 8 | 0.897 [0.838, 0.949] | 0.605 | 0.748 | 0.767 | 0.0% / 0.0% | 976.1 | 1178.4 |
| `E6_k10` | Final k=10, pool=50 (no reranker - blocked) | 10 | 0.932 [0.880, 0.974] | 0.640 | 0.744 | 0.804 | 0.0% / 0.0% | 1053.0 | 4678.5 |
| `E7` | *NOT RUN / BLOCKED* | - | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| `E8` | *NOT RUN / BLOCKED* | - | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| `E9` | Dedup + canonical docs + metadata filters ON (hybrid RRF) | 6 | 0.872 [0.803, 0.932] | 0.548 | 0.746 | 0.701 | 0.0% / 0.0% | 962.8 | 1114.3 |
| `E10` | Clarification gate ON (intent + slot + ambiguity) | 6 | 0.870 [0.806, 0.935] | 0.545 | 0.748 | 0.706 | 6.8% / 0.0% | 1003.8 | 4824.4 |
| `E11` | *NOT RUN / BLOCKED* | - | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| `E12` | *NOT RUN / BLOCKED* | - | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| `E13` | *NOT RUN / BLOCKED* | - | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| `E14` | Latency optimizations (parallel dense+BM25 + retrieval cache) | 6 | 0.870 [0.806, 0.935] | 0.545 | 0.748 | 0.706 | 6.8% / 0.0% | 974.1 | 1123.7 |
