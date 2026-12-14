"""
VivaBuddy Core Examiner Engine
Powered by Nebius Token Factory (OpenAI-compatible open-model inference).
Tracks live model ID, exact response time, token usage, and persistent shareable scorecards.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

NEBIUS_BASE_URL = os.getenv("NEBIUS_BASE_URL", "https://api.tokenfactory.nebius.com/v1/")
NEBIUS_MODEL = os.getenv("NEBIUS_MODEL", "thinkingmachines/Inkling-2-Small")
DB_PATH = Path(os.getenv("VIVABUDDY_DB", "vivabuddy.db"))

PERSONA_PROMPTS = {
    "strict": (
        "You are a strict university external viva examiner. Be sharp, concise, and skeptical. "
        "Catch vague buzzwords or hand-wavy answers immediately and probe deeper with pointed cross-questions."
    ),
    "mentor": (
        "You are a warm, encouraging university TA running a mock viva. "
        "Point out gaps gently, ask clarifying follow-ups, and help the student build confidence."
    ),
    "interviewer": (
        "You are a senior technical interviewer grilling a candidate on fundamentals, trade-offs, "
        "edge cases, and system design decisions behind their notes or project."
    ),
}


@dataclass
class LLMResult:
    text: str
    model_id: str
    latency_sec: float
    prompt_tokens: int
    completion_tokens: int


def get_nebius_client() -> OpenAI:
    api_key = os.getenv("NEBIUS_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "NEBIUS_API_KEY is missing. Add it to your .env file (never commit .env to GitHub)."
        )
    return OpenAI(api_key=api_key, base_url=NEBIUS_BASE_URL)


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                user_key TEXT NOT NULL,
                channel TEXT NOT NULL,
                persona TEXT NOT NULL,
                notes TEXT NOT NULL,
                turn_count INTEGER NOT NULL DEFAULT 0,
                max_turns INTEGER NOT NULL DEFAULT 5,
                history_json TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'active',
                scorecard_id TEXT,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS scorecards (
                scorecard_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                topic_title TEXT NOT NULL,
                persona TEXT NOT NULL,
                readiness_score INTEGER NOT NULL,
                verdict_badge TEXT NOT NULL,
                scorecard_json TEXT NOT NULL,
                model_id TEXT NOT NULL,
                latency_sec REAL NOT NULL,
                created_at REAL NOT NULL
            )
            """
        )
        conn.commit()


