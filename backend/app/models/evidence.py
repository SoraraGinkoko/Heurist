from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TechniqueEvidence(Base):
    """策略证据（统一表）：题目 / 讲义 / 笔记 / 其他。

    三个维度分离：
    - 来源权威性：evidence_type
    - 案例支持度：weight 仅用于派生「证据强度」展示，不影响审核状态
    - 审核状态：review_status 独立
    """

    __tablename__ = "technique_evidence"

    id: Mapped[int] = mapped_column(primary_key=True)
    technique_id: Mapped[int] = mapped_column(
        ForeignKey("techniques.id", ondelete="CASCADE"), index=True
    )
    # problem / lecture / note / other
    evidence_type: Mapped[str] = mapped_column(String(20), default="problem")
    question_id: Mapped[int | None] = mapped_column(
        ForeignKey("problems.id", ondelete="CASCADE"), nullable=True
    )
    chunk_id: Mapped[int | None] = mapped_column(
        ForeignKey("document_chunks.id", ondelete="CASCADE"), nullable=True
    )
    weight: Mapped[float] = mapped_column(Float, default=1.0)
    # supporting / counter
    evidence_role: Mapped[str] = mapped_column(String(20), default="supporting")
    review_status: Mapped[str] = mapped_column(String(20), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
