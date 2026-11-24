from sqlalchemy import Column, ForeignKey, Table

from app.models.base import Base

# 题目 ↔ 知识点
problem_knowledge_points = Table(
    "problem_knowledge_points",
    Base.metadata,
    Column("problem_id", ForeignKey("problems.id", ondelete="CASCADE"), primary_key=True),
    Column(
        "knowledge_point_id",
        ForeignKey("knowledge_points.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

# 题目 ↔ 题型
problem_question_types = Table(
    "problem_question_types",
    Base.metadata,
    Column("problem_id", ForeignKey("problems.id", ondelete="CASCADE"), primary_key=True),
    Column(
        "question_type_id",
        ForeignKey("question_types.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

# 题目 ↔ 技巧（题目用到的技巧）
problem_techniques = Table(
    "problem_techniques",
    Base.metadata,
    Column("problem_id", ForeignKey("problems.id", ondelete="CASCADE"), primary_key=True),
    Column(
        "technique_id",
        ForeignKey("techniques.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

# 技巧 ↔ 题型（技巧可用于哪些题型）
technique_question_types = Table(
    "technique_question_types",
    Base.metadata,
    Column(
        "technique_id",
        ForeignKey("techniques.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "question_type_id",
        ForeignKey("question_types.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

# 技巧 ↔ 知识点（技巧关联哪些知识点）
technique_knowledge_points = Table(
    "technique_knowledge_points",
    Base.metadata,
    Column(
        "technique_id",
        ForeignKey("techniques.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "knowledge_point_id",
        ForeignKey("knowledge_points.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)
