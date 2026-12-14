"""
VivaBuddy FastAPI Web App + REST API + Shareable Scorecard Server
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from engine import (
    get_scorecard,
    get_stats,
    init_db,
    start_viva_session,
    submit_viva_answer,
)

load_dotenv()
init_db()

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="VivaBuddy — Autonomous AI Viva Examiner",
    description="Adaptive voice-and-text AI examiner powered by Fetch.ai ASI:One and Nebius Token Factory.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class StartRequest(BaseModel):
    notes: str = Field(..., min_length=10, max_length=8000)
    persona: str = Field(default="strict")
    user_key: Optional[str] = Field(default=None)


class AnswerRequest(BaseModel):
    session_id: str
    answer: str = Field(..., min_length=1, max_length=4000)
    force_finish: bool = False


@app.get("/", response_class=HTMLResponse)
def serve_home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/scorecard/{scorecard_id}", response_class=HTMLResponse)
def serve_scorecard_page(scorecard_id: str):
    data = get_scorecard(scorecard_id)
    if not data:
        raise HTTPException(status_code=404, detail="Scorecard not found")
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", **get_stats()}


@app.get("/api/stats")
def api_stats():
    return get_stats()


@app.post("/api/viva/start")
def api_start_viva(req: StartRequest):
    try:
        return start_viva_session(
            notes=req.notes,
            persona=req.persona,
            user_key=req.user_key or "web-student",
            channel="web",
            max_turns=5,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/viva/answer")
def api_answer_viva(req: AnswerRequest):
    try:
        return submit_viva_answer(
            session_id=req.session_id,
            student_answer=req.answer,
            force_finish=req.force_finish,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/scorecard/{scorecard_id}")
def api_get_scorecard(scorecard_id: str):
    data = get_scorecard(scorecard_id)
    if not data:
        raise HTTPException(status_code=404, detail="Scorecard not found")
    return data


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("server:app", host="0.0.0.0", port=port, reload=True)
