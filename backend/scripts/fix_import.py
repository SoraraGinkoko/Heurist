"""修复已导入的数据：删除旧的跨页重复题，用合并后的结果重新入库。

用法：.venv\\Scripts\\python.exe scripts\\fix_import.py
"""
import json
import sys
import urllib.request

sys.path.insert(0, ".")

from app.services.import_pipeline import flatten, merge_cross_page  # noqa: E402

BASE = "http://127.0.0.1:8000/api"
SOURCE = "试题1【函数与极限】答案"


def req(method, path, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    r = urllib.request.Request(
        BASE + path, data=data, method=method, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(r, timeout=120) as resp:
        raw = resp.read()
        return json.loads(raw) if raw else None


allp = req("GET", "/problems?page=1&page_size=100")
old = [p for p in allp["items"] if p.get("source_name") == SOURCE]
for p in old:
    req("DELETE", f"/problems/{p['id']}")
print("deleted", len(old))

data = json.load(open("../data/import_result.json", encoding="utf-8"))
merge_cross_page(data["results"])
problems = flatten(data)
print("problems after merge:", len(problems))

res = req("POST", "/import/commit", {
    "source_name": SOURCE,
    "pdf_file": "试题1【函数与极限】答案.pdf",
    "problems": problems,
})
print("committed", res)
