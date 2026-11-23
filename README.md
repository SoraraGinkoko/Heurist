# MathPilot

个人考研数学 AI 学习与解题系统（本地运行，单用户）。

核心目标：**积累结构化的个人题库、题型分类、解题技巧与错题数据，让 AI 越来越懂得如何高效解考研数学题**，而不是一个套壳 ChatGPT。

## 当前进度

- [x] 第一阶段：项目基础框架 + 题库增删改查（已完成）
- [ ] 第二阶段：PDF 智能导入
- [ ] 第三阶段：AI 智能解题
- [ ] 第四阶段：知识库与解法库
- [ ] 第五阶段：错题本
- [ ] 第六阶段：相似题与专项训练
- [ ] 第七阶段：自动出题

## 技术栈

- 前端：Next.js + TypeScript + Tailwind CSS + KaTeX
- 后端：Python 3.12 + FastAPI + SQLAlchemy 2 (async) + Alembic
- 数据库：第一阶段用 **SQLite**（零配置）；后续切换到 **PostgreSQL 16 + pgvector**（`docker-compose.yml` 已提供）
- 数学工具：SymPy（阶段 3 引入）

## 快速启动

> 第一阶段无需 Docker，直接用 SQLite。

### 1. 后端

```powershell
cd backend
py -3.12 -m venv .venv --system-site-packages --without-pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m alembic upgrade head     # 建表
.venv\Scripts\python.exe -m app.seed.run             # 写入知识点/题型/技巧种子数据
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

后端 API 文档：http://127.0.0.1:8000/docs

### 2. 前端

```powershell
cd frontend
npm install
npm run dev
```

浏览器打开 http://localhost:3000

## 切换到 PostgreSQL + pgvector（后续阶段）

1. 安装/启动 WSL2 与 Docker Desktop。
2. `docker compose up -d db`（已含 pgvector 扩展初始化）。
3. 在 `backend/.env` 设置：
   ```
   DATABASE_URL=postgresql+asyncpg://mathpilot:mathpilot@localhost:5432/mathpilot
   ```
4. 重新 `alembic upgrade head`（或做数据迁移）。

## 目录结构

```
MyMathPilot/
├── docker-compose.yml        # Postgres + pgvector（后续阶段用）
├── .env.example              # 环境变量模板
├── backend/                  # FastAPI 后端
│   ├── app/
│   │   ├── main.py           # 入口
│   │   ├── models/           # SQLAlchemy 模型
│   │   ├── schemas/          # Pydantic 校验
│   │   ├── api/              # 路由
│   │   ├── services/         # 业务逻辑
│   │   └── seed/             # 种子数据（数学二知识点/题型/技巧）
│   ├── alembic/              # 数据库迁移
│   └── tests/                # 冒烟测试
├── frontend/                 # Next.js 前端
├── docs/                     # 技术文档
└── docker/initdb/            # 数据库初始化脚本
```

## 备考范围

当前按 **数学二**（高等数学 + 线性代数）配置知识点体系；范围可在 `backend/app/seed/data.py` 中调整。

## 测试

```powershell
cd backend
.venv\Scripts\python.exe tests\smoke_test.py   # 需后端已启动
```

## 说明：DSH 沙箱适配

在 DSH 沙箱（`workspace-write` 模式）下，`tempfile.mkdtemp` 创建的目录内无法写文件，会导致 `pip install` 解包 wheel 失败。已通过在 venv 的 `site-packages` 放置 `sitecustomize.py`（把 `mkdtemp` 换成 `os.makedirs` 实现）规避。该文件仅存在于本地 `.venv/`（已被 gitignore），正常环境无需此补丁。详见 `docs/dsh-sandbox.md`。
