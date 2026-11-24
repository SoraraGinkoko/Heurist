import json
import urllib.request

for pid in [13, 18, 25, 19, 28]:
    try:
        r = urllib.request.urlopen(f"http://127.0.0.1:8000/api/problems/{pid}", timeout=10)
        p = json.loads(r.read())
    except Exception as e:  # noqa: BLE001
        print(pid, "err", e)
        continue
    print(f"=== #{pid} (p{p.get('page_number')}) ===")
    print("题干:", p["content"])
    for s in p["solutions"]:
        print("解法:", s["content"])
    print()
