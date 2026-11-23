"""把 data/import_result.json 通过 /api/import/commit 入库（演示用）。

用法：.venv\\Scripts\\python.exe scripts\\commit_result.py
"""
import json
import urllib.request

data = json.load(open("../data/import_result.json", encoding="utf-8"))

problems = []
for page in data["results"]:
    for p in page["problems"]:
        p["source_page"] = page["page"]
        problems.append(p)

payload = {
    "source_name": "试题1【函数与极限】答案",
    "pdf_file": "试题1【函数与极限】答案.pdf",
    "problems": problems,
}

req = urllib.request.Request(
    "http://127.0.0.1:8000/api/import/commit",
    data=json.dumps(payload).encode("utf-8"),
    method="POST",
    headers={"Content-Type": "application/json"},
)
with urllib.request.urlopen(req, timeout=120) as r:
    print(r.status, r.read().decode("utf-8"))
