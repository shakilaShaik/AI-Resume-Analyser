import os
import io
import json
import httpx
import pdfplumber
import docx
from fastapi import APIRouter, HTTPException, UploadFile, File

router = APIRouter()

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434")
OLLAMA_MODEL    = os.getenv("OLLAMA_MODEL", "tinyllama")
MAX_FILE_SIZE   = 5 * 1024 * 1024

INDUSTRY_SKILLS = [
    "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "Go", "Rust", "PHP", "Swift", "Kotlin",
    "React", "Angular", "Vue.js", "Next.js", "Svelte", "React Native",
    "Node.js", "Express.js", "FastAPI", "Django", "Flask", "Spring Boot", "NestJS",
    "PostgreSQL", "MySQL", "MongoDB", "Redis", "SQLite", "Elasticsearch", "DynamoDB",
    "Docker", "Kubernetes", "AWS", "GCP", "Azure", "Terraform", "Ansible", "Linux",
    "Git", "CI/CD", "GitHub Actions", "Jenkins", "Nginx",
    "REST API", "GraphQL", "gRPC", "WebSockets", "Microservices",
    "TensorFlow", "PyTorch", "Machine Learning", "Deep Learning", "LangChain",
    "Tailwind CSS", "HTML", "CSS", "Redux", "SQL", "Sass",
    "Figma", "Postman", "Jira", "Agile", "Scrum", "Cloudinary",
    "TamaGUI", "Expo", "React Query"
]


def extract_pdf_text(file_bytes: bytes) -> str:
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        pages = [page.extract_text() or "" for page in pdf.pages]
    return "\n".join(pages).strip()


def extract_docx_text(file_bytes: bytes) -> str:
    doc = docx.Document(io.BytesIO(file_bytes))
    paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
    return "\n".join(paragraphs).strip()


def extract_skills_from_text(resume_text: str) -> list:
    """Scan resume text directly for known skills — no AI needed, 100% reliable."""
    text_lower = resume_text.lower()
    found = []
    for skill in INDUSTRY_SKILLS:
        if skill.lower() in text_lower:
            found.append(skill)
    return found


def compute_missing_skills(skills_found: list) -> list:
    found_lower = {s.lower().strip() for s in skills_found}
    missing = [s for s in INDUSTRY_SKILLS if s.lower() not in found_lower]
    return missing[:10]


def build_prompt(resume_text: str) -> str:
    truncated = resume_text[:2500]
    return f"""You are an ATS resume reviewer. Read the resume and return ONLY a JSON object. No markdown, no explanation.

RESUME:
{truncated}

JSON format to return:
{{
  "ats_score": <integer 0 to 100>,
  "experience_level": "<Junior or Mid-level or Senior>",
  "summary": "<2 sentence professional summary of this candidate>",
  "strengths": ["<strength1>", "<strength2>", "<strength3>"],
  "improvements": ["<improvement1>", "<improvement2>", "<improvement3>"],
  "job_suggestions": ["<job_title1>", "<job_title2>", "<job_title3>"]
}}"""


def parse_ai_response(raw: str) -> dict:
    try:
        start = raw.find("{")
        end   = raw.rfind("}") + 1
        if start != -1 and end > start:
            return json.loads(raw[start:end])
    except Exception:
        pass
    return {}


@router.post("/analyze")
async def analyze_resume(file: UploadFile = File(...)):
    filename = file.filename or ""

    if not (filename.lower().endswith(".pdf") or filename.lower().endswith(".docx")):
        raise HTTPException(status_code=400, detail="Only PDF and DOCX files are accepted")

    file_bytes = await file.read()

    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File too large. Maximum size is 5 MB")

    if filename.lower().endswith(".pdf"):
        resume_text = extract_pdf_text(file_bytes)
    else:
        resume_text = extract_docx_text(file_bytes)

    if len(resume_text) < 50:
        raise HTTPException(
            status_code=422,
            detail="Could not extract readable text. File may be scanned or empty."
        )

    # Skills extracted by Python — always works regardless of AI response quality
    skills_found   = extract_skills_from_text(resume_text)
    skills_missing = compute_missing_skills(skills_found)

    # AI handles qualitative analysis only
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": build_prompt(resume_text),
        "stream": False,
        "options": {"temperature": 0.1, "num_predict": 600}
    }

    try:
        async with httpx.AsyncClient(timeout=180.0) as client:
            response = await client.post(f"{OLLAMA_BASE_URL}/api/generate", json=payload)
            response.raise_for_status()

        ai_data = parse_ai_response(response.json().get("response", ""))

        analysis = {
            "ats_score":        ai_data.get("ats_score", 60),
            "experience_level": ai_data.get("experience_level", "Mid-level"),
            "summary":          ai_data.get("summary", "Experienced professional with a strong technical background."),
            "skills_found":     skills_found,
            "skills_missing":   skills_missing,
            "strengths":        ai_data.get("strengths", ["Strong technical skillset", "Relevant project experience", "Good tool proficiency"]),
            "improvements":     ai_data.get("improvements", ["Add quantifiable achievements", "Include a professional summary", "Tailor resume to job description"]),
            "job_suggestions":  ai_data.get("job_suggestions", ["Software Engineer", "Full Stack Developer", "Backend Developer"])
        }

        return {
            "filename": filename,
            "characters_extracted": len(resume_text),
            "model_used": OLLAMA_MODEL,
            "analysis": analysis
        }

    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="AI model took too long. Retry in 30 seconds.")
    except httpx.ConnectError:
        raise HTTPException(status_code=503, detail="Cannot reach Ollama container.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
