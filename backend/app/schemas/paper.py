"""组卷相关 schema。"""
from pydantic import BaseModel


class PaperCreate(BaseModel):
    title: str
    problem_ids: list[int] = []


class PaperRename(BaseModel):
    title: str


class PaperAddItems(BaseModel):
    problem_ids: list[int] = []


class PaperCheck(BaseModel):
    wrong_problem_ids: list[int] = []
