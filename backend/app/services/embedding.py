"""语义向量：用 fastembed + BGE 中文模型给题目算向量，用于「实质查重」。

- 首次调用懒加载模型（需联网下载一次，约 100MB）。
- 向量按 problem_id 缓存在内存；重启后按需重算（个人题库规模可接受）。
- 模型不可用时自动回退 SimHash（available() == False）。
"""
import logging
import math
import os
from pathlib import Path

# 国内访问 HuggingFace 走镜像；缓存放到项目内（避开系统缓存目录的写入权限问题）
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HOME", str(Path(__file__).resolve().parents[2] / ".hf-cache"))

logger = logging.getLogger("embedding")

_MODEL_NAME = "BAAI/bge-small-zh-v1.5"
_SIM_THRESHOLD = 0.86

_model = None
_state: bool | None = None  # None=未检测 / True / False
_cache: dict[int, list[float]] = {}


def _load() -> bool:
    global _model, _state
    if _state is not None:
        return _state
    try:
        from fastembed import TextEmbedding

        _cache = Path(__file__).resolve().parents[2] / '.hf-cache'
        _model = TextEmbedding(_MODEL_NAME, cache_dir=str(_cache))
        _state = True
        logger.info("embedding 模型已加载: %s", _MODEL_NAME)
    except Exception as e:  # noqa: BLE001
        logger.warning("embedding 模型不可用，回退 SimHash: %s", e)
        _model = None
        _state = False
    return _state


def available() -> bool:
    return _load()


def model_name() -> str:
    return _MODEL_NAME


def threshold() -> float:
    return _SIM_THRESHOLD


def embed(texts: list[str]) -> list[list[float]]:
    """批量编码；模型不可用返回空列表。"""
    if not _load():
        return []
    try:
        return [list(v) for v in _model.embed([t or "" for t in texts])]
    except Exception as e:  # noqa: BLE001
        logger.warning("embed 失败: %s", e)
        return []


def embed_one(text: str) -> list[float] | None:
    out = embed([text])
    return out[0] if out else None


def get_cached(problem_id: int) -> list[float] | None:
    return _cache.get(problem_id)


def set_cached(problem_id: int, vec: list[float]) -> None:
    _cache[problem_id] = vec


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)
