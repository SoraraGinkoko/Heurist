import httpx

BASE = "http://127.0.0.1:8000"

LECTURE_MD = """# 第一章 极限

## 一、求极限的常用方法

### 1. 等价无穷小替换

当 x→0 时，sin x ~ x, tan x ~ x, ln(1+x) ~ x, e^x - 1 ~ x, 1-cos x ~ x^2/2。

方法总结：求极限时，乘除因子可以直接用等价无穷小替换；加减项不能直接替换，需要结合泰勒展开或通分。

### 2. 洛必达法则

若极限为 0/0 或 ∞/∞ 型，且分子分母可导，则可用洛必达法则求极限。

注意：非未定式不能直接用；求导后若更复杂应换方法。
"""

r = httpx.post(
    f"{BASE}/api/documents",
    json={"title": "测试讲义", "markdown": LECTURE_MD, "doc_type": "lecture"},
    timeout=60,
)
print("doc:", r.status_code, r.json())
doc_id = r.json()["id"]

chunks = httpx.get(f"{BASE}/api/documents/{doc_id}/chunks", timeout=60).json()
print("chunks:", [(c["id"], c["primary_type"], c["tags"]) for c in chunks])

lecture_chunks = [
    c
    for c in chunks
    if "lecture_method" in (c["tags"] or []) and len(c["content"] or "") > 50
]
print("lecture chunks:", [(c["id"], c["primary_type"], c["tags"]) for c in lecture_chunks])
if lecture_chunks:
    cid = lecture_chunks[0]["id"]
    r = httpx.post(f"{BASE}/api/techniques/extract-from-chunk/{cid}", timeout=180)
    print("extract:", r.status_code)
    print(r.json())
