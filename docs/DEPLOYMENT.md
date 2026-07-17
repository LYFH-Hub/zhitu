# 公网部署

项目已经提供前后端 Dockerfile 和 Docker Compose。本地验证完成后，推荐把前端部署到 Vercel，后端部署到支持 Docker 的 Render 或 Railway，数据库使用支持 `vector` 扩展的 PostgreSQL，Redis 使用托管 Redis。

## 部署前检查

- 百炼控制台已经创建 API Key，并确认免费额度可用。
- API Key 所属地域与 `DASHSCOPE_BASE_URL` 一致。
- PostgreSQL 可以执行 `CREATE EXTENSION vector`。
- Redis 提供标准 `redis://` 或 `rediss://` 连接地址。
- 公网环境变量中没有使用示例密码。
- 已生成至少 32 位随机 `AUTH_SECRET_KEY`，并配置持久化上传目录。
- 已生成独立的 `METRICS_TOKEN`，监控请求通过 `X-Metrics-Token` 访问指标接口。
- 平台可以单独运行 API 容器和 Celery Worker 容器。
- 已检查 `/privacy` 隐私说明，并根据实际部署平台补充运营者和数据保留期限。

## 推送 GitHub

```powershell
git status
git add .
git commit -m "feat: add AI interview MVP"
git branch -M main
git remote add origin 你的GitHub仓库地址
git push -u origin main
```

提交前运行：

```powershell
git status
git diff --cached
```

确认 `.env` 和真实简历没有出现在待提交文件中。

## 后端环境变量

```dotenv
DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@HOST:5432/DATABASE
REDIS_URL=rediss://USER:PASSWORD@HOST:PORT/0
DASHSCOPE_API_KEY=你的百炼APIKey
DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_MODEL=qwen-plus
EMBEDDING_MODEL=text-embedding-v4
EMBEDDING_DIMENSIONS=1024
FRONTEND_ORIGINS=https://你的前端域名
AUTH_SECRET_KEY=至少32位随机字符串
AUTH_TOKEN_EXPIRE_HOURS=72
METRICS_TOKEN=独立的随机监控令牌
CELERY_BROKER_URL=rediss://USER:PASSWORD@HOST:PORT/1
CELERY_RESULT_BACKEND=rediss://USER:PASSWORD@HOST:PORT/2
UPLOAD_DIR=/app/uploads
```

后端使用 `backend/Dockerfile`，容器端口为 `8000`。同一镜像还需启动一个 Worker，命令为 `celery -A app.tasks.celery_app:celery_app worker --loglevel=INFO`。API 与 Worker 必须挂载同一个持久化上传目录。首次启动会执行 Alembic 迁移并创建 `vector` 扩展。

## 前端环境变量

```dotenv
VITE_API_BASE_URL=https://你的后端域名/api
```

前端构建目录为 `frontend/dist`，构建命令为：

```powershell
pnpm install --frozen-lockfile
pnpm build
```

## PGVector 验证

连接公网 PostgreSQL 后执行：

```sql
SELECT extname FROM pg_extension WHERE extname = 'vector';
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_name = 'resume_chunks';
```

健康接口应返回：

```json
{
  "status": "ok",
  "database": "ready",
  "redis": "ready",
  "model_configured": true
}
```

## 公网安全

- 不要把百炼 Key 写入 Vue 环境变量或前端代码。
- 只允许正式前端域名通过 CORS，不要使用 `*`。
- 保留 Redis 限流，并在百炼控制台设置额度告警。
- `/api/metrics` 应只暴露给监控系统或内网，不要直接公开到互联网。
- 配置 `METRICS_TOKEN` 后，监控系统必须在请求中发送 `X-Metrics-Token`；本地未配置时仍可直接查看。
- 定期执行 `scripts/backup.ps1`，并实际演练一次恢复流程。
- 个人演示项目不使用时应暂停后端服务，避免公开接口持续产生费用。
- 上传的简历包含个人信息，公开前应明确数据保留期限；当前账号注销已清理数据库、原始文件和会话缓存。

## 上线后的验证口径

- `scripts/usage-report.ps1` 只读取聚合数量、耗时、评分和反馈类型，不输出邮箱、简历、Prompt 或回答。
- `evaluation.run_concurrency_benchmark` 强制使用名称以 `interview_test` 结尾的测试库和假模型，不能在正式库运行。
- 没有真实内测用户前，不写“真实用户准确率、线上用户数或生产并发量”。收到用户明确同意后，再基于匿名反馈和任务完成率形成真实验证报告。
- 本项目不保存跨场次长期用户画像；单场面试、报告和专项复训数据可以由用户删除。

## 当前无法自动完成的步骤

创建 Render、Railway、Vercel、托管 PostgreSQL 和 Redis 会产生外部账号资源，需要由账号本人登录授权。代码与容器配置完成后，再按所选平台填写上述环境变量即可。
