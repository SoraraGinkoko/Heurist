"""端到端测试：为文档 #1 生成答案册（多数题已有答案，只对无答案的走策略解）。"""
import asyncio
import sys

sys.path.insert(0, ".")

from app.api.documents import _DOC_TASKS, _run_answer_book  # noqa: E402


async def main() -> None:
    tid = "test-book"
    _DOC_TASKS[tid] = {
        "status": "running",
        "progress": 0,
        "stage": "",
        "total": 0,
        "pdf_url": None,
        "count": 0,
        "error": None,
    }
    await _run_answer_book(tid, 1)
    print(_DOC_TASKS[tid])


if __name__ == "__main__":
    asyncio.run(main())
