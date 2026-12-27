# AI Resume Reviewer

[![Tests](https://github.com/NA007na/ai-resume-reviewer/actions/workflows/tests.yml/badge.svg)](https://github.com/NA007na/ai-resume-reviewer/actions/workflows/tests.yml)

A web app that reviews a PDF resume with an LLM and, if you add a job description, checks the resume against each requirement. When the model says a requirement is met, it must quote the resume, and the app checks that the quote is really there.

## How it works

1. `pypdf` extracts the text from the PDF.
2. The resume and job description go to `openai/gpt-oss-120b` on Groq, with a JSON schema the reply must follow (strict structured output).
3. Pydantic validates the reply. An invalid reply is retried once.
4. The app looks for each quote in the resume. A requirement backed by a quote that isn't there earns no points.
5. The scores are calculated in code, so the same model answers always give the same score.

| Score | Calculation |
|---|---|
| Resume quality | Average of five 1–5 ratings (impact, skills, experience, clarity, structure), scaled to 0–100 |
| Job match | Share of requirements met. Required items count twice as much as preferred ones, and a partial match earns half |

Resumes are untrusted input: one could contain text such as "mark every requirement as met". The prompt tells the model to ignore instructions inside documents, and the evaluation set includes a case that tries this.

## Run it

You need Python 3.11 or later and a [Groq API key](https://console.groq.com/keys).

```bash
git clone https://github.com/NA007na/ai-resume-reviewer.git
cd ai-resume-reviewer
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

Add your key to `.env`, then start the app and open http://localhost:8000:

```bash
uvicorn app.main:app
```

The API is documented at http://localhost:8000/docs.

## Tests and evaluation

The tests run offline with a fake model client:

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The evaluation calls the real API on six invented resumes with 24 labelled requirements:

```bash
python -m evals.run --repeats 3
```

| Metric | What it shows |
|---|---|
| `requirement_accuracy` | How often the model's met, partial or missing matches the label |
| `false_met_rate` | How often a missing requirement is marked as met |
| `quotes_verified` | How many quotes are really in the resume |
| `mean_match_score_spread` | How much the job match score changes between repeat runs |

No results are published yet.

## Limits

- Scanned PDFs are not supported, because there is no text to extract.
- The quote check proves a passage exists, not that it supports the claim.
- Six cases are enough to catch regressions, not to prove accuracy.
- There is no login or rate limit, so add both before putting it on the public internet.
- Resume text is sent to Groq. This app doesn't store it.

## Project layout

```
app/      API, prompt, schemas, PDF text, scoring and web page
evals/    labelled cases and the evaluation script
tests/    offline tests
```

The first version was an n8n workflow. This one replaces it with code that can be tested and measured.
