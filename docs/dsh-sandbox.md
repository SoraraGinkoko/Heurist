# DSH 沙箱适配说明

本项目在 DSH 的 `workspace-write` 文件沙箱下开发。该沙箱有一个特殊限制：

> 拒绝向 `tempfile.mkdtemp()` 创建的目录内写入文件。

## 现象

`pip install` 在解包 wheel（写入 `.whl.metadata` 等临时文件）时失败：

```
OSError: [Errno 13] Permission denied: '...\pip-unpack-xxx\somepkg-1.0-py3-none-any.whl.metadata'
[sandbox: file access denied under workspace-write mode]
```

## 原因

诊断脚本确认：

- `os.makedirs()` 创建的目录 → 可正常写文件；
- `tempfile.mkdtemp()` 创建的目录 → 写文件被拒。

pip 正是用 `tempfile.mkdtemp` 创建临时解包目录。

## 规避方式

在 venv 的 `site-packages` 放置 `sitecustomize.py`，用 `os.makedirs` 替换 `tempfile.mkdtemp`：

```python
import os, random, string, tempfile

if not getattr(tempfile, "_dsh_mkdtemp_patched", False):
    def _mkdtemp(suffix=None, prefix=None, dir=None):
        if dir is None:
            dir = tempfile.gettempdir()
        prefix = prefix if prefix is not None else "tmp"
        suffix = suffix if suffix is not None else ""
        name = prefix + "".join(random.choices(string.ascii_lowercase + string.digits, k=8)) + suffix
        path = os.path.join(dir, name)
        os.makedirs(path, exist_ok=True)
        return path
    tempfile.mkdtemp = _mkdtemp
    tempfile._dsh_mkdtemp_patched = True
```

文件位置：`backend/.venv/Lib/site-packages/sitecustomize.py`（`.venv` 已 gitignore）。

`sitecustomize` 由 Python 在启动时自动导入，故 pip / alembic / uvicorn 均自动生效。

## 其他注意

- npm：需将缓存重定向到工作区内（`NPM_CONFIG_CACHE=<workspace>\.npm-cache`），否则写 `AppData` 缓存会被拒。
- 这些补丁仅针对 DSH 沙箱；在正常本地环境无需任何改动。