def call_nebius(
    messages: List[Dict[str, str]],
    max_tokens: int = 900,
    temperature: float = 0.5,
    json_mode: bool = False,
) -> LLMResult:
    """Call Nebius Token Factory open model and measure exact response time."""
    client = get_nebius_client()
    kwargs: Dict[str, Any] = {
        "model": NEBIUS_MODEL,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    t0 = time.perf_counter()
    resp = client.chat.completions.create(**kwargs)
    latency_sec = round(time.perf_counter() - t0, 2)

    content = (resp.choices[0].message.content or "").strip()
    usage = getattr(resp, "usage", None)
    prompt_tokens = getattr(usage, "prompt_tokens", 0) or 0
    completion_tokens = getattr(usage, "completion_tokens", 0) or 0
    returned_model = getattr(resp, "model", None) or NEBIUS_MODEL

    return LLMResult(
        text=content,
        model_id=returned_model,
        latency_sec=latency_sec,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
    )


def _extract_json(raw: str) -> Dict[str, Any]:
    raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def start_viva_session(
    notes: str,
    persona: str = "strict",
    user_key: str = "web-anon",
    channel: str = "web",
    max_turns: int = 5,
) -> Dict[str, Any]:
    init_db()
    persona = persona.lower().strip()
    if persona not in PERSONA_PROMPTS:
        persona = "strict"

    session_id = uuid.uuid4().hex[:10]
    cleaned_notes = notes.strip()[:8000]

    system_msg = (
        f"{PERSONA_PROMPTS[persona]} "
        "You are conducting a 5-question oral viva exam based strictly on the student's notes or project description. "
        "Keep every question concise (2-3 sentences max) so it feels like a real fast-paced viva."
    )
    user_msg = (
        f"Student's notes / topic / project README:\n\"\"\"\n{cleaned_notes}\n\"\"\"\n\n"
        "Start Question 1 of 5. Ask one focused, conceptual opening question that tests real understanding "
        "(not a trivial definition). Output ONLY the examiner's message starting with 'Q1/5:'."
    )

    llm = call_nebius(
        messages=[
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg},
        ],
        max_tokens=350,
    )

    history = [{"role": "examiner", "content": llm.text, "turn": 1, "bluff_detected": False}]
    now = time.time()

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO sessions (
                session_id, user_key, channel, persona, notes,
                turn_count, max_turns, history_json, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)
            """,
            (
                session_id,
                user_key,
                channel,
                persona,
                cleaned_notes,
                1,
                max_turns,
                json.dumps(history),
                now,
                now,
            ),
        )
        conn.commit()

    return {
        "session_id": session_id,
        "persona": persona,
        "turn": 1,
        "max_turns": max_turns,
        "examiner_message": llm.text,
        "bluff_detected": False,
        "model_id": llm.model_id,
        "latency_sec": llm.latency_sec,
        "tokens": llm.prompt_tokens + llm.completion_tokens,
    }


def _load_session(session_id: str) -> Optional[Dict[str, Any]]:
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
        if not row:
            return None
        data = dict(row)
        data["history"] = json.loads(data["history_json"])
        return data


def get_active_session_for_user(user_key: str) -> Optional[Dict[str, Any]]:
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            """
            SELECT * FROM sessions
            WHERE user_key = ? AND status = 'active'
            ORDER BY updated_at DESC LIMIT 1
            """,
            (user_key,),
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        data["history"] = json.loads(data["history_json"])
        return data


def submit_viva_answer(session_id: str, student_answer: str, force_finish: bool = False) -> Dict[str, Any]:
    session = _load_session(session_id)
    if not session:
        raise ValueError("Session not found. Start a new viva first.")

    history: List[Dict[str, Any]] = session["history"]
    history.append({"role": "student", "content": student_answer.strip(), "turn": session["turn_count"]})

    next_turn = session["turn_count"] + 1
    if force_finish or session["turn_count"] >= session["max_turns"]:
        return _finalize_scorecard(session, history)

    transcript = "\n".join(
        f"{'Examiner' if h['role'] == 'examiner' else 'Student'}: {h['content']}" for h in history
    )

    system_msg = (
        f"{PERSONA_PROMPTS[session['persona']]} "
        "Evaluate the student's latest answer for bluffing, vagueness, or shallow buzzwords. "
        "Return valid JSON ONLY with keys: "
        '{"bluff_detected": bool, "bluff_reason": str, "micro_feedback": str, "next_question": str}. '
        f"Make sure next_question starts with 'Q{next_turn}/{session['max_turns']}:' and stays under 3 sentences. "
        "If bluff_detected is true, cross-question the exact weak claim they just made."
    )
    user_msg = (
        f"Source notes/project:\n\"\"\"\n{session['notes'][:4000]}\n\"\"\"\n\n"
        f"Viva transcript so far:\n{transcript}\n\n"
        "Respond with JSON only."
    )

    llm = call_nebius(
        messages=[
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg},
        ],
        max_tokens=500,
        json_mode=True,
    )

    try:
        parsed = _extract_json(llm.text)
        bluff_detected = bool(parsed.get("bluff_detected", False))
        bluff_reason = str(parsed.get("bluff_reason", "")).strip()
        micro_feedback = str(parsed.get("micro_feedback", "")).strip()
        next_question = str(parsed.get("next_question", "")).strip() or f"Q{next_turn}/{session['max_turns']}: Explain the core mechanism behind your last point."
    except Exception:
        bluff_detected = False
        bluff_reason = ""
        micro_feedback = ""
        next_question = llm.text

    examiner_reply = f"{micro_feedback}\n\n{next_question}".strip() if micro_feedback else next_question

    history.append(
        {
            "role": "examiner",
            "content": examiner_reply,
            "turn": next_turn,
            "bluff_detected": bluff_detected,
            "bluff_reason": bluff_reason,
        }
    )

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            UPDATE sessions
            SET turn_count = ?, history_json = ?, updated_at = ?
            WHERE session_id = ?
            """,
            (next_turn, json.dumps(history), time.time(), session_id),
        )
        conn.commit()

    return {
        "session_id": session_id,
        "completed": False,
        "turn": next_turn,
        "max_turns": session["max_turns"],
        "bluff_detected": bluff_detected,
        "bluff_reason": bluff_reason,
        "examiner_message": examiner_reply,
        "model_id": llm.model_id,
        "latency_sec": llm.latency_sec,
        "tokens": llm.prompt_tokens + llm.completion_tokens,
    }


