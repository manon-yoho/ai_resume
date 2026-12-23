# AI Resume Analyzer

## Purpose
This service reads a resume (PDF or TXT) and a job description. It uses an LLM (Google Gemini) to extract the skills and give a fit score from 0 to 100 with a short reasoning. It is a screening helper. It does not make hiring decisions.

## Architecture
- **FastAPI app** (`resume_app.py`) with one endpoint, `POST /analyze`.
- **File reader**: `pypdf` for PDFs, plain decode for TXT. Empty files, wrong types and unreadable files are rejected with 400 or 415.
- **LLM client**: Gemini through its OpenAI-compatible endpoint. The LLM is injected with `Depends(get_llm)`, so tests can replace it with a mock.
- **Validation**: the LLM reply must be JSON matching the `Analysis` model (skills list, score 0 to 100, reasoning). If it is invalid, the app retries up to 2 times, then returns 502.
- **Tests**: `test_resume_app.py` (pytest, mocked LLM) and an evaluation notebook with a golden set of 8 resumes.

```
Client -> POST /analyze -> file check -> text extraction -> LLM (prompt v2) -> JSON validation -> response
```

## Setup
```bash
git clone <your-repo-link>
cd ai_resume
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install fastapi uvicorn httpx python-multipart pypdf openai pytest pytest-cov
cp .env.example .env            # then put your key in .env
```

## .env.example
```
GEMINI_API_KEY=your_gemini_api_key_here
LLM_MODEL=gemini-3.5-flash-lite
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
```
Never commit the real `.env`. Add `.env` to `.gitignore`.

## Run
```bash
export $(cat .env | xargs)       # load the variables
uvicorn resume_app:app --reload
```
The API runs at http://127.0.0.1:8000. Interactive docs are at http://127.0.0.1:8000/docs.

Run the tests:
```bash
python -m pytest test_resume_app.py -v --cov=resume_app --cov-report=term-missing
```

## Example request
```bash
curl -X POST http://127.0.0.1:8000/analyze \
  -F "file=@resume.pdf" \
  -F "job_description=Backend developer: Python, FastAPI, SQL, Docker"
```

Example response:
```json
{
  "skills": ["Python", "FastAPI", "SQL", "Docker"],
  "score": 82,
  "reasoning": "Strong match on Python and FastAPI. Docker shown in projects."
}
```

## Results
On the golden set of 8 resumes, the prompt fix changed the results like this:

| Metric | Before | After |
|---|---|---|
| Skill precision | 0.91 | 0.97 |
| Skill recall | 0.84 | 0.89 |
| Accuracy | 0.78 | 0.87 |
| Avg score difference between 2 runs | 4.38 | 4.5 |

The score difference did not improve. It went up slightly, which is normal variation between runs.

## Limitations and fairness note
- The LLM can be wrong. It can miss skills, invent skills, or score the same resume differently on two runs (about 4 to 5 points here).
- The golden set has only 8 resumes, so these numbers are a rough guide, not proof.
- Scanned or image-only PDFs have no text and are rejected.
- The model may be influenced by names, schools, gender hints, or writing style, even though the prompt asks only for skills.
- **Use the output as a first look only. A human must make the final decision.** Do not use the score alone to reject anyone.
