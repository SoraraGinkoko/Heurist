import time

import httpx

BASE = "http://127.0.0.1:8000"
PDF = "data/uploads/dcc93d1727cd468fa16cae165cfdc1d2/original.pdf"

with open(PDF, "rb") as f:
    r = httpx.post(
        f"{BASE}/api/import/analyze-async",
        files={"file": ("test2.pdf", f, "application/pdf")},
        timeout=180,
    )
print("start:", r.status_code)
start = r.json()
task_id = start["task_id"]
print("task_id:", task_id, "pages:", start.get("pages"))

last = None
while True:
    time.sleep(2)
    data = httpx.get(f"{BASE}/api/import/progress/{task_id}", timeout=30).json()
    line = f"{data['status']:8s} {data['progress']:3d}%  {data['stage']}"
    if line != last:
        print(line)
        last = line
    if data["status"] in ("done", "error"):
        print("problems:", len(data.get("problems") or []))
        if data.get("error"):
            print("error:", data["error"])
        break
