import re

text = open("../data/mineru_parse.log", encoding="utf-8", errors="ignore").read()
text = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", text)
lines = [l for l in text.splitlines() if l.strip()]
for i, l in enumerate(lines):
    if "WinError" in l or "Traceback" in l or "Permission" in l or "拒绝" in l:
        for j in range(max(0, i - 6), min(len(lines), i + 3)):
            print(lines[j])
        print("---")
