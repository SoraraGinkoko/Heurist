from datetime import datetime

from sqlalchemy import DateTime, Float, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.associations import technique_knowledge_points, technique_question_types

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
    """

    __tablename__ = "techniques"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str | None] = mapped_column(String(50), nullable=True)
    core_principle: Mapped[str | None] = mapped_column(Text, nullable=True)
    recognition_features: Mapped[str | None] = mapped_column(Text, nullable=True)
    applicability_conditions: Mapped[str | None] = mapped_column(Text, nullable=True)
    non_applicability: Mapped[str | None] = mapped_column(Text, nullable=True)
    core_strategy: Mapped[str | None] = mapped_column(Text, nullable=True)
    steps: Mapped[str | None] = mapped_column(Text, nullable=True)
    supporting_cases: Mapped[str | None] = mapped_column(Text, nullable=True)
    counterexamples: Mapped[str | None] = mapped_column(Text, nullable=True)
    common_misuse: Mapped[str | None] = mapped_column(Text, nullable=True)
    limitations: Mapped[str | None] = mapped_column(Text, nullable=True)
    pitfalls: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_status: Mapped[str] = mapped_column(String(20), default="pending_review")
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    verification_records: Mapped[str | None] = mapped_column(Text, nullable=True)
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
