from enum import StrEnum


class DifficultyType(StrEnum):
    INTERN = "实习"
    JUNIOR = "初级"
    INTERMEDIATE = "中级"


class InterviewStatus(StrEnum):
    CREATED = "CREATED"
    RUNNING = "RUNNING"
    FINISHED = "FINISHED"


class InterviewMode(StrEnum):
    STANDARD = "STANDARD"
    FOCUSED = "FOCUSED"


class InterviewRound(StrEnum):
    TECH_FIRST = "技术一面"
    TECH_SECOND = "技术二面"
    MANAGER = "主管面"
    HR = "HR面"


class QuestionFeedbackIssue(StrEnum):
    RELEVANT = "相关"
    TOO_HARD = "太难"
    TOO_EASY = "太简单"
    DUPLICATE = "题目重复"
    FABRICATED = "捏造经历"


QUESTION_COUNT_OPTIONS = (8, 10, 12, 14, 16)
DEFAULT_QUESTION_COUNT = QUESTION_COUNT_OPTIONS[0]
ABILITY_DIMENSIONS = ("技术基础", "项目深度", "工程能力", "表达结构", "量化意识")
