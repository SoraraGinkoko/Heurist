# MathPilot

个人考研数学 AI 学习与解题系统（本地运行，单用户）。

核心目标：**积累结构化的题库、题型分类、解题策略与错题数据，让 AI 越来越懂得如何高效解考研数学题**，而不是一个套壳 ChatGPT。

## 功能

- **资料导入**：上传 PDF/Markdown → 自动分块（题目 / 解答 / 方法 / 定义 / 定理 / 公式）→ 按「内容构成」驱动后续处理
- **题库**：题目增删改查、去重扫描、章节/科目/知识点/题型筛选
- **策略库**：三级抽象（通用/特定/单题）、同义归并、证据（讲义 3 / 例题 1）、AI 审核
- **知识体系**：数学二知识点树 + 内容条目（定义/定理/公式/常见形式）
- **AI 解题**：识别题型 → 检索策略库 → 按策略分步解答（含自检），支持持久化与重新生成
- **答案册**：按试卷顺序生成 PDF（首页答案速查 + 逐题详细解析），存档可回看
- **错题集**：答案册里一键勾选错题
- **LLM 配置**：运行时切换模型 / 阈值，记录 token 与费用

## 技术栈

- 前端：Next.js (App Router) + TypeScript + Tailwind CSS + KaTeX
- 后端：Python + FastAPI + SQLAlchemy 2 (async) + Alembic
- 数据库：SQLite（零配置）；`docker-compose.yml` 预留 PostgreSQL 16 + pgvector
- LLM：OpenAI 兼容接口（默认 DeepSeek）
- PDF 解析：MinerU（可选，无模型时回退到 PyMuPDF 文本提取）

## 快速启动

### 0. 依赖

- Node.js 18+、Python 3.12
- （可选）MinerU 模型与 `mineru-kit`，用于高质量 PDF 解析

### 1. 后端

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env            # 填 DEEPSEEK_API_KEY 等
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m app.seed.run
.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

后端 API 文档：http://127.0.0.1:8000/docs

### 2. 前端

```powershell
cd frontend
npm install
npm run dev
```

浏览器打开 http://localhost:3000

## 目录结构

```
MyMathPilot/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI 入口
│   │   ├── api/               # 路由（documents/techniques/problems/solve/answers/…）
│   │   ├── models/            # SQLAlchemy 模型
│   │   ├── schemas/           # Pydantic 校验
│   │   ├── services/          # 业务逻辑（分块/策略/解题/答案册/LLM…）
│   │   └── seed/              # 数学二种子数据
│   ├── alembic/               # 数据库迁移
│   ├── scripts/               # 功能测试脚本
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── app/               # 页面（题库/资料/策略/知识/答案册/错题集/…）
│       ├── components/        # 组件（任务悬浮窗/去重/公式渲染…）
│       └── lib/               # api.ts + types.ts
├── docs/                      # 设计文档
├── docker/                    # Postgres 初始化脚本
└── docker-compose.yml
```

## 备考范围

按 **数学二**（高等数学 + 线性代数）配置知识点体系，可在 `backend/app/seed/data.py` 调整。

## 测试

`backend/scripts/` 下是功能验证脚本（如 `test_solve_30.py` 跑 30 题解题对照）。运行前先启动后端并确保 `.env` 已配置。

## 切换到 PostgreSQL + pgvector（可选）

1. `docker compose up -d db`
2. 在 `backend/.env` 设置 `DATABASE_URL=postgresql+asyncpg://mathpilot:mathpilot@localhost:5432/mathpilot`
3. 重新 `alembic upgrade head`
