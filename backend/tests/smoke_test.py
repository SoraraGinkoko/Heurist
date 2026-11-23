r"""后端 CRUD 冒烟测试（stdlib urllib，无第三方依赖）。

运行：.venv\Scripts\python.exe tests\smoke_test.py
"""
import json
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000/api"


def req(method, path, data=None):
    url = BASE + path
    body = json.dumps(data).encode("utf-8") if data is not None else None
    r = urllib.request.Request(
        url, data=body, method=method, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def main():
    failures = []

    # 1. 创建
    payload = {
        "content": "求极限 $\\lim_{x\\to 0}\\frac{\\sin x}{x}$。",
        "subject_id": 1,
        "chapter_id": 1,
        "difficulty": 2,
        "source_name": "冒烟测试",
        "answer": "$1$",
        "analysis": "重要极限",
        "review_status": "confirmed",
        "knowledge_point_ids": [2, 4],
        "question_type_ids": [1],
        "technique_ids": [1],
        "solutions": [
            {
                "kind": "recommended",
                "title": "等价无穷小",
                "content": "因为 $\\sin x \\sim x$，故原式 $=1$。",
                "is_verified": True,
                "sort_order": 0,
            }
        ],
    }
    code, created = req("POST", "/problems", payload)
    print("1 create:", code, "id =", created.get("id") if created else None)
    if code != 201 or not created.get("id"):
        failures.append(f"create failed: {code} {created}")
        print(json.dumps(created, ensure_ascii=False))
        return 1
    pid = created["id"]

    # 2. 列表
    code, listed = req("GET", "/problems?page=1&page_size=10")
    print("2 list total:", listed.get("total"))
    if listed.get("total", 0) < 1:
        failures.append("list total < 1")

    # 3. 详情（校验关联加载）
    code, got = req("GET", f"/problems/{pid}")
    print(
        "3 get: kps =", len(got.get("knowledge_points", [])),
        "qts =", len(got.get("question_types", [])),
        "techs =", len(got.get("techniques", [])),
        "solutions =", len(got.get("solutions", [])),
    )
    if len(got.get("solutions", [])) != 1:
        failures.append("solution count != 1")

    # 4. 筛选：按知识点
    code, filt = req("GET", "/problems?knowledge_point_id=4")
    ids = [p["id"] for p in filt["items"]]
    print("4 filter by kp=4 ->", ids)
    if pid not in ids:
        failures.append("filter by knowledge_point failed")

    # 5. 更新
    code, updated = req("PUT", f"/problems/{pid}", {"difficulty": 4, "is_favorite": True})
    print("5 update: difficulty =", updated.get("difficulty"), "favorite =", updated.get("is_favorite"))
    if updated.get("difficulty") != 4:
        failures.append("update difficulty failed")

    # 6. 搜索
    code, searched = req("GET", "/problems?q=%5Clim")
    print("6 search '\\lim' total:", searched.get("total"))
    if searched.get("total", 0) < 1:
        failures.append("search failed")

    # 7. 删除
    code, _ = req("DELETE", f"/problems/{pid}")
    print("7 delete:", code)
    if code != 204:
        failures.append(f"delete failed: {code}")

    # 8. 删除后列表
    code, after = req("GET", "/problems?page=1&page_size=10")
    print("8 after delete total:", after.get("total"))

    if failures:
        print("\nFAIL:", failures)
        return 1
    print("\nALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
