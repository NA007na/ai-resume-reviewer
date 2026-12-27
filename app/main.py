"""Web API and page."""
import logging
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from groq import GroqError, RateLimitError

from .pdf import PdfError, extract_text
from .reviewer import Reviewer, ReviewError
from .schemas import ReviewResult

load_dotenv()
log = logging.getLogger("resume_reviewer")

MAX_BYTES = 5 * 1024 * 1024
MAX_JOB_CHARS = 15_000
PAGE = Path(__file__).parent / "static" / "index.html"

app = FastAPI(title="AI Resume Reviewer")


@lru_cache
def _reviewer() -> Reviewer:
    return Reviewer()


def get_reviewer() -> Reviewer:
    try:
        return _reviewer()
    except GroqError as exc:
        raise HTTPException(503, "The server has no GROQ_API_KEY set.") from exc


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(PAGE)


@app.post("/api/review")
def review(
    resume: UploadFile = File(...),
    job_description: str = Form("", max_length=MAX_JOB_CHARS),
    reviewer: Reviewer = Depends(get_reviewer),
) -> ReviewResult:
    data = resume.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "The PDF is larger than 5 MB.")
    try:
        text = extract_text(data)
    except PdfError as exc:
        raise HTTPException(422, str(exc)) from exc
    try:
        return reviewer.review(text, job_description.strip())
    except RateLimitError as exc:
        raise HTTPException(429, "The AI service is busy. Try again in a minute.") from exc
    except (GroqError, ReviewError) as exc:
        log.warning("Review failed: %s", type(exc).__name__)
        raise HTTPException(502, "The AI service could not review this resume.") from exc
