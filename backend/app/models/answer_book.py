from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class AnswerBook(Base):
    """一份答案册（按文档存档，便于回看/勾错题）。"""

    __tablename__ = "answer_books"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    paper_id: Mapped[int | None] = mapped_column(
        ForeignKey("papers.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    items: Mapped[list["AnswerBookItem"]] = relationship(
        back_populates="book", cascade="all, delete-orphan", order_by="AnswerBookItem.seq"
    )


class AnswerBookItem(Base):
    __tablename__ = "answer_book_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("answer_books.id", ondelete="CASCADE"))
    seq: Mapped[int] = mapped_column(Integer)
    problem_id: Mapped[int | None] = mapped_column(
        ForeignKey("problems.id", ondelete="SET NULL"), nullable=True
    )
    content: Mapped[str | None] = mapped_column(Text, nullable=True)  # 题干快照（自包含，防题库删除后丢失）
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    analysis: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str | None] = mapped_column(String(20), nullable=True)

    book: Mapped[AnswerBook] = relationship(back_populates="items")
