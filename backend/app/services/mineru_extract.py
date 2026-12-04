"""MinerU 提取封装：调用 .venv-mineru 把 PDF 解析为 Markdown。

MinerU 用多进程 + 命名管道，必须在无沙箱的普通终端里运行（DSH 沙箱会拦截）。
目录改名后 .exe 启动器会失效，因此优先用 venv 的 python 直接调模块。
"""
import logging
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

logger = logging.getLogger("mineru")

BACKEND_DIR = Path(__file__).resolve().parents[2]
_VENV = BACKEND_DIR / ".venv-mineru" / "Scripts"
_PY = _VENV / "python.exe"
_EXE = _VENV / "mineru-kit.exe"
_BOOT = "import sys; from mineru.kit.main import main; sys.exit(main())"


def mineru_available() -> bool:
    return _PY.exists() or _EXE.exists() or bool(shutil.which("mineru-kit"))


def _base_cmd() -> list[str]:
    if _PY.exists():
        return [str(_PY), "-c", _BOOT]
    if _EXE.exists():
        return [str(_EXE)]
    found = shutil.which("mineru-kit")
    if not found:
        raise RuntimeError("MinerU 未安装（未找到 .venv-mineru）")
    return [found]


def extract_markdown(pdf_path: str, tier: str = "standard", timeout: int = 1800) -> str:
    """调用 MinerU 解析 PDF，返回生成的 Markdown 文本。"""
    base = _base_cmd()

    tmp_root = BACKEND_DIR / "tmp-mineru"
    tmp_root.mkdir(parents=True, exist_ok=True)
    out_dir = Path(tempfile.mkdtemp(prefix="mineru-out-", dir=str(tmp_root)))

    env = {
        **os.environ,
        "PYTHONIOENCODING": "utf-8",
        "MINERU_HOME": str(BACKEND_DIR / ".mineru"),
        "MINERU_MODEL_BASE_DIR": str(BACKEND_DIR / ".mineru-models"),
        "MINERU_MODEL_SOURCE": "modelscope",
        "MODELSCOPE_CACHE": str(BACKEND_DIR / ".modelscope-cache"),
    }

    cmd = base + ["parse", pdf_path, "--output", str(out_dir), "--format", "markdown", "--tier", tier]
    logger.info("MinerU 解析开始: %s (tier=%s)", pdf_path, tier)
    proc = subprocess.run(
        cmd,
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
    md = _drop_inline_images(md)
    logger.info("MinerU 解析完成: %d chars", len(md))
    return md


# MinerU 有时把图片内嵌成 base64（单张可达数十万字符），对题库无意义，
# 且超大内容会让 SQLite 写入失败（unable to open database file），入库前剥掉。
_INLINE_IMG = re.compile(r"!\[[^\]]*\]\(\s*data:[^)\s]{200,}\)", re.S)
_HTML_IMG = re.compile(r"<img[^>]*base64[^>]*>", re.S)


def _drop_inline_images(md: str) -> str:
    md = _INLINE_IMG.sub("", md)
    md = _HTML_IMG.sub("", md)
    return md
