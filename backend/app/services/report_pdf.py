import io
from html import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import (
    KeepTogether,
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models.interview import InterviewReport, InterviewSession


class ReportPdfService:
    def build(self, report: InterviewReport, interview: InterviewSession) -> bytes:
        buffer = io.BytesIO()
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        document = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=22 * mm,
            rightMargin=22 * mm,
            topMargin=20 * mm,
            bottomMargin=18 * mm,
            title=f"{interview.position}模拟面试报告",
            author="职途面试官",
        )
        styles = self._styles()
        story = [
            Paragraph("职途面试官", styles["eyebrow"]),
            Paragraph(f"{escape(interview.position)}模拟面试报告", styles["title_cn"]),
            Spacer(1, 4 * mm),
            self._summary_table(report, interview, styles),
            Spacer(1, 7 * mm),
            *(
                [
                    Paragraph("能力维度", styles["heading_cn"]),
                    self._dimensions_table(report, styles),
                    Spacer(1, 5 * mm),
                ]
                if report.dimensions
                else []
            ),
            Paragraph("总体评价", styles["heading_cn"]),
            Paragraph(escape(report.summary), styles["body_cn"]),
            Spacer(1, 5 * mm),
            *self._list_section("表现优势", report.strengths, styles),
            *self._list_section("待提升项", report.weaknesses, styles),
            *self._list_section("行动建议", report.suggestions, styles),
            Spacer(1, 3 * mm),
            Paragraph("逐题复盘", styles["heading_cn"]),
        ]
        for question, answer in self._question_answer_pairs(interview):
            story.extend(
                [
                    Paragraph(
                        f"第 {answer.question_index} 题 · {answer.score or 0} 分",
                        styles["question_cn"],
                    ),
                    Paragraph(f"<b>问题：</b>{escape(question.content)}", styles["body_cn"]),
                    Spacer(1, 1.5 * mm),
                    Paragraph(f"<b>回答：</b>{escape(answer.content)}", styles["body_cn"]),
                    Spacer(1, 1.5 * mm),
                    Paragraph(
                        "<b>评价：</b>"
                        + escape((answer.evaluation or {}).get("evaluation", "暂无")),
                        styles["body_cn"],
                    ),
                    Spacer(1, 1.5 * mm),
                    Paragraph(
                        f"<b>参考回答：</b>{escape(answer.reference_answer or '暂无')}",
                        styles["body_cn"],
                    ),
                    Spacer(1, 5 * mm),
                ]
            )
        document.build(story, onFirstPage=self._footer, onLaterPages=self._footer)
        return buffer.getvalue()

    @staticmethod
    def _styles() -> dict[str, ParagraphStyle]:
        base = getSampleStyleSheet()
        return {
            "eyebrow": ParagraphStyle(
                "EyebrowCN",
                parent=base["Normal"],
                fontName="STSong-Light",
                fontSize=9,
                leading=13,
                textColor=colors.HexColor("#167D75"),
                spaceAfter=3 * mm,
            ),
            "title_cn": ParagraphStyle(
                "TitleCN",
                parent=base["Title"],
                fontName="STSong-Light",
                fontSize=22,
                leading=30,
                textColor=colors.HexColor("#172126"),
                alignment=TA_CENTER,
            ),
            "heading_cn": ParagraphStyle(
                "HeadingCN",
                parent=base["Heading2"],
                fontName="STSong-Light",
                fontSize=13,
                leading=19,
                textColor=colors.HexColor("#172126"),
                spaceBefore=3 * mm,
                spaceAfter=2 * mm,
            ),
            "question_cn": ParagraphStyle(
                "QuestionCN",
                parent=base["Heading3"],
                fontName="STSong-Light",
                fontSize=11,
                leading=17,
                textColor=colors.HexColor("#3347A8"),
                spaceBefore=2 * mm,
                spaceAfter=2 * mm,
            ),
            "body_cn": ParagraphStyle(
                "BodyCN",
                parent=base["BodyText"],
                fontName="STSong-Light",
                fontSize=10.5,
                leading=18,
                textColor=colors.HexColor("#334047"),
            ),
            "metric_cn": ParagraphStyle(
                "MetricCN",
                parent=base["Normal"],
                fontName="STSong-Light",
                fontSize=10,
                leading=15,
                textColor=colors.HexColor("#334047"),
            ),
        }

    @staticmethod
    def _summary_table(
        report: InterviewReport,
        interview: InterviewSession,
        styles: dict[str, ParagraphStyle],
    ) -> Table:
        data = [
            [
                Paragraph("综合得分", styles["metric_cn"]),
                Paragraph("岗位", styles["metric_cn"]),
                Paragraph("难度", styles["metric_cn"]),
            ],
            [
                Paragraph(f"<b>{report.overall_score}</b> / 100", styles["metric_cn"]),
                Paragraph(escape(interview.position), styles["metric_cn"]),
                Paragraph(escape(interview.difficulty), styles["metric_cn"]),
            ],
        ]
        table = Table(data, colWidths=[50 * mm, 58 * mm, 42 * mm], hAlign="LEFT")
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAF4F2")),
                    ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#F7F9F8")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CDD7D4")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCE4E2")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 9),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        return table

    @staticmethod
    def _list_section(
        title: str,
        items: list[str],
        styles: dict[str, ParagraphStyle],
    ) -> list[object]:
        list_items = [
            ListItem(Paragraph(escape(item), styles["body_cn"]), leftIndent=5 * mm)
            for item in items
        ]
        flowable = ListFlowable(
            list_items,
            bulletType="bullet",
            start="circle",
            leftIndent=5 * mm,
            bulletFontName="STSong-Light",
            bulletFontSize=7,
        )
        return [
            KeepTogether([Paragraph(title, styles["heading_cn"]), flowable]),
            Spacer(1, 3 * mm),
        ]

    @staticmethod
    def _dimensions_table(
        report: InterviewReport,
        styles: dict[str, ParagraphStyle],
    ) -> Table:
        names = list(report.dimensions)
        data = [
            [Paragraph(escape(name), styles["metric_cn"]) for name in names],
            [Paragraph(f"<b>{report.dimensions[name]}</b>", styles["metric_cn"]) for name in names],
        ]
        table = Table(data, colWidths=[30 * mm] * len(names), hAlign="LEFT")
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF0FF")),
                    ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#F7F8FC")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCE1EA")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E4E8EF")),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ]
            )
        )
        return table

    @staticmethod
    def _footer(canvas, document) -> None:  # type: ignore[no-untyped-def]
        canvas.saveState()
        canvas.setFont("STSong-Light", 8)
        canvas.setFillColor(colors.HexColor("#7B878C"))
        canvas.drawString(22 * mm, 10 * mm, "职途面试官 - AI 模拟面试报告")
        canvas.drawRightString(188 * mm, 10 * mm, str(document.page))
        canvas.restoreState()

    @staticmethod
    def _question_answer_pairs(interview: InterviewSession):  # type: ignore[no-untyped-def]
        questions = {
            item.question_index: item
            for item in interview.messages
            if item.role == "assistant" and item.question_index is not None
        }
        return [
            (questions[item.question_index], item)
            for item in interview.messages
            if item.role == "user" and item.question_index in questions
        ]
