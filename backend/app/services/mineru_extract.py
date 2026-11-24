"""MinerU 提取封装：调用 `.venv-mineru` 里的 mineru-kit 把 PDF 解析为 Markdown。

MinerU 用多进程 + 命名管道，**必须在无沙箱的普通终端里运行**（DSH 沙箱会拦截）。
"""
import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

logger = logging.getLogger("mineru")

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _mineru_bin() -> str:
    exe = BACKEND_DIR / ".venv-mineru" / "Scripts" / "mineru-kit.exe"
    if exe.exists():
        return str(exe)
    # 兜底：在 PATH 里找
    found = shutil.which("mineru-kit")
    return found or ""


def mineru_available() -> bool:
    return bool(_mineru_bin())


def extract_markdown(pdf_path: str, tier: str = "standard", timeout: int = 1800) -> str:
    """调用 MinerU 解析 PDF，返回生成的 Markdown 文本。"""
    exe = _mineru_bin()
    if not exe:
        raise RuntimeError("MinerU 未安装（未找到 .venv-mineru/Scripts/mineru-kit.exe）")

    out_dir = Path(tempfile.mkdtemp(prefix="mineru-out-", dir=str(BACKEND_DIR / "tmp-mineru")))
    env = {
        **os.environ,
        "PYTHONIOENCODING": "utf-8",
        "MINERU_HOME": str(BACKEND_DIR / ".mineru"),
        "MINERU_MODEL_BASE_DIR": str(BACKEND_DIR / ".mineru-models"),
        "MINERU_MODEL_SOURCE": "modelscope",
        "MODELSCOPE_CACHE": str(BACKEND_DIR / ".modelscope-cache"),
    }
    (BACKEND_DIR / "tmp-mineru").mkdir(parents=True, exist_ok=True)

    logger.info("MinerU 解析开始: %s (tier=%s)", pdf_path, tier)
    proc = subprocess.run(
        [exe, "parse", pdf_path, "--output", str(out_dir), "--format", "markdown", "--tier", tier],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=env,
    )
    if proc.returncode != 0:
        logger.error("MinerU stderr: %s", (proc.stderr or "")[-1000:])
        raise RuntimeError(f"MinerU 解析失败（exit={proc.returncode}）")

    mds = sorted(Path(out_dir).rglob("*.md"))
    if not mds:
        raise RuntimeError(f"MinerU 未产出 Markdown（输出目录 {out_dir}）")
    md = mds[0].read_text(encoding="utf-8")
    logger.info("MinerU 解析完成: %d chars", len(md))
    return md
