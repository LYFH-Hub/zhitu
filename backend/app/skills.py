from dataclasses import dataclass


@dataclass(frozen=True)
class SkillDefinition:
    id: str
    name: str
    description: str
    focus_areas: tuple[str, ...]


SKILLS: tuple[SkillDefinition, ...] = (
    SkillDefinition(
        "ai-application",
        "AI应用",
        "大模型应用、RAG、Agent 与工程落地",
        ("大模型 API", "Prompt 设计", "RAG", "Agent/工具调用", "服务化与评测"),
    ),
    SkillDefinition(
        "algorithm",
        "算法与数据结构",
        "常用数据结构、算法思想与复杂度分析",
        ("数组与链表", "树与图", "排序与查找", "动态规划", "复杂度分析"),
    ),
    SkillDefinition(
        "java-backend",
        "Java后端",
        "Java 基础、Spring 生态与后端工程能力",
        ("Java 基础", "JVM", "Spring Boot", "数据库", "缓存与并发"),
    ),
    SkillDefinition(
        "python-backend",
        "Python后端",
        "Python、FastAPI 与后端服务开发",
        ("Python 基础", "FastAPI", "异步编程", "数据库", "接口设计"),
    ),
    SkillDefinition(
        "frontend",
        "前端开发",
        "JavaScript、Vue 与浏览器端工程实践",
        ("JavaScript", "Vue", "浏览器原理", "网络请求", "前端工程化"),
    ),
    SkillDefinition(
        "system-design",
        "系统设计",
        "面向实际业务的架构拆分与技术权衡",
        ("需求拆分", "数据模型", "缓存", "高可用", "可观测性"),
    ),
    SkillDefinition(
        "software-testing",
        "软件测试",
        "测试设计、缺陷分析与质量保障",
        ("测试用例", "接口测试", "性能测试", "缺陷管理", "测试流程"),
    ),
    SkillDefinition(
        "test-development",
        "测试开发",
        "自动化测试平台与质量工具开发",
        ("自动化测试", "Pytest", "接口平台", "CI/CD", "测试工具开发"),
    ),
)

SKILL_BY_ID = {skill.id: skill for skill in SKILLS}


def get_skill(skill_id: str) -> SkillDefinition | None:
    return SKILL_BY_ID.get(skill_id)
