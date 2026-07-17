import pytest

from evaluation.metrics import retrieval_metrics


def test_retrieval_metrics() -> None:
    result = retrieval_metrics(
        rankings=[
            ["resume-a", "resume-b", "resume-c"],
            ["resume-a", "resume-b", "resume-c"],
        ],
        expected_document_ids=["resume-a", "resume-b"],
        k_values=[1, 2],
    )

    assert result["hit_at_1"] == 0.5
    assert result["hit_at_2"] == 1.0
    assert result["mrr"] == 0.75


def test_retrieval_metrics_rejects_mismatched_input() -> None:
    with pytest.raises(ValueError, match="same length"):
        retrieval_metrics([["resume-a"]], [], [1])
