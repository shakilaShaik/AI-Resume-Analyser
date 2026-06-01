import os
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "tinyllama")


class PromptRequest(BaseModel):
    prompt: str


@router.get("/status")
def ollama_status():
    return {
        "ollama_url": OLLAMA_BASE_URL,
        "model": OLLAMA_MODEL
    }


@router.post("/prompt")
def ask_ai(request: PromptRequest):
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": request.prompt,
        "stream": False
    }

    try:
        response = httpx.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json=payload,
            timeout=120.0
        )
        response.raise_for_status()
        data = response.json()
        return {
            "model": OLLAMA_MODEL,
            "prompt": request.prompt,
            "response": data["response"]
        }

    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Ollama took too long to respond")
    except httpx.ConnectError:
        raise HTTPException(status_code=503, detail="Cannot connect to Ollama container")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
