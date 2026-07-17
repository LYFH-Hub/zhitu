# 职途面试官

面向实习求职场景的中文 AI 模拟面试项目。用户可以不上传简历直接面试，也可以关联 PDF 简历，通过 RAG 生成更贴合项目经历的问题。面试期间不显示分数，结束后统一生成总体评价、逐题评分、AI 点评、改进点和参考答案。

![职途面试官面试配置页](docs/images/workspace.png)

## 核心功能

- 8 个固定方向：AI应用、算法与数据结构、Java后端、Python后端、前端开发、系统设计、软件测试、测试开发
- 9 个内置目标岗位；支持手动创建和删除个人岗位，不依赖 JD 自动解析
- 技术一面、技术二面、主管面、HR 面四种轮次，以及可选的压力追问模式
- 关联简历后基于 Embedding 推荐3个岗位，并展示命中技能等推荐依据，不生成虚构匹配分
- 实习、初级、中级三档难度；支持 8、10、12、14、16 题
- 简历可选；无简历可直接面试，有简历时启用 PGVector 语义检索
- LangGraph 根据回答决定新题、智能追问或最终报告，追问计入题目总数
- 问题逐题生成并通过 SSE 实时输出，面试过程不提前泄露评价
- 面试结束后统一生成总体报告与逐题评价、参考答案
- 根据低分题和改进项自动生成8题薄弱点专项复训
- 按方向展示平均得分、高频薄弱点、最近趋势和复训前后分差
- 报告和历史页展示技术基础、项目深度、工程能力、表达结构、量化意识五项能力维度
- 注册登录与用户级数据隔离；首个账号可无损接管升级前的历史数据
- PDF 文本解析与扫描件 RapidOCR，Celery 后台完成切分和向量化，支持进度、自动重试和手动重试
- 简历上传、搜索、详情、删除和关联面试记录
- 面试统计、搜索、继续、重新开始、详情、删除和服务端 PDF 导出
- 面试题目问题标记与结束后 1-5 星整体评价，支持更新反馈并形成改进闭环
- 持久化首字延迟、报告生成耗时、完成原因、完成率和反馈样本数等业务指标
- 账号注销会级联删除业务数据，并清理原始 PDF 与 Redis 会话快照；提供公开隐私说明页
- Redis 会话快照、并发锁和接口限流；PostgreSQL 保存长期业务数据
- 请求 ID、Prometheus 请求/模型指标、数据库备份与显式确认恢复

## 架构

```mermaid
flowchart LR
    Browser[Vue3 多页面界面] -->|REST / SSE| API[FastAPI]
    API -->|提交任务| Worker[Celery Worker]
    API --> ResumeService[Resume Service]
    API --> InterviewService[Interview Service]
    Worker --> Parser[PDF Parser / RapidOCR]
    Worker --> Embedding[百炼 Embedding]
    Embedding --> PG[(PostgreSQL + PGVector)]
    InterviewService --> Graph[LangGraph 路由]
    Graph --> Qwen[通义千问]
    InterviewService --> PG
    InterviewService --> Redis[(Redis)]
    API --> PDF[ReportLab PDF]
    API --> Metrics[Prometheus Metrics]
```

后端采用 `Router -> Service -> Repository -> Database` 分层。LangGraph 负责“新题、追问、报告”的状态路由；Service 负责事务、RAG、Redis 锁和 SSE；模型调用统一经过 `LLMClient`，Prompt 独立保存在 `backend/app/prompts`。

## 技术栈

- 前端：Vue 3、Vue Router、TypeScript、Vite、Element Plus、Lucide
- 后端：Python 3.12、FastAPI、SQLAlchemy 2.0、LangGraph
- AI：百炼 OpenAI 兼容接口、`qwen-plus`、`text-embedding-v4`
- 数据：PostgreSQL 16、PGVector、Redis 7
- 文档：pypdf、pypdfium2、RapidOCR、ReportLab
- 工程：Celery、Alembic、Prometheus Client、uv、pnpm、pytest、Ruff、Docker Compose、GitHub Actions

## 快速启动

### 1. 配置 API Key

项目根目录已经提供 `.env.example`。创建 `.env` 并填写：

```dotenv
DASHSCOPE_API_KEY=你的百炼APIKey
```

API Key 只保存在本机 `.env`，不要提交到 GitHub。

首次打开页面请选择“创建账号”。升级前已有的数据没有绑定用户，首个注册账号会自动接管这些历史记录。

### 2. 启动完整项目

```powershell
docker compose up -d --build
```

第一次启动需要构建镜像，之后重启电脑通常只需：

```powershell
docker compose up -d
```

- 项目页面：<http://localhost:8080>
- Swagger：<http://localhost:8000/docs>
- 健康检查：<http://localhost:8000/api/health>
- Prometheus 指标：<http://localhost:8000/api/metrics>
- PostgreSQL 本机端口：`55432`
- Redis 本机端口：`56379`

停止项目：

```powershell
docker compose down
```

不要随意加 `-v`，它会一并删除 PostgreSQL 和 Redis 数据卷。

