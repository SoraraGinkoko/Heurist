import sys

sys.path.insert(0, ".")

from app.services.import_pipeline import split_markdown_questions  # noqa: E402

path = sys.argv[1] if len(sys.argv) > 1 else "tmp-mineru/mineru-out-dgny95wb/original.md"
md = open(path, encoding="utf-8").read()
qs = split_markdown_questions(md)
print("count:", len(qs))
for q in qs:
    print("  -", q.splitlines()[0][:70])
