"""Heterogeneous listener graph: users, artists, genres, communities.

Only consenting, discoverable users are added; callers apply visibility rules before
building the graph so hidden relationships never enter it.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping

import networkx as nx


def user_node(uid: str) -> str:
    return f"u:{uid}"


def artist_node(aid: str) -> str:
    return f"a:{aid}"


def build_graph(
    user_artists: Mapping[str, Mapping[str, float]],
    artist_genres: Mapping[str, Iterable[str]] | None = None,
    communities: Mapping[str, Iterable[str]] | None = None,
) -> nx.Graph:
    g = nx.Graph()
    for uid, artists in user_artists.items():
        g.add_node(user_node(uid), kind="user")
        for aid, w in artists.items():
            if w <= 0:
                continue
            g.add_node(artist_node(aid), kind="artist")
            g.add_edge(user_node(uid), artist_node(aid), weight=float(w), rel="listens_to")
    for aid, genres in (artist_genres or {}).items():
        if not g.has_node(artist_node(aid)):
            continue
        for genre in genres:
            g.add_node(f"g:{genre}", kind="genre")
            g.add_edge(artist_node(aid), f"g:{genre}", weight=1.0, rel="belongs_to")
    for uid, comms in (communities or {}).items():
        for c in comms:
            g.add_node(f"c:{c}", kind="community")
            g.add_edge(user_node(uid), f"c:{c}", weight=1.0, rel="participates_in")
    return g


def adamic_adar(g: nx.Graph, a: str, b: str) -> float:
    """sum over shared artists z of 1 / log(deg(z)). Shared rare artists count most."""
    ua, ub = user_node(a), user_node(b)
    if not (g.has_node(ua) and g.has_node(ub)):
        return 0.0
    na = {n for n in g.neighbors(ua) if n.startswith("a:")}
    nb = {n for n in g.neighbors(ub) if n.startswith("a:")}
    score = 0.0
    for z in na & nb:
        deg = g.degree(z)
        if deg > 1:
            score += 1.0 / math.log(deg)
    return score


def common_neighbours(g: nx.Graph, a: str, b: str) -> int:
    ua, ub = user_node(a), user_node(b)
    if not (g.has_node(ua) and g.has_node(ub)):
        return 0
    return len(set(g.neighbors(ua)) & set(g.neighbors(ub)))


def personalized_pagerank_users(g: nx.Graph, uid: str, k: int = 30, alpha: float = 0.85) -> list[tuple[str, float]]:
    """Graph-based candidate retrieval: users ranked by PPR restarting at ``uid``."""
    src = user_node(uid)
    if not g.has_node(src):
        return []
    pr = nx.pagerank(g, alpha=alpha, personalization={src: 1.0}, weight="weight", max_iter=60, tol=1e-6)
    users = [(n[2:], s) for n, s in pr.items() if n.startswith("u:") and n != src]
    users.sort(key=lambda x: -x[1])
    return users[:k]


def shortest_artist_path(g: nx.Graph, a: str, b: str, max_hops: int = 6) -> list[str]:
    """Six Degrees: path between two users through artists and consenting users only."""
    ua, ub = user_node(a), user_node(b)
    if not (g.has_node(ua) and g.has_node(ub)):
        return []
    sub = g.subgraph(n for n, d in g.nodes(data=True) if d.get("kind") in {"user", "artist"})
    try:
        path = nx.shortest_path(sub, ua, ub)
    except nx.NetworkXNoPath:
        return []
    return path if len(path) - 1 <= max_hops else []


def user_communities(similarity_edges: Iterable[tuple[str, str, float]], seed: int = 7) -> dict[str, int]:
    """Louvain community detection on the user-user similarity graph."""
    g = nx.Graph()
    for a, b, w in similarity_edges:
        if w > 0:
            g.add_edge(a, b, weight=w)
    if g.number_of_nodes() == 0:
        return {}
    comms = nx.community.louvain_communities(g, weight="weight", seed=seed)
    return {u: i for i, members in enumerate(sorted(comms, key=len, reverse=True)) for u in members}
