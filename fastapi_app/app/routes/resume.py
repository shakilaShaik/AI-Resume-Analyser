import os
import io
import json
import httpx
import pdfplumber
import docx
from fastapi import APIRouter, HTTPException, UploadFile, File

router = APIRouter()

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "tinyllama")

MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


def extract_pdf_text(file_bytes: bytes) -> str:
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        pages = [page.extract_text() or "" for page in pdf.pages]
    return "\n".join(pages).strip()


def extract_docx_text(file_bytes: bytes) -> str:
    doc = docx.Document(io.BytesIO(file_bytes))
    paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
    return "\n".join(paragraphs).strip()


def build_prompt(resume_text: str) -> str:
    # Truncate to 3000 chars — small models have limited context
    truncated = resume_text[:3000]
    return f"""You are an expert ATS resume reviewer and career coach.

Analyze the resume below and return ONLY a valid JSON object. No explanation, no markdown, just raw JSON.

RESUME:
{truncated}

Return this exact JSON structure:
{{
  "ats_score": <integer 0 to 100>,
  "experience_level": "<Junior or Mid-level or Senior>",
  "summary": "<2 sentence professional summary of the candidate>",
  "skills_found": ["<skill1>", "<skill2>", "<skill3>"],
  "skills_missing": ["<skill1>", "<skill2>"],
  "strengths": ["<strength1>", "<strength2>", "<strength3>"],
  "improvements": ["<improvement1>", "<improvement2>", "<improvement3>"],
  "job_suggestions": ["<job_title1>", "<job_title2>", "<job_title3>"]
}}"""


def parse_response(raw: str) -> dict:
    # Find JSON block in the model response
    try:
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start != -1 and end > start:
            return json.loads(raw[start:end])
    except Exception:
        pass

    # Fallback if model doesn't return valid JSON
    return {
        "ats_score": 50,
        "experience_level": "Unknown",
        "summary": "Resume was received but could not be fully parsed. Try a clearer resume format.",
        "skills_found": [],
        "skills_missing": [],
        "strengths": ["Resume successfully uploaded"],
        "improvements": [
            "Use standard section headings like Experience, Skills, Education",
            "Avoid tables and columns — ATS systems struggle with them",
            "Use plain text format for best results"
        ],
        "job_suggestions": []
    }


@router.post("/analyze")
async def analyze_resume(file: UploadFile = File(...)):
    # Validate file extension
    filename = file.filename or ""
    if not (filename.lower().endswith(".pdf") or filename.lower().endswith(".docx")):
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX files are accepted"
        )

    file_bytes = await file.read()

    # Validate file size
    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File too large. Maximum size is 5 MB"
        )

    # Extract text based on file type
    if filename.lower().endswith(".pdf"):
        resume_text = extract_pdf_text(file_bytes)
    else:
        resume_text = extract_docx_text(file_bytes)

    if len(resume_text) < 50:
        raise HTTPException(
            status_code=422,
            detail="Could not extract readable text. File may be a scanned image or empty."
        )

    # Build prompt and call Ollama
    prompt = build_prompt(resume_text)

    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.1,   # Low temp = more focused, consistent output
            "num_predict": 1000   # Max tokens in response
        }
    }

    try:
        async with httpx.AsyncClient(timeout=180.0) as client:
            response = await client.post(
                f"{OLLAMA_BASE_URL}/api/generate",
                json=payload
            )
            response.raise_for_status()

        raw_response = response.json().get("response", "")
        analysis = parse_response(raw_response)

        return {
            "filename": filename,
            "characters_extracted": len(resume_text),
            "model_used": OLLAMA_MODEL,
            "analysis": analysis
        }

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="AI model took too long. The model may still be loading. Wait 30 seconds and try again."
        )
    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail="Cannot reach Ollama. Make sure the ollama container is running."
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
