import json
import sys
from collections import defaultdict

sys.path.insert(0, ".")

from app.services.import_pipeline import merge_cross_page  # noqa: E402

data = json.load(open("../data/analyze_test.json", encoding="utf-8"))
by_page = defaultdict(list)
for p in data["problems"]:
    by_page[p["source_page"]].append(p)
results = [{"page": pg, "problems": by_page[pg], "error": None} for pg in sorted(by_page)]

print("before:", sum(len(r["problems"]) for r in results))
merge_cross_page(results)
print("after:", sum(len(r["problems"]) for r in results))
print([(r["page"], len(r["problems"])) for r in results])
