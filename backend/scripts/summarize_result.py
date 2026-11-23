import json

data = json.load(open("../data/import_result.json", encoding="utf-8"))
for page in data["results"]:
    print(f"=== page {page['page']} ({len(page['problems'])} problems) ===")
    for i, p in enumerate(page["problems"]):
        content = (p.get("content") or "")[:70].replace("\n", " ")
        ans = "Y" if p.get("answer") else "-"
        sol = "S" if p.get("solutions") else "-"
        print(f"  [{i}] {ans}{sol} | {content}")
