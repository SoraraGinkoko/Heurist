"""PDF → 结构化题目 的导入管线。

流程：提取每页文本 → 逐页调用模型（带规则）→ 跨页合并重复 → 汇总结构化结果。
扫描页暂不支持，标记为错误返回。
"""
import difflib
import logging
import re

from app.services.llm import chat_json
from app.services.pdf_extract import extract_pdf
from app.services.dedup import hamming, normalize, simhash
from app.services.prompt import SYSTEM_PROMPT, build_user_prompt

logger = logging.getLogger("import")


def _norm_content(content: str) -> str:
    t = (content or "").lower()
    for a, b in [
        ("\\displaystyle", ""),
        ("\\dfrac", "\\frac"),
        ("\\left", ""),
        ("\\right", ""),
        ("$", ""),
        (" ", ""),
        ("\n", ""),
        ("\t", ""),
    ]:
        t = t.replace(a, b)
    return t


def _similar(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a, b).ratio()


def _is_incomplete(p: dict) -> bool:
    return not p.get("answer") and not p.get("solutions")


def _looks_like_solution(content: str) -> bool:
    return (content or "").strip().startswith("解")


def merge_cross_page(results: list[dict], threshold: float = 0.5) -> list[dict]:
    """跨页去重，处理两类边界问题：

    1. 某页首个"题目"其实是上一页最后一题的解答（以「解」开头）→ 并入上一题。
    2. 题面在页尾、解答在次页开头，模型两页各输出一次 → 内容相似且至少一题不完整时合并。
    """
    for i in range(1, len(results)):
        prev = results[i - 1].get("problems") or []
        cur = results[i].get("problems") or []
        if not prev or not cur:
            continue
        last_prev, first_cur = prev[-1], cur[0]

        # 情况 1：解答泄漏成一题
        if _looks_like_solution(first_cur.get("content", "")):
            last_prev.setdefault("solutions", []).append(
                {"kind": "recommended", "title": None, "content": first_cur.get("content", "")}
            )
            cur.pop(0)
            logger.info("跨页合并（解答并入）：page %d 首题并入 page %d 末题", results[i]["page"], results[i - 1]["page"])
            continue

        # 情况 2：跨页重复
        a = _norm_content(last_prev.get("content", ""))
        b = _norm_content(first_cur.get("content", ""))
        if not a or not b:
            continue
        if (_is_incomplete(last_prev) or _is_incomplete(first_cur)) and _similar(a, b) > threshold:
            if first_cur.get("answer") and not last_prev.get("answer"):
                last_prev["answer"] = first_cur["answer"]
            if first_cur.get("analysis") and not last_prev.get("analysis"):
                last_prev["analysis"] = first_cur["analysis"]
            if first_cur.get("solutions"):
                last_prev.setdefault("solutions", []).extend(first_cur["solutions"])
            if last_prev.get("confidence") is None and first_cur.get("confidence") is not None:
                last_prev["confidence"] = first_cur["confidence"]
            cur.pop(0)
            logger.info("跨页合并（重复）：page %d 末题与 page %d 首题", results[i - 1]["page"], results[i]["page"])
    return results


def flatten(result: dict) -> list[dict]:
    problems: list[dict] = []
    for r in result["results"]:
        for p in r["problems"]:
            p["source_page"] = r["page"]
            problems.append(p)
    return problems


async def analyze_pdf(path: str, kp_names: list[str], qt_names: list[str], pages=None) -> dict:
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

    results = merge_cross_page(results)
    return {"pages": len(pages), "results": results}


# ============ OCR/版面工具（MinerU）输出的 Markdown 管线 ============

# 题号切分：兼容 `1.`、`**1 .**`、`## 34.`、`四、`；`## 一、` 这类章节标题也会切开，随后被过滤掉
_QUESTION_SPLIT_RE = re.compile(
    r"(?m)^(?="
    r"(?:\*\*\s*|##\s*)?\d+(?:\s+\d+)*\s*[.．、]"
    r"|##\s*[一二三四五六七八九十]、"
    r"|[一二三四五六七八九十]、"
    r")"
)
_QUESTION_KEEP_RE = re.compile(r"^(?:(?:\*\*\s*|##\s*)?\d|[一二三四五六七八九十]、)")

