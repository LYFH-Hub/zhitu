请评价候选人对当前技术面试题的回答。

岗位：{{position}}
难度：{{difficulty}}
问题：{{current_question}}
回答：{{answer}}
相关简历证据：
{{context}}

只输出一个 JSON 对象，不要使用 Markdown 代码块：
{
  "score": 0到100的整数,
  "reason": "两到三句有证据的评价",
  "strengths": ["优点"],
  "weaknesses": ["不足"],
  "need_follow_up": true或false
}

当回答含糊、缺少原理或与简历经历矛盾时，need_follow_up 应为 true。
