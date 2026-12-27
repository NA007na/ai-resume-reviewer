"""Evidence checks and scores, computed in code rather than by the LLM."""
import re
import unicodedata

from .schemas import CheckedRequirement, ModelReview, Requirement, ReviewResult, Rubric

IMPORTANCE_WEIGHT = {"must_have": 2, "nice_to_have": 1}
STATUS_CREDIT = {"met": 1.0, "partial": 0.5, "missing": 0.0}


def _normalise(text: str) -> str:
    """Keep letters and digits only, so PDF line breaks and punctuation don't matter."""
    text = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"[\W_]+", "", text)


def is_quoted(evidence: str, resume_text: str) -> bool:
    quote = _normalise(evidence)
    return len(quote) >= 2 and quote in _normalise(resume_text)


def overall_score(rubric: Rubric) -> int:
    """Average the five 1-5 scores and rescale to 0-100."""
    scores = [getattr(rubric, name).score for name in Rubric.model_fields]
    return round((sum(scores) / len(scores) - 1) / 4 * 100)


def check_requirement(item: Requirement, resume_text: str) -> CheckedRequirement:
    return CheckedRequirement(
        **item.model_dump(), evidence_verified=is_quoted(item.evidence, resume_text)
    )


def match_score(requirements: list[CheckedRequirement]) -> int | None:
    """Weighted share of requirements met. Claims without a real quote earn nothing."""
    if not requirements:
        return None
    total = sum(IMPORTANCE_WEIGHT[r.importance] for r in requirements)
    earned = sum(
        IMPORTANCE_WEIGHT[r.importance] * STATUS_CREDIT[r.status]
        for r in requirements
        if r.evidence_verified
    )
    return round(earned / total * 100)


def build_result(review: ModelReview, resume_text: str, model: str) -> ReviewResult:
    requirements = [check_requirement(r, resume_text) for r in review.requirements]
    rubric_quotes = [
        item.evidence
        for item in (getattr(review.rubric, name) for name in Rubric.model_fields)
        if item.evidence.strip()
    ]
    unverified = sum(not is_quoted(q, resume_text) for q in rubric_quotes)
    unverified += sum(r.status != "missing" and not r.evidence_verified for r in requirements)
    return ReviewResult(
        summary=review.summary,
        overall_score=overall_score(review.rubric),
        match_score=match_score(requirements),
        rubric=review.rubric,
        requirements=requirements,
        strengths=review.strengths,
        improvements=review.improvements,
        unverified_quotes=unverified,
        model=model,
    )
