from app.llm.client import LLMClient


def test_parse_json_from_markdown_fence() -> None:
    result = LLMClient._parse_json_object('```json\n{"score": 82}\n```')

    assert result["score"] == 82


def test_parse_json_with_surrounding_text() -> None:
    result = LLMClient._parse_json_object('评价如下：{"score": 70, "reason": "清楚"}。')

    assert result == {"score": 70, "reason": "清楚"}
