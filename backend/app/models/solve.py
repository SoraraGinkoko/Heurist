from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class SolveRecord(Base):
    """一次 AI 解题的记录（含识别结果、用到的策略、解答）。"""

    __tablename__ = "solve_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int | None] = mapped_column(
        ForeignKey("problems.id", ondelete="SET NULL"), nullable=True
    )
    content: Mapped[str] = mapped_column(Text)
    parsed: Mapped[str | None] = mapped_column(Text, nullable=True)
    identified: Mapped[str | None] = mapped_column(Text, nullable=True)
    used_techniques: Mapped[list | None] = mapped_column(JSON, nullable=True)
    no_strategy: Mapped[bool] = mapped_column(Boolean, default=False)
    steps: Mapped[str | None] = mapped_column(Text, nullable=True)
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 自检：代入/边界/求导等验证答案是否合理
    self_check: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    model: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
