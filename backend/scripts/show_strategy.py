import json
import sqlite3

c = sqlite3.connect("mathpilot.db")
rows = c.execute(
    "select id, name, category, recognition_features, applicability_conditions, "
    "core_strategy, steps, pitfalls, review_status from techniques order by id"
).fetchall()
data = []
for r in rows:
    data.append(
        {
            "id": r[0],
            "name": r[1],
            "category": r[2],
            "recognition_features": r[3],
            "applicability_conditions": r[4],
            "core_strategy": r[5],
            "steps": r[6],
            "pitfalls": r[7],
            "review_status": r[8],
        }
    )
data.append({"problem_links": c.execute("select problem_id, technique_id from problem_techniques").fetchall()})
open("../data/strategy_check.json", "w", encoding="utf-8").write(json.dumps(data, ensure_ascii=False, indent=2))
print("written -> ../data/strategy_check.json")
