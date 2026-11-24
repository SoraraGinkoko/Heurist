import sys

sys.path.insert(0, ".")

from app.services.chunking import build_chunks  # noqa: E402

md = open("tmp-mineru/mineru-out-uz2n9l93/original.md", encoding="utf-8").read()
chunks = build_chunks(md)
print("chunks:", len(chunks))
for c in chunks:
    head = (c["heading"] or "")[:24]
    body = c["content"][:50].replace("\n", " ")
    print(
        f'{c["order_index"]:3d} {c["primary_type"]:14s} '
        f'{str(c["tags"]):34s} parent={c["parent_index"]} | {head} | {body}'
    )
