请一次性完成本场模拟面试的最终评价。

方向：{{skill_name}}
难度：{{difficulty}}
目标岗位：{{role_context}}
面试轮次：{{interview_round}}

逐题问答：
{{qa_items}}

只输出一个合法 JSON 对象，不使用 Markdown 代码块：
{
  "overall_score": 0到100的整数,
  "summary": "一段总体评价",
  "strengths": ["有问答证据的优势，2到4条"],
  "weaknesses": ["具体不足，2到4条"],
  "suggestions": ["一周内可执行的建议，3条"],
  "dimensions": {
    "技术基础": 0到100的整数,
    "项目深度": 0到100的整数,
    "工程能力": 0到100的整数,
    "表达结构": 0到100的整数,
    "量化意识": 0到100的整数
  },
  "questions": [
    {
      "question_index": 1,
      "score": 0到100的整数,
      "evaluation": "针对该回答的两到三句评价",
      "strengths": ["该回答的优点"],
      "improvements": ["该回答需要补充的内容"],
      "reference_answer": "结构清晰、适合复习的参考回答"
    }
  ]
}

questions 必须与逐题问答一一对应，question_index 不得遗漏。不得捏造候选人没有说过的经历；参考回答可以补充正确知识，但要和原问题直接相关。
