import json
import sys

sys.path.insert(0, ".")

from app.services.import_pipeline import merge_cross_page  # noqa: E402

data = json.load(open("../data/import_result.json", encoding="utf-8"))
results = data["results"]

before = sum(len(r["problems"]) for r in results)
merge_cross_page(results)
after = sum(len(r["problems"]) for r in results)
print(f"before={before} after={after}")
for r in results:
    print(f"  page {r['page']}: {len(r['problems'])}")
