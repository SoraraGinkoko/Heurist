from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.associations import (
    problem_techniques,
    technique_knowledge_points,
    technique_question_types,
)

# 策略审核状态
REVIEW_STATUSES = (
    "pending_review",       # 待审核
    "pending_verification", # 待验证
    "verified",             # 已验证
    "approved",             # 已批准
    "rejected",             # 已拒绝
)


class Technique(Base):
    """解题策略（技巧）库。

    名称沿用 techniques 表（历史原因），UI 上统称「解题策略」。
    字段保持精简：只保留真正会填、会有用的核心字段。
    """

    __tablename__ = "techniques"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # 抽象层级：general（通用）/ specific（特定）/ single_question（单题技巧）
    level: Mapped[str] = mapped_column(String(20), default="specific")
    recognition_features: Mapped[str | None] = mapped_column(Text, nullable=True)
    applicability_conditions: Mapped[str | None] = mapped_column(Text, nullable=True)
    core_strategy: Mapped[str | None] = mapped_column(Text, nullable=True)
    steps: Mapped[str | None] = mapped_column(Text, nullable=True)
    pitfalls: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_status: Mapped[str] = mapped_column(String(20), default="pending_review")
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    question_types: Mapped[list["QuestionType"]] = relationship(  # noqa: F821
        secondary=technique_question_types
    )
    knowledge_points: Mapped[list["KnowledgePoint"]] = relationship(  # noqa: F821
        secondary=technique_knowledge_points
    )
    # 支持案例：使用该策略的题目（来源/证据链）
    problems: Mapped[list["Problem"]] = relationship(  # noqa: F821
        secondary=problem_techniques, back_populates="techniques"
    )
    # 统一证据（题目 / 讲义 / 笔记）
    evidences: Mapped[list["TechniqueEvidence"]] = relationship(  # noqa: F821
        cascade="all, delete-orphan"
    )