def _finalize_scorecard(session: Dict[str, Any], history: List[Dict[str, Any]]) -> Dict[str, Any]:
    transcript = "\n".join(
        f"{'Examiner' if h['role'] == 'examiner' else 'Student'}: {h['content']}" for h in history
    )

    system_msg = (
        "You are an expert university viva evaluator. Generate a strict, accurate viva scorecard as valid JSON ONLY:\n"
        "{\n"
        '  "topic_title": "Short 3-6 word topic title",\n'
        '  "readiness_score": 0-100 integer,\n'
        '  "verdict_badge": "Short punchy badge e.g. Ready for External / Barely Survived / Needs Deep Revision",\n'
        '  "summary": "2-sentence honest evaluation",\n'
        '  "biggest_bluff": {"quote": "exact weak/vague line from student or None detected", "why_it_failed": "1-sentence explanation"},\n'
        '  "topic_breakdown": [{"topic": "subtopic", "score": 0-100, "status": "Strong|Shaky|Weak"}],\n'
        '  "weak_topics": ["weak topic 1", "weak topic 2", "weak topic 3"],\n'
        '  "examiner_traps": [{"question": "trap question", "model_answer": "crisp 2-line ideal answer"}]\n'
        "}\n"
        "Provide exactly 5 items in examiner_traps and 3-5 items in topic_breakdown."
    )

    user_msg = (
        f"Source notes/project:\n\"\"\"\n{session['notes'][:4000]}\n\"\"\"\n\n"
        f"Complete viva transcript:\n{transcript}\n\n"
        "Return JSON only."
    )

    llm = call_nebius(
        messages=[
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg},
        ],
        max_tokens=1200,
        json_mode=True,
    )

    try:
        card = _extract_json(llm.text)
    except Exception:
        card = {
            "topic_title": "Mock Viva Evaluation",
            "readiness_score": 65,
            "verdict_badge": "Needs Revision",
            "summary": llm.text[:300],
            "biggest_bluff": {"quote": "N/A", "why_it_failed": "Could not parse structured quote."},
            "topic_breakdown": [{"topic": "Core Concepts", "score": 65, "status": "Shaky"}],
            "weak_topics": ["Core fundamentals", "Edge cases", "Justification of trade-offs"],
            "examiner_traps": [
                {
                    "question": "Explain the core mechanism step by step without buzzwords.",
                    "model_answer": "State the input, exact transformation, and failure mode clearly.",
                }
            ],
        }

    scorecard_id = uuid.uuid4().hex[:8]
    readiness_score = int(max(0, min(100, int(card.get("readiness_score", 60)))))
    topic_title = str(card.get("topic_title", "VivaBuddy Scorecard")).strip()
    verdict_badge = str(card.get("verdict_badge", "Evaluated")).strip()
    now = time.time()

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO scorecards (
                scorecard_id, session_id, topic_title, persona,
                readiness_score, verdict_badge, scorecard_json,
                model_id, latency_sec, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                scorecard_id,
                session["session_id"],
                topic_title,
                session["persona"],
                readiness_score,
                verdict_badge,
                json.dumps(card),
                llm.model_id,
                llm.latency_sec,
                now,
            ),
        )
        conn.execute(
            """
            UPDATE sessions
            SET history_json = ?, status = 'completed', scorecard_id = ?, updated_at = ?
            WHERE session_id = ?
            """,
            (json.dumps(history), scorecard_id, now, session["session_id"]),
        )
        conn.commit()

    return {
        "session_id": session["session_id"],
        "completed": True,
        "scorecard_id": scorecard_id,
        "scorecard": card,
        "model_id": llm.model_id,
        "latency_sec": llm.latency_sec,
        "tokens": llm.prompt_tokens + llm.completion_tokens,
    }


def get_scorecard(scorecard_id: str) -> Optional[Dict[str, Any]]:
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM scorecards WHERE scorecard_id = ?", (scorecard_id,)
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        data["scorecard"] = json.loads(data["scorecard_json"])
        return data


def get_stats() -> Dict[str, Any]:
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        total_sessions = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
        unique_users = conn.execute("SELECT COUNT(DISTINCT user_key) FROM sessions").fetchone()[0]
        completed_vivas = conn.execute("SELECT COUNT(*) FROM scorecards").fetchone()[0]
        avg_latency = conn.execute("SELECT AVG(latency_sec) FROM scorecards").fetchone()[0]
    return {
        "total_sessions": total_sessions,
        "unique_users": unique_users,
        "completed_vivas": completed_vivas,
        "avg_scorecard_latency_sec": round(avg_latency, 2) if avg_latency else None,
        "active_nebius_model": NEBIUS_MODEL,
        "nebius_base_url": NEBIUS_BASE_URL,
    }
