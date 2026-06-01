from fastapi import FastAPI
from routes.ai import router as ai_router

app = FastAPI(
    title="Local AI Backend",
    description="FastAPI + Ollama Local LLM System",
    version="1.0.0"
)

app.include_router(ai_router, prefix="/ai", tags=["AI"])

@app.get("/health")
def health_check():
    return {"status": "ok", "message": "FastAPI is running"}
