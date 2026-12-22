"""Candidate passage reranking (deterministic cross-term scorer + optional BGE reranker)."""

import re
from typing import Any

from apps.api.config import Settings

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class RerankerProvider:
    """Rerank fused RRF candidates using query-passage salience."""

    def __init__(
        self,
        model_name: str = "BAAI/bge-reranker-v2-m3",
        *,
        use_cross_encoder: bool = False,
    ) -> None:
        self.model_name = model_name
        self._cross_encoder: Any = None
        if use_cross_encoder:
            try:
                from sentence_transformers import CrossEncoder  # type: ignore[import-not-found]

                self._cross_encoder = CrossEncoder(model_name)
            except Exception:
                self._cross_encoder = None

    def score_pairs(
        self,
        query: str,
        passages: list[str],
        *,
        rrf_scores: list[float],
    ) -> list[float]:
        """Compute normalized reranking relevance scores in [0.0, 1.0]."""
        if not passages:
            return []

        if self._cross_encoder is not None:
            raw_scores = self._cross_encoder.predict([(query, p) for p in passages])
            return [float(1.0 / (1.0 + pow(2.718281828, -float(s)))) for s in raw_scores]

        q_tokens = _TOKEN_RE.findall(query.lower())
        q_set = set(q_tokens)
        q_nums = {t for t in q_tokens if any(c.isdigit() for c in t)}
        q_bigrams = {
            f"{q_tokens[i]} {q_tokens[i + 1]}" for i in range(max(0, len(q_tokens) - 1))
        }

        max_rrf = max(rrf_scores) if rrf_scores and max(rrf_scores) > 0 else 1.0
        scores: list[float] = []
        for idx, text in enumerate(passages):
            lower = text.lower()
            p_tokens = set(_TOKEN_RE.findall(lower))
            overlap = len(q_set & p_tokens) / max(1, len(q_set))
            num_bonus = (len(q_nums & p_tokens) / len(q_nums)) if q_nums else overlap
            bigram_bonus = (
                sum(1 for bg in q_bigrams if bg in lower) / max(1, len(q_bigrams))
                if q_bigrams
                else 0.0
            )
            rrf_norm = rrf_scores[idx] / max_rrf if idx < len(rrf_scores) else 0.0
            score = 0.45 * overlap + 0.25 * bigram_bonus + 0.15 * num_bonus + 0.15 * rrf_norm
            scores.append(min(1.0, max(0.0, round(score, 4))))
        return scores


def build_reranker(settings: Settings) -> RerankerProvider:
    """Create configured reranker instance."""
    return RerankerProvider(
        model_name=settings.reranker_model_name,
        use_cross_encoder=(settings.rag_backend == "local_bge"),
    )
