import io, json, os
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field, ValidationError
from pypdf import PdfReader

PROMPT_V1 = """Extract the skills from the resume and score it from 0 to 100 against the job description.
Return JSON: {"skills": [string], "score": int, "reasoning": string}"""

class Analysis(BaseModel):
    skills: list[str]
    score: int = Field(ge=0, le=100)
    reasoning: str

def get_llm():
    """Returns a function (system, user) -> str. Tests replace this."""
    def call(system: str, user: str) -> str:
        from openai import OpenAI
        client = OpenAI(api_key=os.environ["GEMINI_API_KEY"],
                        base_url=os.getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"))
        r = client.chat.completions.create(
            model=os.getenv("LLM_MODEL", "gemini-3.8-flash"),
            temperature=0,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}])
        return r.choices[0].message.content or ""
    return call

def analyze_text(resume, job, llm, prompt=PROMPT_V1, retries=2) -> Analysis:
    user = f"JOB DESCRIPTION:\n{job}\n\nRESUME:\n{resume}"
    for _ in range(retries + 1):
        raw = llm(prompt, user).strip()
        # tolerate code fences or text around the JSON object
        raw = raw[raw.find("{"): raw.rfind("}") + 1]
        try:
            return Analysis.model_validate(json.loads(raw))
        except (json.JSONDecodeError, ValidationError):
            continue
    raise ValueError("LLM did not return valid JSON")

app = FastAPI()

@app.post("/analyze", response_model=Analysis)
async def analyze(file: UploadFile = File(...),
                  job_description: str = Form("Python backend developer"),
                  llm=Depends(get_llm)):
    name = (file.filename or "").lower()
    if not name.endswith((".pdf", ".txt")):
        raise HTTPException(415, "Only .pdf or .txt files are allowed")
    data = await file.read()
    if not data:
        raise HTTPException(400, "Empty file")
    try:
        if name.endswith(".pdf"):
            text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
        else:
            text = data.decode("utf-8")
    except Exception:
        raise HTTPException(400, "Could not read the file")
    if not text.strip():
        raise HTTPException(400, "No text found in file")
    try:
        return analyze_text(text, job_description, llm)
    except ValueError as e:
        raise HTTPException(502, str(e))
