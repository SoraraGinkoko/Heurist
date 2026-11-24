"""在 MinerU 输出的 Markdown 上测试「切分 + 结构化」。

用法：
  .venv\\Scripts\\python.exe scripts\\test_clean_pipeline.py          # 只验证切分
  .venv\\Scripts\\python.exe scripts\\test_clean_pipeline.py --llm   # 调 DeepSeek 结构化全部
"""
import asyncio
import json
import sys

sys.path.insert(0, ".")

from app.services.import_pipeline import analyze_markdown, split_markdown_questions  # noqa: E402

MD = "../data/mineru_out/试题1【函数与极限】答案.md"

md = open(MD, encoding="utf-8").read()
qs = split_markdown_questions(md)
print(f"切分出 {len(qs)} 个题目块")
for q in qs[:4]:
    print("  header:", q.splitlines()[0][:60])
print()

if "--llm" not in sys.argv:
    print("skip LLM (add --llm)")
    sys.exit(0)

from app.config import settings  # noqa: E402

if not settings.llm_api_key:
    print("ERROR: LLM_API_KEY 未配置")
    sys.exit(1)

from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.models import KnowledgePoint, QuestionType  # noqa: E402


async def tags():
    async with SessionLocal() as s:
        kp = list((await s.scalars(select(KnowledgePoint.name))).all())
        qt = list((await s.scalars(select(QuestionType.name))).all())
        return kp, qt


kp_names, qt_names = asyncio.run(tags())
problems = asyncio.run(analyze_markdown(md, kp_names, qt_names, batch_size=5))
print(f"结构化得到 {len(problems)} 道题")
with open("../data/mineru_structured.json", "w", encoding="utf-8") as f:
    json.dump(problems, f, ensure_ascii=False, indent=2)
print("saved -> ../data/mineru_structured.json")
for p in problems[:3]:
    print("-", p.get("content", "")[:80])
