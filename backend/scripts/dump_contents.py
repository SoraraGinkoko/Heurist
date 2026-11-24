import json
import urllib.request

r = urllib.request.urlopen("http://127.0.0.1:8000/api/problems?page=1&page_size=100", timeout=30)
data = json.loads(r.read())

out = []
for p in data["items"]:
    c = p["content"]
    if "\\sqrt" in c or "^" in c:
        out.append(f"#{p['id']} (p{p.get('page_number')}): {c}")

open("../data/contents_check.txt", "w", encoding="utf-8").write("\n\n".join(out))
print("problems:", len(data["items"]), "with sqrt/^:", len(out))
