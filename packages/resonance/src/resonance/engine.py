"""Resonance engine: retrieval -> scoring -> reciprocal ranking -> diversity -> explanation.

The engine is pure Python and storage-agnostic. Callers (the API, experiments, tests)
load profiles into it, mark eligibility and blocks, then ask for recommendations.
Nothing here returns a hard-coded result: every number traces to profile data.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from statistics import mean, pstdev

import numpy as np

from resonance.config import ResonanceConfig
from resonance.features.profile import Catalog, ExplicitPrefs, UserProfile
from resonance.features.rarity import Rarity, document_frequency
from resonance.graph.network import adamic_adar, build_graph, personalized_pagerank_users
from resonance.ranking.scoring import ScoreResult, masked_score, mmr, reciprocal
from resonance.retrieval.index import SparseCosineIndex
from resonance.similarity.vectors import (
    cosine,
    jaccard,
    js_similarity,
    jensen_shannon,
    normalized_entropy,
    weighted_jaccard,
)
from resonance.temporal.dtw import dtw, dtw_similarity

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
HOUR_BUCKETS = {"after midnight": range(0, 5), "early morning": range(5, 10), "midday": range(10, 14), "afternoon": range(14, 18), "evening": range(18, 24)}


def month_label(ym: str) -> str:
    y, m = ym.split("-")
    return f"{MONTHS[int(m) - 1]} {y}"


@dataclass
class Eligibility:
    discoverable: bool = True
    adult: bool = True
    consented: bool = True
    accepts_postcards: bool = True
    communities: frozenset[str] = frozenset()

    @property
    def visible(self) -> bool:
        return self.discoverable and self.adult and self.consented


@dataclass(frozen=True)
class Recommendation:
    user_id: str
    similarity: float  # musical similarity over available evidence
    mutual: float  # reciprocal relevance estimate (harmonic mean of directional scores)
    coverage: float  # share of feature weight with evidence
    low_confidence: bool
    components: dict[str, float | None]
    retrieved_by: tuple[str, ...] = ()


@dataclass
class Resonance:
    catalog: Catalog
    config: ResonanceConfig = field(default_factory=ResonanceConfig.load)
    profiles: dict[str, UserProfile] = field(default_factory=dict)
    eligibility: dict[str, Eligibility] = field(default_factory=dict)
    blocks: set[frozenset[str]] = field(default_factory=set)

    def __post_init__(self) -> None:
        self._dirty = True
        self._tfidf: dict[str, dict[str, float]] = {}
        self._ppr_cache: dict[str, list[tuple[str, float]]] = {}

    # ------------------------------------------------------------------ data
    def add_profile(self, profile: UserProfile, eligibility: Eligibility | None = None) -> None:
        self.profiles[profile.user_id] = profile
        self.eligibility[profile.user_id] = eligibility or Eligibility()
        self._dirty = True

    def set_eligibility(self, uid: str, eligibility: Eligibility) -> None:
        self.eligibility[uid] = eligibility
        self._dirty = True

    def remove_user(self, uid: str) -> None:
        self.profiles.pop(uid, None)
        self.eligibility.pop(uid, None)
        self.blocks = {b for b in self.blocks if uid not in b}
        self._dirty = True

    def block(self, a: str, b: str) -> None:
        self.blocks.add(frozenset((a, b)))

    def is_blocked(self, a: str, b: str) -> bool:
        return frozenset((a, b)) in self.blocks

    def rebuild(self) -> None:
        visible = [u for u, p in self.profiles.items() if self.eligibility.get(u, Eligibility()).visible]
        df, n = document_frequency(self.profiles[u].artist_long.keys() for u in visible)
        self.rarity = Rarity(df, n, self.config.min_population, self.config.idf_cap)
        self._tfidf = {u: self.rarity.weights(p.artist_long) for u, p in self.profiles.items()}
        self.index = SparseCosineIndex({u: self._tfidf[u] for u in visible})
        top = {u: dict(sorted(self._tfidf[u].items(), key=lambda kv: -kv[1])[:30]) for u in visible}
        self.graph = build_graph(top)
        self._ppr_cache.clear()
        self._dirty = False

    def _ensure(self) -> None:
        if self._dirty:
            self.rebuild()

    def tfidf(self, uid: str) -> dict[str, float]:
        self._ensure()
        if uid not in self._tfidf and uid in self.profiles:
            self._tfidf[uid] = self.rarity.weights(self.profiles[uid].artist_long)
        return self._tfidf.get(uid, {})

    # ------------------------------------------------------------ components
    @staticmethod
    def _log(v: Mapping[str, float]) -> dict[str, float]:
        return {k: math.log1p(x) for k, x in v.items()}

    @staticmethod
    def prefs_similarity(a: ExplicitPrefs | None, b: ExplicitPrefs | None) -> float | None:
        if a is None or b is None:
            return None
        parts: list[float] = []
        if a.looking_for and b.looking_for:
            parts.append(jaccard(set(a.looking_for), set(b.looking_for)))
        if a.languages and b.languages:
            parts.append(1.0 if a.languages & b.languages else 0.0)
        if a.listener_type and b.listener_type:
            parts.append(1.0 if a.listener_type == b.listener_type else 0.0)
        return mean(parts) if parts else None

    def history_similarity(self, a: UserProfile, b: UserProfile) -> float | None:
        if len(a.monthly) < self.config.dtw_min_months or len(b.monthly) < self.config.dtw_min_months:
            return None
        sa = [g for _, g in a.monthly]
        sb = [g for _, g in b.monthly]
        return dtw_similarity(sa, sb, lambda p, q: math.sqrt(jensen_shannon(p, q)), window=self.config.dtw_window)

    @staticmethod
    def _blend(p: UserProfile, horizon_blend: float | None) -> dict[str, float]:
        """Artist vector. horizon_blend in [0, 1] mixes the 30-day (1.0) and 730-day (0.0) views."""
        if horizon_blend is None:
            return p.artist
        def unit(v: Mapping[str, float]) -> dict[str, float]:
            t = sum(v.values()) or 1.0
            return {k: x / t for k, x in v.items()}
        r, l = unit(p.artist_recent), unit(p.artist_long)
        return {k: horizon_blend * r.get(k, 0.0) + (1 - horizon_blend) * l.get(k, 0.0) for k in set(r) | set(l)}

    def parallel_components(self, a: str, b: str, horizon_blend: float | None = None) -> dict[str, float | None]:
        pa, pb = self.profiles[a], self.profiles[b]
        va, vb = self._blend(pa, horizon_blend), self._blend(pb, horizon_blend)
        scale = 100.0 if horizon_blend is not None else 1.0  # keep log1p in a comparable range for unit vectors
        return {
            "artist": cosine(self._log({k: x * scale for k, x in va.items()}), self._log({k: x * scale for k, x in vb.items()})) if va and vb else None,
            "rare": weighted_jaccard(self.tfidf(a), self.tfidf(b)) if self.tfidf(a) and self.tfidf(b) else None,
            "history": self.history_similarity(pa, pb),
            "habits": js_similarity(pa.hours, pb.hours) if pa.hours and pb.hours else None,
            "genre": js_similarity(pa.genre, pb.genre) if pa.genre and pb.genre else None,
            "prefs": self.prefs_similarity(pa.prefs, pb.prefs),
        }

    def score_parallel(self, a: str, b: str, weights: Mapping[str, float] | None = None) -> ScoreResult:
        self._ensure()
        return masked_score(self.parallel_components(a, b), weights or self.config.parallel, self.config.min_coverage)

    def directional(self, a: str, b: str, result: ScoreResult) -> float:
        """S_{a->b}: how well b fits what a said they are looking for."""
        prefs = self.profiles[a].prefs
        base = result.score
        looking = prefs.looking_for if prefs else frozenset()
        fit = base
        if "someone completely unexpected" in looking:
            artist = result.components.get("artist") or 0.0
            fit = 0.5 * base + 0.5 * (1.0 - artist) * (result.components.get("genre") or 0.5)
        if "people at my university" in looking:
            ea, eb = self.eligibility.get(a, Eligibility()), self.eligibility.get(b, Eligibility())
            fit = min(1.0, fit + (0.1 if ea.communities & eb.communities else -0.1))
        if not self.eligibility.get(b, Eligibility()).accepts_postcards:
            fit *= 0.8
        return max(0.0, min(1.0, fit))

    # ------------------------------------------------------------- retrieval
    def eligible_candidates(self, uid: str, exclude: Iterable[str] = ()) -> set[str]:
        ex = set(exclude) | {uid}
        return {
            u
            for u, e in self.eligibility.items()
            if e.visible and u not in ex and not self.is_blocked(uid, u) and u in self.profiles
        }

    def retrieve(self, uid: str, pool: int, allowed: set[str], use_graph: bool = True) -> dict[str, set[str]]:
        found: dict[str, set[str]] = defaultdict(set)
        for u, _ in self.index.search(self.tfidf(uid), pool + 1, exclude=[uid]):
            if u in allowed:
                found[u].add("vector")
        if use_graph and self.graph.has_node(f"u:{uid}"):
            if uid not in self._ppr_cache:
                self._ppr_cache[uid] = personalized_pagerank_users(self.graph, uid, k=self.config.graph_pool)
            for u, _ in self._ppr_cache[uid]:
                if u in allowed:
                    found[u].add("graph")
        if len(found) < pool // 2:
            # cold start / no artist overlap: fall back to genre and habit distributions
            me = self.profiles[uid]
            scored = []
            for u in allowed:
                p = self.profiles[u]
                if me.genre and p.genre:
                    scored.append((js_similarity(me.genre, p.genre), u))
            for _, u in sorted(scored, reverse=True)[: pool - len(found)]:
                found[u].add("genre")
        return found

    # ------------------------------------------------------------- recommend
    def recommend(
        self,
        uid: str,
        k: int = 10,
        weights: Mapping[str, float] | None = None,
        mmr_lambda: float | None = None,
        pool: int | None = None,
        exclude: Iterable[str] = (),
        use_graph: bool = True,
        horizon_blend: float | None = None,
        rank_by: str = "mutual",
        only: Iterable[str] | None = None,
    ) -> list[Recommendation]:
        self._ensure()
        if uid not in self.profiles:
            raise KeyError(uid)
        pool = pool or self.config.candidate_pool
        lam = self.config.mmr_lambda if mmr_lambda is None else mmr_lambda
        allowed = self.eligible_candidates(uid, exclude)
        if only is not None:
            allowed &= set(only)
            found = {u: {"filter"} for u in allowed}
        else:
            found = self.retrieve(uid, pool, allowed, use_graph)
        recs: list[Recommendation] = []
        for cand, sources in found.items():
            res_ab = masked_score(self.parallel_components(uid, cand, horizon_blend), weights or self.config.parallel, self.config.min_coverage)
            s_ab = self.directional(uid, cand, res_ab)
            s_ba = self.directional(cand, uid, res_ab)
            recs.append(
                Recommendation(cand, res_ab.score, reciprocal(s_ab, s_ba), res_ab.coverage, res_ab.low_confidence, res_ab.components, tuple(sorted(sources)))
            )
        recs = [r for r in recs if r.similarity > 0]
        key = (lambda r: r.similarity) if rank_by == "similarity" else (lambda r: r.mutual)
        relevance = lambda r: key(r) * (0.5 + 0.5 * r.coverage)  # low evidence ranks lower
        recs.sort(key=lambda r: (-relevance(r), r.user_id))
        head = recs[: max(k * 4, k)]
        return mmr(
            head,
            relevance=relevance,
            similarity=lambda x, y: cosine(self.tfidf(x.user_id), self.tfidf(y.user_id)),
            k=k,
            lam=lam,
        )

    # ------------------------------------------------------------ explanation
    def name(self, artist_id: str) -> str:
        return self.catalog.artist_name.get(artist_id, artist_id)

    def shared_artists(self, a: str, b: str) -> list[dict]:
        self._ensure()
        pa, pb = self.profiles[a], self.profiles[b]
        shared = set(pa.artist_long) & set(pb.artist_long)
        rows = []
        for art in shared:
            share = self.rarity.share(art)
            rows.append(
                {
                    "artist_id": art,
                    "name": self.name(art),
                    "listener_share": round(share, 4),
                    "idf": round(self.rarity.idf(art), 3),
                    "weight": round(min(self.tfidf(a).get(art, 0), self.tfidf(b).get(art, 0)), 3),
                    "strength": round(min(math.log1p(pa.artist_long[art]), math.log1p(pb.artist_long[art])), 4),
                }
            )
        rows.sort(key=lambda r: (-r["strength"], r["name"]))
        return rows

    def discovery_coincidences(self, a: str, b: str) -> list[dict]:
        pa, pb = self.profiles[a], self.profiles[b]
        if not (pa.has_history and pb.has_history):
            return []
        start_a, start_b = pa.monthly[0][0], pb.monthly[0][0]
        out = []
        for art in set(pa.first_listen) & set(pb.first_listen):
            ma, mb = pa.first_listen[art], pb.first_listen[art]
            if ma == mb and ma not in (start_a, start_b):  # first month of records is not a discovery
                strength = min(pa.artist_long.get(art, 0.0), pb.artist_long.get(art, 0.0))
                out.append({"artist_id": art, "name": self.name(art), "month": ma, "label": month_label(ma), "exact": True, "strength": round(strength, 3)})
        out.sort(key=lambda r: (-r["strength"], r["month"]))
        return out

    @staticmethod
    def peak_bucket(hours: list[float] | None) -> str | None:
        if not hours:
            return None
        sums = {k: sum(hours[h] for h in r) / len(r) for k, r in HOUR_BUCKETS.items()}
        return max(sums, key=lambda k: sums[k])

    def explain(self, a: str, b: str, result: ScoreResult | None = None) -> dict:
        self._ensure()
        result = result or self.score_parallel(a, b)
        pa, pb = self.profiles[a], self.profiles[b]
        shared = self.shared_artists(a, b)
        fav_a, fav_b = set(pa.favourites[:10]), set(pb.favourites[:10])
        fav_overlap = sorted(fav_a & fav_b, key=lambda x: pa.favourites.index(x))
        coincidences = self.discovery_coincidences(a, b)
        rare = [s for s in shared if 0 < s["listener_share"] < 0.05 and self.rarity.df.get(s["artist_id"], 0) >= self.config.min_population]
        shared_genres = sorted(set(pa.genre) & set(pb.genre), key=lambda g: -(pa.genre[g] * pb.genre[g]))[:3]
        sentences: list[str] = []
        names = [s["name"] for s in shared[:3]]
        if names:
            joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
            sentences.append(f"you both listen to {joined}.")
        if fav_overlap:
            n = len(fav_overlap)
            sentences.append(f"{_num(n)} of your favourite artists overlap." if n > 1 else "one of your favourite artists overlaps.")
        for c in coincidences[:2]:
            sentences.append(f"you both discovered {c['name']} in {c['label']}.")
        if rare:
            r = rare[0]
            pct = max(1, round(r["listener_share"] * 100))
            sentences.append(f"{r['name']} is a rare overlap: about {pct}% of listeners here have it.")
        pk_a, pk_b = self.peak_bucket(pa.hours), self.peak_bucket(pb.hours)
        if pk_a and pk_a == pk_b:
            sentences.append(f"you both listen most in the {pk_a}." if pk_a != "after midnight" else "you both listen most after midnight.")
        hist = result.components.get("history")
        if hist is not None and hist >= 0.75:
            sentences.append("your tastes have drifted in a similar direction over time (approximate trajectory match).")
        if shared_genres and not names:
            sentences.append(f"you share a lean toward {', '.join(shared_genres)}.")
        return {
            "sentences": sentences,
            "shared_artists": shared[:24],
            "shared_artist_count": len(shared),
            "favourite_overlap": [self.name(x) for x in fav_overlap],
            "discovery_coincidences": coincidences,
            "rare_overlaps": rare[:5],
            "shared_genres": shared_genres,
            "peak": {"a": pk_a, "b": pk_b},
        }

    # --------------------------------------------------------------- timeline
    def timeline(self, a: str, b: str, top_n: int = 60) -> dict:
        self._ensure()
        pa, pb = self.profiles[a], self.profiles[b]

        def milestones(p: UserProfile, other: UserProfile) -> list[dict]:
            if not p.has_history:
                return []
            start = p.monthly[0][0]
            tops = set(p.favourites[:top_n])
            rows = []
            for art in tops:
                m = p.first_listen.get(art)
                if not m or m == start:
                    continue
                rows.append(
                    {
                        "month": m,
                        "artist_id": art,
                        "name": self.name(art),
                        "shared": art in other.artist_long,
                        "strength": round(p.artist_long.get(art, 0.0), 2),
                    }
                )
            rows.sort(key=lambda r: (r["month"], -r["strength"]))
            return rows

        def dominant(p: UserProfile) -> list[dict]:
            return [{"month": m, "genre": max(g, key=lambda k: g[k]), "share": round(max(g.values()), 3)} for m, g in p.monthly]

        ma, mb = milestones(pa, pb), milestones(pb, pa)
        links = []
        idx_b = {r["artist_id"]: r for r in mb}
        for r in ma:
            o = idx_b.get(r["artist_id"])
            if o:
                links.append({"artist_id": r["artist_id"], "name": r["name"], "a_month": r["month"], "b_month": o["month"], "exact": r["month"] == o["month"]})
        alignment: list[dict] = []
        if pa.has_history and pb.has_history:
            res = dtw([g for _, g in pa.monthly], [g for _, g in pb.monthly], lambda p, q: math.sqrt(jensen_shannon(p, q)), window=self.config.dtw_window)
            alignment = [{"a_month": pa.monthly[i][0], "b_month": pb.monthly[j][0]} for i, j in res.path]
        months = sorted({m for m, _ in pa.monthly} | {m for m, _ in pb.monthly})
        return {
            "months": months,
            "a": {"milestones": ma, "dominant": dominant(pa)},
            "b": {"milestones": mb, "dominant": dominant(pb)},
            "links": links,
            "alignment": alignment,
            "has_history": pa.has_history and pb.has_history,
        }

    # -------------------------------------------------------------------- dna
    def dna(self, uid: str) -> dict:
        self._ensure()
        p = self.profiles[uid]
        long_sorted = sorted(p.artist_long.items(), key=lambda kv: -kv[1])
        total = sum(v for _, v in long_sorted) or 1.0
        top5 = sum(v for _, v in long_sorted[:5]) / total
        months = sorted(p.monthly_counts)
        counts = [p.monthly_counts[m] for m in months]
        discoveries: dict[str, int] = defaultdict(int)
        for art, m in p.first_listen.items():
            discoveries[m] += 1
        disc_series = [discoveries.get(m, 0) for m in months[1:]]  # skip first month (all "new")
        consistency = None
        if len(counts) >= 3 and mean(counts) > 0:
            consistency = max(0.0, 1.0 - pstdev(counts) / mean(counts))
        repeat = 1.0 - p.unique_tracks / p.total_events if p.total_events else None
        top_idf = [self.rarity.idf(a) for a, _ in long_sorted[:15]]
        max_idf = self.rarity.idf("__never_seen__")
        niche = (mean(top_idf) - 1.0) / (max_idf - 1.0) if top_idf and max_idf > 1 else None
        seasonal = None
        if len(p.monthly) >= 12:
            season_of = lambda m: (int(m[5:7]) % 12) // 3
            groups: dict[int, dict[str, float]] = defaultdict(lambda: defaultdict(float))
            for m, g in p.monthly:
                for k, v in g.items():
                    groups[season_of(m)][k] += v
            dists = [dict(v) for v in groups.values() if v]
            if len(dists) >= 2:
                pairs = [(x, y) for i, x in enumerate(dists) for y in dists[i + 1 :]]
                seasonal = mean(math.sqrt(jensen_shannon(x, y)) for x, y in pairs)
        evolution = []
        quarters: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        for m, g in p.monthly:
            q = f"{m[:4]}-q{(int(m[5:7]) - 1) // 3 + 1}"
            for k, v in g.items():
                quarters[q][k] += v
        for q in sorted(quarters):
            d = quarters[q]
            t = sum(d.values()) or 1.0
            evolution.append({"period": q, "genres": {k: round(v / t, 4) for k, v in sorted(d.items(), key=lambda kv: -kv[1])[:6]}})
        metrics = {
            "genre_diversity": round(normalized_entropy(p.genre), 4) if p.genre else None,
            "artist_diversity": round(normalized_entropy(p.artist_long), 4) if p.artist_long else None,
            "top5_concentration": round(top5, 4) if long_sorted else None,
            "discoveries_per_month": round(mean(disc_series), 3) if disc_series else None,
            "consistency": round(consistency, 4) if consistency is not None else None,
            "repeat_ratio": round(repeat, 4) if repeat is not None else None,
            "niche": round(max(0.0, min(1.0, niche)), 4) if niche is not None else None,
            "seasonal_variation": round(seasonal, 4) if seasonal is not None else None,
        }
        return {
            "user_id": uid,
            "metrics": metrics,
            "archetype": archetype(metrics, self.peak_bucket(p.hours)),
            "artists": [
                {"artist_id": a, "name": self.name(a), "weight": round(v / total, 5), "genres": self.catalog.genres_of(a)}
                for a, v in long_sorted[:60]
            ],
            "genres": {k: round(v, 5) for k, v in sorted(p.genre.items(), key=lambda kv: -kv[1])},
            "hours": [round(h, 5) for h in p.hours] if p.hours else None,
            "evolution": evolution,
            "months_of_history": len(months),
            "total_events": p.total_events,
            "source": p.source,
        }

    # ---------------------------------------------------------------- network
    def network_edges(self, uids: list[str], per_node: int = 3, min_sim: float = 0.05) -> list[dict]:
        self._ensure()
        rows = [self.index.pos[u] for u in uids if u in self.index.pos]
        ids = [u for u in uids if u in self.index.pos]
        if len(ids) < 2:
            return []
        sub = self.index.matrix[rows]
        sim = np.asarray((sub @ sub.T).todense())
        np.fill_diagonal(sim, 0.0)
        edges: dict[tuple[str, str], float] = {}
        for i, u in enumerate(ids):
            for j in np.argsort(-sim[i])[:per_node]:
                if sim[i, j] < min_sim or self.is_blocked(u, ids[j]):
                    continue
                key = tuple(sorted((u, ids[j])))
                edges[key] = float(sim[i, j])
        return [{"source": a, "target": b, "similarity": round(s, 4)} for (a, b), s in sorted(edges.items())]

    def graph_affinity(self, a: str, b: str) -> float:
        self._ensure()
        return adamic_adar(self.graph, a, b)


def _num(n: int) -> str:
    words = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
    return words[n] if 0 <= n < len(words) else str(n)


def archetype(metrics: Mapping[str, float | None], peak: str | None) -> dict:
    """Entertainment-only labels from transparent thresholds. Not a personality claim."""
    rules: list[tuple[str, bool, str]] = [
        ("the midnight explorer", peak == "after midnight", "most of your listening happens after midnight"),
        ("the underground discoverer", (metrics.get("niche") or 0) >= 0.45, "your top artists are uncommon among listeners here"),
        ("the genre traveller", (metrics.get("genre_diversity") or 0) >= 0.8, "your listening spreads evenly across many genres"),
        ("the seasonal listener", (metrics.get("seasonal_variation") or 0) >= 0.3, "your genre mix shifts noticeably between seasons"),
        ("the nostalgic collector", (metrics.get("repeat_ratio") or 0) >= 0.9 and (metrics.get("top5_concentration") or 0) >= 0.35, "you return to the same songs and a few favourite artists"),
        ("the album collector", (metrics.get("consistency") or 0) >= 0.7 and (metrics.get("discoveries_per_month") or 0) < 3, "you listen steadily and add new artists slowly"),
    ]
    for label, ok, why in rules:
        if ok:
            return {"label": label, "reason": why, "disclaimer": "a playful label from your listening numbers, not a personality assessment."}
    return {"label": "the open-ended listener", "reason": "no single pattern dominates your listening", "disclaimer": "a playful label from your listening numbers, not a personality assessment."}
