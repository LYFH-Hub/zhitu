判断是否应该针对当前回答追问一次。

方向：{{skill_name}}
问题：{{current_question}}
回答：{{answer}}

只有回答明显含糊、关键原理缺失、存在值得澄清的矛盾，或候选人提到可深入的真实实践时才追问。不要因为措辞不够完美而追问。

只输出 JSON：
{"need_follow_up": true或false, "reason": "一句话说明判断依据"}
