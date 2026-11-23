"""PDF → 结构化题目 的导入管线。

流程：提取每页文本 → 逐页调用模型（带规则）→ 汇总结构化结果。
扫描页暂不支持，标记为错误返回。
"""
import logging

from app.services.llm import chat_json
from app.services.pdf_extract import extract_pdf
from app.services.prompt import SYSTEM_PROMPT, build_user_prompt

logger = logging.getLogger("import")


async def analyze_pdf(
    path: str,
    kp_names: list[str],
    qt_names: list[str],
    pages=None,
) -> dict:
    pages = pages if pages is not None else extract_pdf(path)
    results: list[dict] = []

    for pg in pages:
        if pg.is_scan or not pg.text.strip():
            results.append({"page": pg.page, "problems": [], "error": "扫描页/无文本（需 OCR，后续阶段支持）"})
            continue

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(pg.text, pg.page, kp_names, qt_names)},
        ]
        try:
            data = await chat_json(messages)
            problems = data.get("problems", []) if isinstance(data, dict) else []
            for p in problems:
                p["source_page"] = pg.page
            results.append({"page": pg.page, "problems": problems, "error": None})
            logger.info("page %d -> %d problems", pg.page, len(problems))
        except Exception as e:  # noqa: BLE001
            logger.exception("page %d 解析失败", pg.page)
            results.append({"page": pg.page, "problems": [], "error": str(e)})

    return {"pages": len(pages), "results": results}
