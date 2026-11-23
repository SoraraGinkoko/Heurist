"""幂等种子脚本：python -m app.seed.run

- 科目/章节/知识点：科目为空时才写入
- 题型：题型表为空时才写入
- 技巧：技巧表为空时才写入
"""
import asyncio

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import Chapter, KnowledgePoint, QuestionType, Subject, Technique
from app.seed.data import QUESTION_TYPES, SUBJECTS, TECHNIQUES


async def seed() -> None:
    async with SessionLocal() as session:
        # 1. 科目 / 章节 / 知识点
        subject_count = (await session.scalar(select(func.count()).select_from(Subject))) or 0
        if subject_count == 0:
            for s in SUBJECTS:
                subject = Subject(name=s["name"], sort_order=s["sort_order"])
                session.add(subject)
                await session.flush()
                for ci, ch in enumerate(s["chapters"]):
                    chapter = Chapter(
                        subject_id=subject.id, name=ch["name"], sort_order=ci + 1
                    )
                    session.add(chapter)
                    await session.flush()
                    for ki, kp_name in enumerate(ch["knowledge_points"]):
                        session.add(
                            KnowledgePoint(
                                chapter_id=chapter.id,
                                parent_id=None,
                                name=kp_name,
                                sort_order=ki + 1,
                            )
                        )
            print(f"已写入 {len(SUBJECTS)} 个科目及其章节/知识点")

        # 2. 题型树
        qt_count = (await session.scalar(select(func.count()).select_from(QuestionType))) or 0
        if qt_count == 0:
            for qi, qt in enumerate(QUESTION_TYPES):
                parent = QuestionType(name=qt["name"], parent_id=None, sort_order=qi + 1)
                session.add(parent)
                await session.flush()
                for ci, child_name in enumerate(qt["children"]):
                    session.add(
                        QuestionType(
                            name=child_name, parent_id=parent.id, sort_order=ci + 1
                        )
                    )
            print(f"已写入 {len(QUESTION_TYPES)} 个题型")

        # 3. 技巧
        tech_count = (await session.scalar(select(func.count()).select_from(Technique))) or 0
        if tech_count == 0:
            for t in TECHNIQUES:
                session.add(Technique(**t))
            print(f"已写入 {len(TECHNIQUES)} 个示例技巧")

        await session.commit()
    print("种子数据写入完成")


if __name__ == "__main__":
    asyncio.run(seed())
