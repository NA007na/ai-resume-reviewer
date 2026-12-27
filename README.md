# AI Resume Reviewer

An LLM application that reviews PDF resumes. You upload a resume on a web page, and an n8n workflow extracts the text, sends it to Llama 3.3 70B on Groq and returns the feedback.

![n8n workflow](workflow.jpg)

## How it works

1. The web page sends the PDF and job role to an n8n webhook.
2. n8n extracts the text from the PDF.
3. The text goes to `llama-3.3-70b-versatile` through the Groq API, with a recruiter and ATS reviewer system prompt and a temperature of 0.3.
4. The webhook returns the review as JSON.
5. The page looks for a score, strengths, weaknesses, improvements and an ATS score in the reply, and displays them.

## Files

| File | Purpose |
|---|---|
| `AI Resume review agent.json` | The n8n workflow, ready to import |
| `resume-review.html` | The upload page and results view |
| `workflow.jpg` | Screenshot of the workflow |

## Set it up

You need an n8n instance and a Groq API key.

1. Import `AI Resume review agent.json` into n8n.
2. In the **HTTP Request** node, replace `YOUR_GROQ_API_KEY` with your key. Don't commit the key or export it with the workflow.
3. Activate the workflow and copy its production webhook URL.
4. In `resume-review.html`, replace the URL in the `fetch` call with yours.
5. Open `resume-review.html` in a browser and upload a PDF.

## Known limits and next steps

- The job role is collected but not yet included in the prompt.
- The prompt doesn't specify an output format, so the page can miss sections. The next step is structured JSON output.
- There is no evaluation set yet to measure how consistent the reviews are.
