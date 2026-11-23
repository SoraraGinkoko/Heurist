# 数据模型

## 核心实体

| 表 | 说明 | 关键字段 |
|---|---|---|
| subjects | 科目 | name, applicable_scopes(数一/二/三) |
| chapters | 章节（隶属科目） | subject_id, name, order |
| knowledge_points | 知识点（树形） | chapter_id, parent_id, name, order |
| question_types | 题型（树形） | parent_id, name, order |
| techniques | 解题技巧 | name, recognition_features, applicability_conditions, core_strategy, steps, limitations, pitfalls |
| problems | 题目 | subject_id, chapter_id, content(LaTeX), difficulty, source_name, pdf_file, page_number, answer, analysis, review_status, is_favorite, note |
| solutions | 解法（一题多解） | problem_id, kind(推荐/备选), title, content, is_verified, feedback, order |

## 多对多关联

| 关联表 | 关系 |
|---|---|
| problem_knowledge_points | 题目 ↔ 知识点 |
| problem_question_types | 题目 ↔ 题型 |
| problem_techniques | 题目 ↔ 技巧（题目用到的技巧） |
| technique_question_types | 技巧 ↔ 题型（技巧可用于哪些题型） |

## 设计说明

- **科目/章节**在题目上做冗余字段（便于筛选），**知识点/题型/技巧**用多对多。
- **解法独立成表**：一题可多解，解法可收藏/反馈/复用，不塞进题目的 JSON 字段。
- **review_status**：草稿 / 待审核 / 已确认。AI 生成与 PDF 导入默认"待审核"，人工确认后才算正式题库。
- 难度用 1–5 整数。

## 后续扩展（阶段 5/6 新增）

- 错题本、错因分类、薄弱知识点档案。
- problems 上增加 `embedding vector` 列，启用 pgvector 做混合检索。
