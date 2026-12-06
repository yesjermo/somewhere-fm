"""Candidate retrieval over L2-normalised sparse vectors.

In-process exact search over a scipy CSR matrix (fast enough for tens of thousands of
users on one machine). Production swaps this for pgvector ANN on ``user_embeddings``;
the interface stays ``search(vector, k, exclude)``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import svds


class SparseCosineIndex:
    def __init__(self, vectors: Mapping[str, Mapping[str, float]]):
        self.ids: list[str] = list(vectors)
        self.pos = {u: i for i, u in enumerate(self.ids)}
        vocab: dict[str, int] = {}
        rows, cols, vals = [], [], []
        for i, uid in enumerate(self.ids):
            for key, v in vectors[uid].items():
                if v == 0:
                    continue
                j = vocab.setdefault(key, len(vocab))
                rows.append(i)
                cols.append(j)
                vals.append(float(v))
        self.vocab = vocab
        m = sparse.csr_matrix((vals, (rows, cols)), shape=(len(self.ids), max(1, len(vocab))), dtype=np.float64)
        norms = np.sqrt(np.asarray(m.multiply(m).sum(axis=1)).ravel())
        norms[norms == 0] = 1.0
        self.matrix = sparse.csr_matrix(sparse.diags(1.0 / norms) @ m)

    def _encode(self, vector: Mapping[str, float]) -> sparse.csr_matrix:
        items = [(self.vocab[k], float(v)) for k, v in vector.items() if k in self.vocab and v != 0]
        cols = [c for c, _ in items]
        vals = [v for _, v in items]
        q = sparse.csr_matrix((vals, ([0] * len(cols), cols)), shape=(1, self.matrix.shape[1]))
        n = float(np.sqrt(q.multiply(q).sum()))
        return q / n if n > 0 else q

    def search(self, vector: Mapping[str, float], k: int, exclude: Iterable[str] = ()) -> list[tuple[str, float]]:
        if not self.ids or k <= 0:
            return []
        q = self._encode(vector)
        scores = np.asarray((self.matrix @ q.T).todense()).ravel()
        for uid in exclude:
            if uid in self.pos:
                scores[self.pos[uid]] = -np.inf
        k = min(k, len(self.ids))
        top = np.argpartition(-scores, k - 1)[:k]
        top = top[np.argsort(-scores[top])]
        return [(self.ids[i], float(scores[i])) for i in top if np.isfinite(scores[i]) and scores[i] > 0]


class LatentFactorIndex:
    """Stage-3 experiment: truncated SVD of the TF-IDF user-artist matrix."""

    def __init__(self, base: SparseCosineIndex, factors: int = 32, seed: int = 7):
        self.ids = base.ids
        self.pos = base.pos
        k = max(2, min(factors, min(base.matrix.shape) - 1))
        u, s, _ = svds(base.matrix.astype(np.float64), k=k, random_state=seed)
        emb = u * s
        norms = np.linalg.norm(emb, axis=1)
        norms[norms == 0] = 1.0
        self.embeddings = emb / norms[:, None]

    def search_user(self, uid: str, k: int, exclude: Iterable[str] = ()) -> list[tuple[str, float]]:
        i = self.pos[uid]
        scores = self.embeddings @ self.embeddings[i]
        scores[i] = -np.inf
        for x in exclude:
            if x in self.pos:
                scores[self.pos[x]] = -np.inf
        k = min(k, len(self.ids) - 1)
        top = np.argpartition(-scores, k - 1)[:k]
        top = top[np.argsort(-scores[top])]
        return [(self.ids[j], float(scores[j])) for j in top if np.isfinite(scores[j])]
