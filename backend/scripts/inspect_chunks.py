import pymupdf
import pymupdf4llm

doc = pymupdf.open("..\\试题1【函数与极限】答案.pdf")
chunks = pymupdf4llm.to_markdown(doc, page_chunks=True)
print("chunks:", len(chunks))
for i, ch in enumerate(chunks[:3]):
    print(f"--- chunk {i} ---")
    print("keys:", list(ch.keys()))
    meta = ch.get("metadata")
    print("metadata:", meta)
    print("text head:", repr(ch.get("text", "")[:60]))
