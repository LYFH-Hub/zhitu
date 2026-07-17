from app.models.interview import InterviewMessage, InterviewReport, InterviewSession
from app.services.interview import InterviewService
from app.services.report_pdf import ReportPdfService

REPORT_MARKDOWN = """# AI应用开发模拟面试报告

## 综合得分
82

## 总结
候选人能够说明项目主流程，但部分指标缺少验证方法。

## 优势
- 能解释 RAG 检索链路
- 回答有基本结构

## 待提升
- 缺少异常处理细节
- 指标口径不够清晰

## 行动建议
- 补充一次完整压测
- 整理项目架构图
- 练习 STAR 表达
"""


def test_normalize_structured_report() -> None:
    question = InterviewMessage(
        role="assistant", content="什么是 RAG？", kind="question", question_index=1
    )
    answer = InterviewMessage(
        role="user", content="先检索再生成。", kind="answer", question_index=1
    )
    parsed = InterviewService._normalize_report(
        {
            "overall_score": 82,
            "summary": "基础扎实。",
            "strengths": ["理解流程"],
            "weaknesses": ["细节不足"],
            "suggestions": ["补充评测"],
            "questions": [
                {
                    "question_index": 1,
                    "score": 82,
                    "evaluation": "方向正确。",
                    "strengths": ["简洁"],
                    "improvements": ["补充召回"],
                    "reference_answer": "完整流程包括切分、向量化、召回和生成。",
                }
            ],
        },
        [(question, answer)],
    )

    assert parsed["overall_score"] == 82
    assert parsed["questions"][0]["score"] == 82
    assert parsed["questions"][0]["reference_answer"].startswith("完整流程")


def test_normalize_question_text_removes_markdown() -> None:
    raw = "## 第一道题\n**为什么 Dense 召回不够？**"

    cleaned = InterviewService.normalize_question_text(raw)

    assert cleaned == "第一道题\n为什么 Dense 召回不够？"
    assert "**" not in cleaned


def test_build_report_pdf() -> None:
    interview = InterviewSession(
        skill_id="ai-application",
        skill_name="AI应用",
        position="AI应用开发",
        difficulty="实习",
        status="FINISHED",
    )
    report = InterviewReport(
        overall_score=82,
        summary="候选人能够说明项目主流程，并能结合实际经历作答。",
        strengths=["理解 RAG 检索链路", "表达结构清楚"],
        weaknesses=["缺少异常处理细节"],
        suggestions=["补充压测", "整理架构图", "练习项目讲解"],
        markdown=REPORT_MARKDOWN,
    )

    content = ReportPdfService().build(report, interview)

    assert content.startswith(b"%PDF")
    assert len(content) > 2000
