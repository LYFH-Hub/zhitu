from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.llm.client import LLMClient
from app.prompts import load_prompt, render_prompt


class InterviewGraphState(TypedDict, total=False):
    action: Literal["start", "answer", "finish"]
    skill_name: str
    difficulty: str
    focus_areas: str
    role_context: str
    interview_round: str
    pressure_instruction: str
    context: str
    history: str
    recent_questions: str
    current_question: str
    answer: str
    question_count: int
    target_question_count: int
    follow_up_count: int
    qa_items: str
    practice_instruction: str
    decision: dict[str, Any]
    response_kind: Literal["question", "follow_up", "report"]
    system_prompt: str
    user_prompt: str


class InterviewGraph:
    """LangGraph controls question, follow-up and final-report routing."""

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm
        self.system_template = load_prompt("system")
        self.question_template = load_prompt("question")
        self.follow_up_template = load_prompt("follow_up")
        self.follow_up_decision_template = load_prompt("follow_up_decision")
        self.report_template = load_prompt("report")
        self.graph = self._build_graph()

    def _build_graph(self):  # type: ignore[no-untyped-def]
        builder = StateGraph(InterviewGraphState)
        builder.add_node("prepare_question", self._prepare_question)
        builder.add_node("decide_next", self._decide_next)
        builder.add_node("prepare_follow_up", self._prepare_follow_up)
        builder.add_node("prepare_report", self._prepare_report)
        builder.add_conditional_edges(
            START,
            self._route_entry,
            {
                "start": "prepare_question",
                "answer": "decide_next",
                "finish": "prepare_report",
            },
        )
        builder.add_conditional_edges(
            "decide_next",
            self._route_after_answer,
            {
                "question": "prepare_question",
                "follow_up": "prepare_follow_up",
                "report": "prepare_report",
            },
        )
        builder.add_edge("prepare_question", END)
        builder.add_edge("prepare_follow_up", END)
        builder.add_edge("prepare_report", END)
        return builder.compile()

    async def run(self, state: InterviewGraphState) -> InterviewGraphState:
        result = await self.graph.ainvoke(state)
        return InterviewGraphState(**result)

    @staticmethod
    def _route_entry(state: InterviewGraphState) -> str:
        return state["action"]

    async def _decide_next(self, state: InterviewGraphState) -> InterviewGraphState:
        if state.get("question_count", 0) >= state.get("target_question_count", 8):
            return {"decision": {"need_follow_up": False, "reason": "已达到题目数量"}}
        prompt = render_prompt(
            self.follow_up_decision_template,
            skill_name=state["skill_name"],
            current_question=state.get("current_question", ""),
            answer=state.get("answer", ""),
        )
        decision = await self.llm.complete_json(
            [
                {"role": "system", "content": "你是技术面试流程控制器，只判断是否需要追问。"},
                {"role": "user", "content": prompt},
            ]
        )
        return {
            "decision": {
                "need_follow_up": bool(decision.get("need_follow_up", False)),
                "reason": str(decision.get("reason", "回答已足够，可以进入下一题"))[:300],
            }
        }

    @staticmethod
    def _route_after_answer(state: InterviewGraphState) -> str:
        if state.get("question_count", 0) >= state.get("target_question_count", 8):
            return "report"
        if state.get("decision", {}).get("need_follow_up"):
            return "follow_up"
        return "question"

    def _base_system_prompt(self, state: InterviewGraphState) -> str:
        return render_prompt(
            self.system_template,
            skill_name=state["skill_name"],
            difficulty=state["difficulty"],
            interview_round=state.get("interview_round", "技术一面"),
            pressure_instruction=state.get("pressure_instruction", "正常面试节奏"),
        )

    def _prepare_question(self, state: InterviewGraphState) -> InterviewGraphState:
        prompt = render_prompt(
            self.question_template,
            skill_name=state["skill_name"],
            difficulty=state["difficulty"],
            focus_areas=state.get("focus_areas", ""),
            role_context=state.get("role_context", "未指定目标岗位"),
            interview_round=state.get("interview_round", "技术一面"),
            pressure_instruction=state.get("pressure_instruction", "正常面试节奏"),
            question_number=state.get("question_count", 0) + 1,
            target_question_count=state.get("target_question_count", 8),
            context=state.get("context", "未选择简历，本题仅基于所选方向。"),
            history=state.get("history", "暂无对话"),
            recent_questions=state.get("recent_questions", "暂无"),
            practice_instruction=state.get("practice_instruction", "无专项要求"),
        )
        return {
            "response_kind": "question",
            "system_prompt": self._base_system_prompt(state),
            "user_prompt": prompt,
        }

    def _prepare_follow_up(self, state: InterviewGraphState) -> InterviewGraphState:
        prompt = render_prompt(
            self.follow_up_template,
            skill_name=state["skill_name"],
            current_question=state.get("current_question", ""),
            answer=state.get("answer", ""),
            decision_reason=state.get("decision", {}).get("reason", "需要补充关键细节"),
            context=state.get("context", "未选择简历"),
            role_context=state.get("role_context", "未指定目标岗位"),
            interview_round=state.get("interview_round", "技术一面"),
        )
        return {
            "response_kind": "follow_up",
            "system_prompt": self._base_system_prompt(state),
            "user_prompt": prompt,
        }

    def _prepare_report(self, state: InterviewGraphState) -> InterviewGraphState:
        prompt = render_prompt(
            self.report_template,
            skill_name=state["skill_name"],
            difficulty=state["difficulty"],
            role_context=state.get("role_context", "未指定目标岗位"),
            interview_round=state.get("interview_round", "技术一面"),
            qa_items=state.get("qa_items", "暂无有效作答"),
        )
        return {
            "response_kind": "report",
            "system_prompt": "你是严谨的技术面试复盘顾问，只依据候选人的实际回答评价。",
            "user_prompt": prompt,
        }
