from collections.abc import Sequence


def retrieval_metrics(
    rankings: Sequence[Sequence[str]],
    expected_document_ids: Sequence[str],
    k_values: Sequence[int],
) -> dict[str, float]:
    if len(rankings) != len(expected_document_ids):
        raise ValueError("rankings and expected_document_ids must have the same length")
    if not rankings:
        raise ValueError("at least one ranking is required")

    metrics: dict[str, float] = {}
    for k in k_values:
        hits = sum(
            expected in ranking[:k]
            for ranking, expected in zip(rankings, expected_document_ids, strict=True)
        )
        metrics[f"hit_at_{k}"] = round(hits / len(rankings), 4)

    reciprocal_ranks = []
    for ranking, expected in zip(rankings, expected_document_ids, strict=True):
        try:
            reciprocal_ranks.append(1 / (ranking.index(expected) + 1))
        except ValueError:
            reciprocal_ranks.append(0.0)
    metrics["mrr"] = round(sum(reciprocal_ranks) / len(reciprocal_ranks), 4)
    return metrics
