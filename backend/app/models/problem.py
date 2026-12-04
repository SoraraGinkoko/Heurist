from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.associations import (
    problem_knowledge_points,
    problem_question_types,
    problem_techniques,
)


class Problem(Base):
    __tablename__ = "problems"

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int | None] = mapped_column(
        ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True
    )
    chapter_id: Mapped[int | None] = mapped_column(
        ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True
    )
    content: Mapped[str] = mapped_column(Text)
    difficulty: Mapped[int] = mapped_column(Integer, default=3)
    source_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    pdf_file: Mapped[str | None] = mapped_column(String(255), nullable=True)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # 卷内顺序（导入时按审核区顺序写入，答案册按它排序）
    seq: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # 原卷题号（用于解析册按题号匹配）
    number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # 练习统计：做过几次（核对提交）/ 错过几次
    done_count: Mapped[int] = mapped_column(Integer, default=0)
    wrong_count: Mapped[int] = mapped_column(Integer, default=0)
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    analysis: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_status: Mapped[str] = mapped_column(String(20), default="draft")
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 是否做过策略分析（含"分析后 0 条候选"也算已分析）
    strategy_analyzed: Mapped[bool] = mapped_column(Boolean, default=False)
    strategy_analyzed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # 答案/解析来源：source=资料原文，human=人工录入/确认，ai=本系统生成（不可用于策略分析）
    solution_source: Mapped[str | None] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    subject: Mapped["Subject | None"] = relationship()  # noqa: F821
    chapter: Mapped["Chapter | None"] = relationship()  # noqa: F821
    solutions: Mapped[list["Solution"]] = relationship(
        back_populates="problem",
        cascade="all, delete-orphan",
        order_by="Solution.sort_order",
    )
    knowledge_points: Mapped[list["KnowledgePoint"]] = relationship(  # noqa: F821
        secondary=problem_knowledge_points
    )
    question_types: Mapped[list["QuestionType"]] = relationship(  # noqa: F821
        secondary=problem_question_types
    )
    techniques: Mapped[list["Technique"]] = relationship(  # noqa: F821
        secondary=problem_techniques, back_populates="problems"
    )


class Solution(Base):
    __tablename__ = "solutions"

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(20), default="recommended")  # recommended | alternative
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    content: Mapped[str] = mapped_column(Text)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    problem: Mapped["Problem"] = relationship(back_populates="solutions")

class ProblemSource(Base):
    """题目与来源（试卷）的归属：一道题可以出现在多份试卷里，题号/序号各自独立。"""

    __tablename__ = "problem_sources"
    __table_args__ = (UniqueConstraint("problem_id", "source_name", name="uq_problem_source"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(
        ForeignKey("problems.id", ondelete="CASCADE"), nullable=False
    )
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    seq: Mapped[int | None] = mapped_column(Integer, nullable=True)