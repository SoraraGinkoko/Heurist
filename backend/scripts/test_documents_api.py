import time

import httpx

BASE = "http://127.0.0.1:8000"
md = open("tmp-mineru/mineru-out-uz2n9l93/original.md", encoding="utf-8").read()

r = httpx.post(
    f"{BASE}/api/documents",
    json={
        "title": "测试讲义（函数与极限）",
        "markdown": md,
        "doc_type": "problems",
        "source_name": "试题1.md",
    },
    timeout=120,
)
print("create:", r.status_code, r.json())
doc_id = r.json()["id"]

chunks = httpx.get(f"{BASE}/api/documents/{doc_id}/chunks", timeout=60).json()
print("chunks:", len(chunks))
parents = [c for c in chunks if c["parent_id"] is None]
children = [c for c in chunks if c["parent_id"] is not None]
print("sections:", len(parents), "children:", len(children))
for c in chunks[:6]:
    print(f'  #{c["id"]} pid={c["parent_id"]} {c["primary_type"]} {c["tags"]} | {(c["heading"] or "")[:20]}')
