"""端到端测试 /api/import/analyze：上传 PDF → 页面截图 + 结构化题目。

用法：.venv\\Scripts\\python.exe scripts\\test_analyze.py
"""
import httpx

BASE = "http://127.0.0.1:8000"
PDF = "../试题1【函数与极限】答案.pdf"

with open(PDF, "rb") as f:
    files = {"file": ("试题1.pdf", f, "application/pdf")}
    r = httpx.post(f"{BASE}/api/import/analyze", files=files, timeout=900)

print("status:", r.status_code)
if r.status_code != 200:
    print(r.text)
    raise SystemExit(1)

result = r.json()
print("pages:", result["pages"], "problems:", len(result["problems"]), "upload_id:", result["upload_id"])
print("errors:", result["errors"])

img_url = f"{BASE}/static/uploads/{result['upload_id']}/p001.png"
try:
    r2 = httpx.get(img_url, timeout=15)
    print("page1 image:", r2.status_code, len(r2.content), "bytes")
except Exception as e:  # noqa: BLE001
    print("page image FAIL:", e)

with open("../data/analyze_test.json", "w", encoding="utf-8") as f:
    f.write(r.text)
print("saved -> ../data/analyze_test.json")
