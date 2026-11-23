"""本地测试：PDF 提取 +（可选）调用模型结构化。

用法（在 backend 目录下）：
  .venv\\Scripts\\python.exe scripts\\test_import.py "..\\试题1【函数与极限】答案.pdf"
  # 加 --llm 才会真正调用模型（需先在 backend/.env 配 LLM_API_KEY）
  .venv\\Scripts\\python.exe scripts\\test_import.py "..\\试题1【函数与极限】答案.pdf" --llm
"""
import asyncio
import json
import sys
import time

sys.path.insert(0, ".")

from app.config import settings  # noqa: E402
from app.services.import_pipeline import analyze_pdf  # noqa: E402
from app.services.pdf_extract import extract_pdf  # noqa: E402


def _tags():
    from sqlalchemy import select

    from app.db import SessionLocal
    from app.models import KnowledgePoint, QuestionType

    async def run():
        async with SessionLocal() as s:
            kp = list((await s.scalars(select(KnowledgePoint.name))).all())
            qt = list((await s.scalars(select(QuestionType.name))).all())
            return kp, qt

    return asyncio.run(run())


def main():
    if len(sys.argv) < 2:
        print("usage: test_import.py <pdf> [--llm]")
        return 1
    path = sys.argv[1]
    run_llm = "--llm" in sys.argv

    t0 = time.time()
    pages = extract_pdf(path)
    print(f"[extract] {len(pages)} pages in {time.time() - t0:.1f}s")
    for pg in pages:
        print(f"  page {pg.page}: chars={pg.chars}, is_scan={pg.is_scan}, text_len={len(pg.text)}")

    with open("..\\data\\extracted.txt", "w", encoding="utf-8") as f:
        for pg in pages:
            f.write(f"\n\n===== PAGE {pg.page} =====\n{pg.text}\n")
    print("-> ../data/extracted.txt")

    if not run_llm:
        print("skip LLM (add --llm to call model)")
        return 0

    if not settings.llm_api_key:
        print("ERROR: LLM_API_KEY 未配置，请在 backend/.env 设置")
        return 1

    kp, qt = _tags()
    print(f"[tags] {len(kp)} knowledge points, {len(qt)} question types")

    result = asyncio.run(analyze_pdf(path, kp, qt, pages=pages))
    with open("..\\data\\import_result.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    total = sum(len(r["problems"]) for r in result["results"])
    print(f"[llm] {total} problems -> ../data/import_result.json")
    for r in result["results"]:
        print(f"  page {r['page']}: {len(r['problems'])} problems, error={r['error']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