备份与恢复：

```powershell
.\scripts\backup.ps1
.\scripts\restore.ps1 -BackupFile .\backups\career-interviewer-时间.dump -ConfirmRestore
```

### 3. 本地开发

先启动基础服务：

```powershell
docker compose up -d postgres redis
```

本地运行后端时，数据库地址需要使用 `localhost`，不能使用 Docker 内部主机名 `postgres`：

```powershell
cd backend
$env:DATABASE_URL="postgresql+asyncpg://interview:interview@localhost:55432/interview"
$env:REDIS_URL="redis://localhost:56379/0"
uv sync --all-groups
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

另开一个终端启动异步 Worker：

```powershell
cd backend
$env:DATABASE_URL="postgresql+asyncpg://interview:interview@localhost:55432/interview"
$env:REDIS_URL="redis://localhost:56379/0"
$env:CELERY_BROKER_URL="redis://localhost:56379/1"
$env:CELERY_RESULT_BACKEND="redis://localhost:56379/2"
uv run celery -A app.tasks.celery_app:celery_app worker --loglevel=INFO --pool=solo
```

前端：

```powershell
cd frontend
pnpm install
pnpm dev
```

## 质量检查

```powershell
cd backend
uv run ruff check app tests migrations evaluation
uv run alembic check
uv run pytest -q

cd ../frontend
pnpm typecheck
pnpm build
```

测试库模拟并发验证（使用假模型，不消耗百炼额度）：

```powershell
cd backend
$env:DATABASE_URL="postgresql+asyncpg://interview:interview@localhost:55432/interview_test"
$env:REDIS_URL="redis://localhost:56379/0"
$env:RUN_CONCURRENCY_BENCHMARK="1"
uv run python -m evaluation.run_concurrency_benchmark
```

当前本机基线中，5/10 个虚拟用户同时开始面试均为 0% 错误，P95 响应时间分别约为 221 ms 和 557 ms，跨用户隔离检查通过。脚本使用 ASGI 测试客户端和假模型，只验证小规模并发下的应用与真实 PostgreSQL/Redis 链路，不能表述为公网吞吐能力。

生成不包含邮箱、简历和回答正文的聚合使用报告：

```powershell
.\scripts\usage-report.ps1
```

## 检索评测基线

仓库提供一套可重复运行的合成评测集，包含8份技术简历和24条带正确文档标注的查询。评测使用 `text-embedding-v4` 和余弦相似度，与 PGVector 在线检索使用相同的距离逻辑。

当前实测结果：

- `Hit@1 / Hit@2 / Hit@4 = 100%`
- `MRR = 1.0`
- 本地余弦排序 `P95 = 0.3992 ms`
- 33条文本向量化批量调用总耗时约 `24.4 s`

运行方式：

```powershell
cd backend
uv run python -m evaluation.run_retrieval_benchmark
```

数据集位于 `backend/evaluation/retrieval_dataset.json`，结果写入 `docs/evaluation/retrieval.json`。这些数字只代表小型合成集，不能表述为真实用户准确率；后续应继续加入匿名真实简历和更难的相似负样本。

真实 PostgreSQL/PGVector 与 Redis 端到端测试：

```powershell
cd backend
$env:RUN_INTEGRATION="1"
$env:DATABASE_URL="postgresql+asyncpg://interview:interview@localhost:55432/interview_test"
$env:REDIS_URL="redis://localhost:56379/0"
uv run pytest tests/test_integration.py -q
```

## 目录

```text
backend/app/
  api/           REST 与 SSE 接口
  graph/         LangGraph 状态与条件路由
  models/        SQLAlchemy 数据模型
  domain/        面试状态和题数等领域常量
  prompts/       问题、追问判断和报告 Prompt
  rag/           PDF/OCR、切分与向量检索
  repositories/  数据访问
  services/      业务、事务、缓存和 PDF
  tasks/         Celery 异步简历任务
  skills.py      8 个内置面试方向
  evaluation/    RAG 检索数据集、指标和评测脚本
frontend/src/
  api/           REST、上传进度与 SSE 客户端
  components/    应用外壳与导航
  views/         面试、简历和记录页面
docs/            项目讲解与部署说明
.github/         GitHub Actions 自动化检查
```

Docker 启动后端时会自动执行 `alembic upgrade head`。数据库结构变更统一保存在 `backend/migrations`，不再由应用启动代码临时执行 `ALTER TABLE`。

## 项目文档

- [项目讲解与面试准备](docs/PROJECT_GUIDE.md)
- [部署说明](docs/DEPLOYMENT.md)
- FastAPI 启动后可在 `/docs` 查看完整 API 定义

## 当前边界

这是具备可运行工程链路的个人作品集项目，不应包装成已经过大规模生产验证的招聘系统。当前没有长期用户画像，也不会跨场次记忆用户；没有真实用户样本、生产压测容量、内容安全审核、语音面试、多人组织权限和公网运维数据。合成检索集和模拟并发指标都不能表述为真实用户准确率或生产能力。
