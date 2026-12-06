# Benchmarks

All numbers come from `experiments/results/benchmark.json`, produced by `uv run python experiments/benchmark.py` on 2026-12-05 (Darwin arm64, Python 3.12.14). The data is **synthetic**: 1,086 generated users, seed 20261201, model `weights.v1`. These results say how the engine behaves on a world built to have known answers. They say nothing about real people.

## Twin recovery

The generator plants pairs of near-identical listeners. Each query asks whether the planted twin is ranked first, in the top 10, and at what reciprocal rank. 48 queries ran; 2 were skipped because the viewer wasn't in the SVD index.

| method | hit@1 | hit@10 | MRR@50 |
| --- | --- | --- | --- |
| random | 0.000 | 0.000 | 0.001 |
| popularity | 0.021 | 0.062 | 0.038 |
| TF-IDF artist cosine | 1.000 | 1.000 | 1.000 |
| SVD (32 dims) | 1.000 | 1.000 | 1.000 |
| Resonance, no graph | 0.875 | 1.000 | 0.911 |
| Resonance, no MMR | 0.875 | 0.979 | 0.911 |
| Resonance | 0.875 | 1.000 | 0.911 |

The twins share almost the same artists, so artist-only methods find them perfectly. Resonance mixes in habits, genre, history and stated preferences. That costs it the top spot in 1 query in 8, though the twin still lands in the top 10.

## Rare trio

Three planted users share a cluster of very rare artists. Recall@10 is 0.0 for TF-IDF, SVD and Resonance. **This is a known failure.** Their overlap is too small for these methods to pick up, and fixing it is on the roadmap.

## Cold start

60 users with only onboarding answers and no history were all served recommendations (share 1.0), with mean coverage 0.8.

## Beyond accuracy

| method | catalogue coverage | exposure Gini |
| --- | --- | --- |
| popularity | 0.010 | 0.991 |
| TF-IDF artist cosine | 0.584 | 0.639 |
| Resonance, no MMR | 0.608 | 0.595 |
| Resonance | 0.670 | 0.538 |

Catalogue coverage is the share of users who appear in someone's top 10. Lower Gini means attention is spread more evenly. MMR raises coverage and lowers concentration.

## Latency

Over 100 recommendation calls, in process on the development laptop, p50 was 190.7 ms and p95 was 262.4 ms. Building the engine took 2.07 s. No load test has been run.
