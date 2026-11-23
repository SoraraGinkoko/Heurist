# 架构设计

## 总体架构

单机本地 Web 应用，前后端分离，无多用户/权限系统。

```
浏览器 (Next.js, 端口 3000)
   │  HTTP / JSON
   ▼
FastAPI 后端 (端口 8000)
   │  async SQLAlchemy
   ▼
PostgreSQL 16 + pgvector (Docker, 端口 5432)
```

## 设计原则

1. **数据资产优先**：题库、题型、技巧、错题、薄弱点数据相互关联、可持久化，是系统真正的价值。
2. **AI 作为"懂考研技巧的助教"**：不直接无约束推理，而是走"题型识别 → 突破口 → 技巧匹配 → 生成解答 → 验证"流程。
3. **最小上下文上传**：只向模型传当前任务所需内容，不无差别上传题库。
4. **人工兜底**：AI 结果保留人工修改/反馈；未验证内容不入正式题库。
5. **渐进式演进**：严格按七阶段路线，不做超范围的大而全。

## 后端结构（backend/）

```
app/
├── main.py          # FastAPI 应用入口、路由注册、CORS
├── config.py        # pydantic-settings 配置
├── db.py            # async engine / session
├── core/            # 日志、异常、统一响应
├── models/          # SQLAlchemy 模型
├── schemas/         # Pydantic 请求/响应模型
├── api/             # 路由（按资源分文件）
├── services/        # 业务逻辑
└── seed/            # 种子数据（知识点/章节/题型）
```

## 前端结构（frontend/）

Next.js App Router + Tailwind + KaTeX。页面：Dashboard / 题库 / 题目详情 / 智能解题 / PDF 导入 / 错题本 / 训练中心（按阶段逐步启用）。

## AI 模型适配层（阶段 3 实现）

- 以 OpenAI 兼容协议为基准，封装统一接口 `chat(messages, ...)` / `vision(...)`。
- API Key 只存后端环境变量，绝不暴露前端。
- 记录：模型名、调用时间、Prompt 版本、结果、token 用量。
- 缓存键 = 题目内容 hash + 任务类型 + 模型 + Prompt 版本。
