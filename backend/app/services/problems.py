from fastapi import HTTPException
from sqlalchemy import and_, func, not_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased, selectinload

from app.models import (
    Chapter,
    KnowledgePoint,
    Problem,
    ProblemSource,
    QuestionType,
    WrongProblem,
    Solution,
    Subject,
    Technique,
)
from app.models.associations import problem_knowledge_points, problem_question_types
from app.schemas.problem import ProblemCreate, ProblemUpdate

_LOAD_OPTS = (
    selectinload(Problem.solutions),
    selectinload(Problem.knowledge_points),
    selectinload(Problem.question_types),
    selectinload(Problem.techniques),
    selectinload(Problem.subject),
    selectinload(Problem.chapter),
)

# 可作为策略材料：有解法（解析或 solutions）且不是 AI 生成
_ELIGIBLE = and_(
    or_(
        and_(Problem.analysis.isnot(None), Problem.analysis != ""),
        select(Solution.id).where(Solution.problem_id == Problem.id).exists(),
    ),
    or_(Problem.solution_source.is_(None), Problem.solution_source != "ai"),
)


async def _load_by_ids(session: AsyncSession, model, ids: list[int], label: str):
    if not ids:
        return []
    objs = list((await session.scalars(select(model).where(model.id.in_(ids)))).all())
    found = {o.id for o in objs}
    missing = set(ids) - found
    if missing:
        raise HTTPException(status_code=404, detail=f"{label}不存在: {sorted(missing)}")
    return objs


async def _validate_fk(session: AsyncSession, subject_id: int | None, chapter_id: int | None) -> None:
    if subject_id is not None:
        if await session.get(Subject, subject_id) is None:
            raise HTTPException(status_code=404, detail=f"科目不存在: {subject_id}")
    if chapter_id is not None:
        if await session.get(Chapter, chapter_id) is None:
            raise HTTPException(status_code=404, detail=f"章节不存在: {chapter_id}")


async def list_problems(
    session: AsyncSession,
    *,
    page: int = 1,
    page_size: int = 20,
    q: str | None = None,
    source_name: str | None = None,
    subject_id: int | None = None,
    chapter_id: int | None = None,
    knowledge_point_id: int | None = None,
    question_type_id: int | None = None,
    difficulty: int | None = None,
    review_status: str | None = None,
    is_favorite: bool | None = None,
    strategy_analyzed: bool | None = None,
    has_answer: bool | None = None,
    wrong: bool | None = None,
    strategy_status: str | None = None,
    sort: str | None = None,
):
    conds = []
    if q:
        like = f"%{q}%"
        conds.append(
            or_(
                Problem.content.ilike(like),
                Problem.source_name.ilike(like),
                Problem.note.ilike(like),
                Problem.answer.ilike(like),
            )
        )
    if source_name is not None:
        sub = select(ProblemSource.problem_id).where(ProblemSource.source_name == source_name)
        conds.append(or_(Problem.source_name == source_name, Problem.id.in_(sub)))
    if subject_id is not None:
        conds.append(Problem.subject_id == subject_id)
    if chapter_id is not None:
        conds.append(Problem.chapter_id == chapter_id)
    if difficulty is not None:
        conds.append(Problem.difficulty == difficulty)
    if review_status:
        conds.append(Problem.review_status == review_status)
    if is_favorite is not None:
        conds.append(Problem.is_favorite == is_favorite)
    if strategy_analyzed is not None:
        conds.append(Problem.strategy_analyzed == strategy_analyzed)
    if strategy_status == "analyzed":
        conds.append(Problem.strategy_analyzed.is_(True))
    elif strategy_status == "not_analyzed":
        conds.append(and_(Problem.strategy_analyzed.is_(False), _ELIGIBLE))
    elif strategy_status == "ineligible":
        conds.append(not_(_ELIGIBLE))
    if has_answer is not None:
        has = and_(Problem.answer.isnot(None), Problem.answer != "")
        conds.append(has if has_answer else or_(Problem.answer.is_(None), Problem.answer == ""))
    if wrong is not None:
        wsub = select(WrongProblem.problem_id)
        conds.append(Problem.id.in_(wsub) if wrong else Problem.id.notin_(wsub))
    if knowledge_point_id is not None:
        sub = select(problem_knowledge_points.c.problem_id).where(
            problem_knowledge_points.c.knowledge_point_id == knowledge_point_id
        )
        conds.append(Problem.id.in_(sub))
    if question_type_id is not None:
        sub = select(problem_question_types.c.problem_id).where(
            problem_question_types.c.question_type_id == question_type_id
        )
        conds.append(Problem.id.in_(sub))

    total = (await session.scalar(select(func.count()).select_from(Problem).where(*conds))) or 0
    offset = (page - 1) * page_size
    order = (Problem.updated_at.desc(), Problem.id.desc())
    ps = aliased(ProblemSource)
    if sort == "wrong_desc":
        order = (Problem.wrong_count.desc(), Problem.id.desc())
    elif sort == "done_desc":
        order = (Problem.done_count.desc(), Problem.id.desc())
    elif sort == "seq_asc":
        if source_name is not None:
            # 按「在这份试卷里的序号」排（problem_sources.seq），不是题目自己的 seq
            order = (ps.seq.is_(None), ps.seq.asc(), Problem.id.asc())
        else:
            order = (Problem.seq.is_(None), Problem.seq.asc(), Problem.id.asc())
    stmt = select(Problem).where(*conds).options(*_LOAD_OPTS)
    if source_name is not None and sort == "seq_asc":
        stmt = stmt.outerjoin(
            ps, and_(ps.problem_id == Problem.id, ps.source_name == source_name)
        )
    stmt = stmt.order_by(*order).offset(offset).limit(page_size)
    items = list((await session.scalars(stmt)).all())
    return total, items


