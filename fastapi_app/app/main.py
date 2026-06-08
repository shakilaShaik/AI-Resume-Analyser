from fastapi import FastAPI
from routes.ai import router as ai_router
from routes.resume import router as resume_router

app = FastAPI(
    title="AI Resume Analyser API",
    description="Local AI-powered Resume Analysis using Ollama",
    version="1.0.0"
)

app.include_router(ai_router, prefix="/ai", tags=["AI"])
app.include_router(resume_router, prefix="/resume", tags=["Resume"])


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "AI Resume Analyser API"}
