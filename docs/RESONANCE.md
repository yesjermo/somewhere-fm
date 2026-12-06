# Resonance

This file explains how two listeners are compared. Every formula here is implemented in `packages/resonance` and shown in the in-app explorer. Parameters come from `packages/resonance/config/weights.v1.json`. They are **experimental starting values, not validated against real outcomes.**

## Profiles

**Time decay.** A play at age *t* days weighs

w(t) = e^(−λt), λ = ln 2 / h

with half-lives *h* of 30, 180 and 730 days. These give recent, medium and long views of each listener's artists.

**Rarity.** Each artist *a* has an inverse document frequency. A listener *u* who played artist *a* *c(u,a)* times gets a weight for it:

IDF(a) = log((N + 1)/(n_a + 1)) + 1
W(u,a) = log(1 + c(u,a)) · IDF(a)

Here *N* is the number of eligible listeners and *n_a* is the number who play *a*. Artists with fewer than 3 listeners are kept out of public explanations. IDF is capped at 6.

## Components (Parallel Lives)

| Component | Measure | Weight |
| --- | --- | --- |
| artist | cosine on log(1 + decayed plays) | 0.25 |
| rare | weighted Jaccard Σmin/Σmax on TF-IDF vectors | 0.20 |
| history | DTW similarity of monthly genre distributions | 0.20 |
| habits | 1 − √JSD of hour-of-day distributions | 0.15 |
| genre | 1 − √JSD of genre distributions | 0.10 |
| prefs | mean of Jaccard (looking for), language overlap, listener type | 0.10 |

**Jensen–Shannon.** JSD is computed in base 2, so it is bounded in [0, 1], and √JSD is a metric:

S_JS = 1 − √JSD(P‖Q)

**History.** DTW uses a Sakoe–Chiba window of 3 and step cost √JSD between two months' genre mixes. It needs at least 3 months of history on each side:

DTW(i,j) = d(i,j) + min(DTW(i−1,j), DTW(i,j−1), DTW(i−1,j−1))
S_hist = 1 − DTW(n,m)/|path|

## Combining

**Missing evidence.** A component with no evidence gets *m_i = 0*. The score uses only the evidence that exists, and coverage reports how much of it there was:

S = Σ m_i w_i s_i / Σ m_i w_i
C = Σ m_i w_i / Σ w_i

A pair is shown only when C ≥ 0.5.

**Reciprocity.** Each side has its own directional fit *S_{a→b}*. This starts from *S* and is adjusted by what *a* said they want ("someone completely unexpected", "people at my university") and by whether *b* accepts postcards. The ranking uses the harmonic mean, which is low unless both sides fit:

S_mutual = 2 S_{a→b} S_{b→a} / (S_{a→b} + S_{b→a})

**Diversity.** Results are re-ranked greedily with maximum marginal relevance, λ = 0.75:

argmax_c [ λ S(u,c) − (1 − λ) max_{j∈L} S(c,j) ]

## Retrieval

Candidates come from three sources, and their union is scored:

- **Vector.** Exact cosine on TF-IDF vectors (pool 80).
- **Graph.** Personalised PageRank from the user's node over the user–artist–genre graph (pool 30).
- **Fallback.** When fewer than half the pool is found (cold start), candidates are ranked by genre JS similarity.

Only discoverable, unblocked users are ever in the index or the graph.

## Midnight Radio

Live sessions are compared with these weights: track 0.35, artist 0.20, genre 0.15, mood 0.10, rare 0.10, history 0.10. The same masking applies. A session expires after 180 seconds without a heartbeat.

## Explanations

**Same song, same moment.** This counts pairs of plays of the same track or artist within a time window. The null distribution shifts one listener's timeline by whole days, which keeps their daily rhythm but breaks any real link:

p = (1 + #{perm ≥ observed}) / (1 + permutations)

The connection page shows the observed count, the expected count and *p*. When several keys are tested, Benjamini–Hochberg controls the false discovery rate.

**Six degrees.** This is the shortest path through consenting users and shared artists. Adamic–Adar (Σ 1/log deg(z) over shared artists *z*) scores how meaningful a shared neighbourhood is.

**Discovery coincidences.** Months in which both people first played the same artist.

## Wrapped twin finder

This is separate from listening similarity. A card has **facts** (about the poster) and **clues** (what their twin card said). Both are typed in and normalised: city and country aliases (NYC → new york), lowercase sign, joined as (year, month).

For clues C and facts F, each field present in both gets a similarity s_i and a weight w_i:

| field | similarity | weight |
| --- | --- | --- |
| city, country, sign, genre | exact match | 3, 1, 1.5, 1 |
| age | 1 if equal, 0.6 if one year apart, else 0 | 2 |
| joined | 1 for the same month, 0.75 when a month is missing, 0.3 for a nearby month, 0 for another year | 2 |
| artists | shared / min(\|C\|, \|F\|) | 3 |

S(C→F) = Σ w_i s_i / Σ w_i,  E = Σ w_i

A direction counts when E ≥ 4, S ≥ 0.6, and nothing identifying contradicts. That means a different city, sign or join year, or an age more than 2 years off. Both directions are scored: mutual (both count), "could be your twin" (your clues fit their facts) and "looking for someone like you" (their clues fit you). Blocked and non-discoverable users never appear. None of this has been tested against real Wrapped cards.

## Known limits

- The weights are guesses. Nothing here has been fitted to whether people actually liked their matches.
- On the synthetic benchmark the planted "rare trio" isn't recovered by any method (recall@10 = 0). See [BENCHMARKS.md](BENCHMARKS.md).
- Plain TF-IDF cosine beats the full score at hit@1 on twin recovery. The extra components trade a little exactness for coverage and lower exposure concentration.