async def get_problem(session: AsyncSession, problem_id: int) -> Problem | None:
    stmt = select(Problem).where(Problem.id == problem_id).options(*_LOAD_OPTS)
    return await session.scalar(stmt)


async def create_problem(session: AsyncSession, data: ProblemCreate) -> Problem:
    await _validate_fk(session, data.subject_id, data.chapter_id)
    payload = data.model_dump(
        exclude={"knowledge_point_ids", "question_type_ids", "technique_ids", "solutions"}
    )
    if not payload.get("solution_source"):
        payload["solution_source"] = "human"
    problem = Problem(**payload)

    # 在 add 之前给 transient 对象设置多对多关系，避免异步懒加载（MissingGreenlet）
    problem.knowledge_points = await _load_by_ids(
        session, KnowledgePoint, data.knowledge_point_ids, "知识点"
    )
    problem.question_types = await _load_by_ids(
        session, QuestionType, data.question_type_ids, "题型"
    )
    problem.techniques = await _load_by_ids(session, Technique, data.technique_ids, "技巧")

    session.add(problem)
    await session.flush()  # 写入 problem 并获取 id，同时落关联表

    for s in data.solutions:
        session.add(Solution(problem_id=problem.id, **s.model_dump()))

    await session.commit()
    return await get_problem(session, problem.id)


async def update_problem(session: AsyncSession, problem: Problem, data: ProblemUpdate) -> Problem:
    if data.subject_id is not None or data.chapter_id is not None:
        await _validate_fk(session, data.subject_id, data.chapter_id)

    payload = data.model_dump(
        exclude_unset=True,
        exclude={"knowledge_point_ids", "question_type_ids", "technique_ids", "solutions"},
    )
    for k, v in payload.items():
        setattr(problem, k, v)

    if data.knowledge_point_ids is not None:
        problem.knowledge_points = await _load_by_ids(
            session, KnowledgePoint, data.knowledge_point_ids, "知识点"
        )
    if data.question_type_ids is not None:
        problem.question_types = await _load_by_ids(
            session, QuestionType, data.question_type_ids, "题型"
        )
    if data.technique_ids is not None:
        problem.techniques = await _load_by_ids(session, Technique, data.technique_ids, "技巧")
    if data.solutions is not None:
        problem.solutions.clear()
        for s in data.solutions:
            problem.solutions.append(Solution(**s.model_dump()))

    await session.commit()
    return await get_problem(session, problem.id)


async def delete_problem(session: AsyncSession, problem: Problem) -> None:
    await session.delete(problem)
    await session.commit()
