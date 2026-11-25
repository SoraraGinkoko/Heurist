from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Document(Base):
    """原始资料（PDF / 讲义 / 题目 / 笔记）。"""

    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    # problems / with_solutions / lecture / notes / mixed
    doc_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    file_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # 渲染出的原页 PNG 数量（用于资料页对照）
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # 最近一次提取出的题目（含查重关联 linked_problem_id），答案册直接读它，无需先入库
    problems_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    chunks: Mapped[list["DocumentChunk"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentChunk.order_index",
    )


class DocumentChunk(Base):
    """资料块：支持父子关系、位置、多标签分类。"""

    __tablename__ = "document_chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("document_chunks.id", ondelete="CASCADE"), nullable=True
    )
    page_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    bbox: Mapped[str | None] = mapped_column(String(100), nullable=True)  # PDF 坐标，预留
    heading: Mapped[str | None] = mapped_column(String(300), nullable=True)
    content: Mapped[str] = mapped_column(Text)
    # 主类型：problem / solution / lecture_method / definition / theorem / formula / common_form / other
    primary_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # 多标签：可以是 lecture_method + formula 等组合
    tags: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    document: Mapped["Document"] = relationship(back_populates="chunks")
    parent: Mapped["DocumentChunk | None"] = relationship(
        back_populates="children", remote_side="DocumentChunk.id"
    )
    children: Mapped[list["DocumentChunk"]] = relationship(
        back_populates="parent", cascade="all, delete-orphan", order_by="DocumentChunk.order_index"
    )
