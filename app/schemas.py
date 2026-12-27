"""Data models. The LLM fills in ModelReview; the app adds checks and scores."""
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Strict(BaseModel):
    # Groq's strict mode needs additionalProperties: false and no optional fields.
    model_config = ConfigDict(extra="forbid")


class RubricItem(Strict):
    score: Literal[1, 2, 3, 4, 5]
    reason: str
    evidence: str


class Rubric(Strict):
    impact: RubricItem
    skills: RubricItem
    experience: RubricItem
    clarity: RubricItem
    structure: RubricItem


class Requirement(Strict):
    requirement: str
    importance: Literal["must_have", "nice_to_have"]
    status: Literal["met", "partial", "missing"]
    evidence: str


class Improvement(Strict):
    priority: Literal["high", "medium", "low"]
    issue: str
    suggestion: str


class ModelReview(Strict):
    summary: str
    rubric: Rubric
    requirements: list[Requirement]
    strengths: list[str]
    improvements: list[Improvement]


class CheckedRequirement(Requirement):
    evidence_verified: bool


class ReviewResult(BaseModel):
    """What the API returns."""

    summary: str
    overall_score: int
    match_score: int | None
    rubric: Rubric
    requirements: list[CheckedRequirement]
    strengths: list[str]
    improvements: list[Improvement]
    unverified_quotes: int
    model: str
