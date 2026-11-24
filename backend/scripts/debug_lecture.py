import asyncio
import sys

sys.path.insert(0, ".")

from sqlalchemy import select

from app.db import SessionLocal
from app.models import DocumentChunk, Technique
from app.services.lecture_extract import extract_from_chunk


async def main():
    async with SessionLocal() as db:
        chunk = await db.get(DocumentChunk, 51)
        existing = list((await db.scalars(select(Technique))).all())
        print("chunk:", chunk.id, chunk.primary_type, repr(chunk.heading))
        print("content len:", len(chunk.content))
        print("content:", chunk.content[:300])
        print("existing:", [(t.id, t.name) for t in existing[:10]])
        res = await extract_from_chunk(chunk, existing)
        print("result type:", type(res), "len:", len(res))
        for r in res:
            print("  ", r)


asyncio.run(main())
