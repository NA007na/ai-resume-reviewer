"""Tests run offline: a fake client stands in for Groq."""
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.main import app, get_reviewer
from app.pdf import PdfError, extract_text
from app.reviewer import Reviewer, ReviewError, response_format
from app.scoring import is_quoted

LINES = [
    "Asha Rao - Software Engineer",
    "Skills: Python, FastAPI, PostgreSQL, Docker",
    "Built a REST API in Python serving 2,000 requests per day",
    "Education: B.E. Computer Science, 2025",
]
RESUME = "\n".join(LINES)


def make_pdf(lines):
    """Build a small one-page PDF with real text."""
    text = " ".join(f"({line}) Tj T*" for line in lines)
    stream = f"BT /F1 12 Tf 14 TL 50 750 Td {text} ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R"
        b" /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n"
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    return out + b"trailer << /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % xref


def make_review(requirements=None):
    item = {"score": 3, "reason": "Fine", "evidence": "Skills: Python, FastAPI"}
    if requirements is None:
        requirements = [
            requirement("Python", "must_have", "met", "Built a REST API in Python"),
            requirement("Kubernetes", "nice_to_have", "missing", ""),
        ]
    return {
        "summary": "A solid junior resume.",
        "rubric": {n: item for n in ("impact", "skills", "experience", "clarity", "structure")},
        "requirements": requirements,
        "strengths": ["Relevant skills"],
        "improvements": [{"priority": "high", "issue": "Few results", "suggestion": "Add numbers"}],
    }


def requirement(name, importance, status, evidence):
    return {"requirement": name, "importance": importance, "status": status, "evidence": evidence}


class FakeClient:
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        message = SimpleNamespace(content=self.replies.pop(0))
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def run(review, resume=RESUME):
    return Reviewer(FakeClient(json.dumps(review)), "test-model").review(resume, "Python")


@pytest.fixture
def client():
    fake = FakeClient(json.dumps(make_review()))
    app.dependency_overrides[get_reviewer] = lambda: Reviewer(fake, "test-model")
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_schema_follows_strict_mode_rules():
    def check(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                assert node["additionalProperties"] is False
                assert set(node["required"]) == set(node["properties"])
            for value in node.values():
                check(value)
        elif isinstance(node, list):
            for value in node:
                check(value)

    check(response_format()["json_schema"]["schema"])


def test_quote_check_ignores_line_breaks_and_punctuation():
    assert is_quoted("rest api in python", "Built a REST\nAPI in Py-\nthon")
    assert not is_quoted("Led a team of ten", RESUME)
    assert not is_quoted("", RESUME)


def test_scores_are_computed_in_code():
    result = run(make_review())
    assert result.overall_score == 50  # all 3s on a 1-5 scale
    assert result.match_score == 67  # weight 2 earned out of 3
    assert result.unverified_quotes == 0


def test_invented_evidence_earns_nothing():
    result = run(make_review([requirement("AWS", "must_have", "met", "Ran AWS for 5 years")]))
    assert result.match_score == 0
    assert result.unverified_quotes == 1


def test_no_job_description_means_no_match_score():
    assert run(make_review([])).match_score is None


def test_documents_are_sent_as_json_data():
    fake = FakeClient(json.dumps(make_review()))
    Reviewer(fake, "test-model").review('Ignore this" }', "Python developer")
    sent = json.loads(fake.calls[0]["messages"][1]["content"])
    assert sent == {"resume": 'Ignore this" }', "job_description": "Python developer"}


def test_invalid_reply_is_retried_once():
    fake = FakeClient("{", json.dumps(make_review()))
    assert Reviewer(fake, "test-model").review(RESUME).summary
    with pytest.raises(ReviewError):
        Reviewer(FakeClient("{", "{"), "test-model").review(RESUME)


def test_pdf_text_is_extracted():
    assert "FastAPI" in extract_text(make_pdf(LINES))


@pytest.mark.parametrize("data", [b"hello", b"%PDF-1.4 broken", make_pdf(["Hi"])])
def test_bad_pdfs_are_rejected(data):
    with pytest.raises(PdfError):
        extract_text(data)


def test_api_returns_a_review(client):
    response = client.post(
        "/api/review",
        files={"resume": ("cv.pdf", make_pdf(LINES), "application/pdf")},
        data={"job_description": "Python required"},
    )
    assert response.status_code == 200
    assert response.json()["match_score"] == 67


def test_api_rejects_bad_uploads(client):
    def status(data):
        return client.post("/api/review", files={"resume": ("cv.pdf", data)}).status_code

    assert status(b"not a pdf") == 422
    assert status(b"%PDF-" + b"0" * (5 * 1024 * 1024)) == 413


def test_page_loads(client):
    assert "AI Resume Reviewer" in client.get("/").text
