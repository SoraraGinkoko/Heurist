"""练习卷（组卷结果）：可存档、可增删题，按核对提交累计「做过几次」。"""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Paper(Base):
    __tablename__ = "papers"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    # 做过几次（只有「核对提交」才 +1，生成/重印不计）
    done_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    items: Mapped[list["PaperItem"]] = relationship(
        back_populates="paper",
        cascade="all, delete-orphan",
        order_by="PaperItem.seq",
    )


class PaperItem(Base):
    __tablename__ = "paper_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    paper_id: Mapped[int] = mapped_column(ForeignKey("papers.id", ondelete="CASCADE"))
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"))
    seq: Mapped[int] = mapped_column(Integer)

    paper: Mapped[Paper] = relationship(back_populates="items")
    # selectin 预加载，避免异步懒加载
    problem: Mapped["Problem"] = relationship(lazy="selectin")  # noqa: F821
