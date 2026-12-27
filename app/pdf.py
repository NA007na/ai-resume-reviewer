"""PDF text extraction."""
from io import BytesIO

from pypdf import PdfReader

MAX_PAGES = 10
MIN_CHARS = 100


class PdfError(Exception):
    """The PDF can't be reviewed. The message is safe to show to the user."""


def extract_text(data: bytes) -> str:
    if not data.startswith(b"%PDF-"):
        raise PdfError("That file is not a PDF.")
    try:
        reader = PdfReader(BytesIO(data))
        pages = len(reader.pages)
        if pages > MAX_PAGES:
            raise PdfError(f"The PDF has {pages} pages. The limit is {MAX_PAGES}.")
        text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    except PdfError:
        raise
    except Exception as exc:  # pypdf raises many types on damaged or locked files
        raise PdfError("The PDF could not be read. It may be damaged or locked.") from exc
    if len(text) < MIN_CHARS:
        raise PdfError("Almost no text was found. Scanned resumes are not supported.")
    return text