# 高置信度噪声行：纯页码、纯分值、页眉里的 URL
_NOISE_LINE_RE = re.compile(
    r"(?m)^[ \t]*(?:"
    r"第\s*\d+\s*页"
    r"|\d{1,4}"
    r"|[（(]?\s*\d+\s*分\s*[）)]?"
    r"|.*https?://\S+.*"
    r")[ \t]*$"
)


def clean_markdown(md: str) -> str:
    """预清洗：删除纯页码、纯分值、含 URL 的页眉行（只处理高置信度噪声）。"""
    return _NOISE_LINE_RE.sub("", md)


def _qnum(text: str) -> str:
    m = re.match(r"\s*(?:\*\*\s*|##\s*)?(\d+)", text)
    return m.group(1) if m else ""


def split_markdown_questions(md: str) -> list[str]:
    """按题号切分 MinerU Markdown，返回每题（题干+解答）的文本块（去重）。"""
    parts = [p.strip() for p in _QUESTION_SPLIT_RE.split(md) if p.strip()]
    kept = [p for p in parts if _QUESTION_KEEP_RE.match(p)]

    # 同一份 PDF 可能有重复页/重复段落，同一题会切出多份（其中一份可能是截断的）：
    # 按「题号 + 归一化内容包含关系」判重，保留内容更完整的那份
    out: list[str] = []
    sigs: list[tuple[str, str]] = []
    for p in kept:
        num = _qnum(p)
        nrm = normalize(p)
        dup = None
        for i, (n, onrm) in enumerate(sigs):
            if n == num and (nrm in onrm or onrm in nrm):
                dup = i
                break
        if dup is not None:
            if len(p) > len(out[dup]):
                out[dup] = p
                sigs[dup] = (num, nrm)
            continue
        out.append(p)
        sigs.append((num, nrm))
    return out


def _split_by_length(md: str, max_chars: int = 3000) -> list[str]:
    """没有题号时的兜底：按空行聚合成不超过 max_chars 的段落块，交给模型自己找题目边界。"""
    paras = [x.strip() for x in re.split(r"\n\s*\n", md) if x.strip()]
    chunks: list[str] = []
    buf: list[str] = []
    size = 0
    for para in paras:
        if buf and size + len(para) > max_chars:
            chunks.append("\n\n".join(buf))
            buf, size = [], 0
        buf.append(para)
        size += len(para)
    if buf:
        chunks.append("\n\n".join(buf))
    return chunks or ([md] if md.strip() else [])


async def analyze_markdown(
    md: str,
    kp_names: list[str],
    qt_names: list[str],
    batch_size: int = 5,
    progress_cb=None,
    chapter_names: list[str] | None = None,
) -> list[dict]:
    """把 MinerU 的干净 Markdown 切成题目块，分批交给模型做结构化 + 打标签。

    progress_cb(done_batches, total_batches, total_questions) 在每批完成后回调。
    """
    from app.services.llm import chat_json
    from app.services.prompt import SYSTEM_PROMPT_CLEAN, build_clean_user_prompt

    md = clean_markdown(md)
    questions = split_markdown_questions(md)
    if not questions:
        # 原文没有题号：按长度切段交给模型，让它自己找题目边界
        questions = _split_by_length(md)
        logger.info("未检出题号，按长度切成 %d 段交给模型", len(questions))
    total = (len(questions) + batch_size - 1) // batch_size if questions else 0
    logger.info("markdown 切分出 %d 道题，%d 批", len(questions), total)
    if progress_cb:
        progress_cb(0, total, len(questions))
    problems: list[dict] = []
    for bi, i in enumerate(range(0, len(questions), batch_size)):
        batch = questions[i : i + batch_size]
        chunk = "\n\n".join(batch)
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT_CLEAN},
            {"role": "user", "content": build_clean_user_prompt(chunk, kp_names, qt_names, chapter_names)},
        ]
        try:
            data = await chat_json(messages)
            got = data.get("problems", []) if isinstance(data, dict) else []
            problems.extend(got)
            logger.info("batch %d-%d -> %d problems", i, i + len(batch), len(got))
        except Exception:  # noqa: BLE001
            logger.exception("batch %d 解析失败", i)
        if progress_cb:
            progress_cb(bi + 1, total, len(questions))
    return problems
