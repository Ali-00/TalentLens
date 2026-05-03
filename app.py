import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

ROOT = Path(__file__).parent
PUBLIC_DIR = ROOT / "public"

app = FastAPI(title="TalentLens API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class GenerateQuizRequest(BaseModel):
    jobTitle: str
    experienceLevel: str


class AnswerRequest(BaseModel):
    quizId: str
    questionId: str
    selectedOption: str


class QuizOnlyRequest(BaseModel):
    quizId: str


class QuizQuestionRequest(BaseModel):
    quizId: str
    questionId: str


@dataclass
class SessionState:
    quiz_id: str
    job_title: str
    experience_level: str
    questions: List[dict]
    answers: Dict[str, str] = field(default_factory=dict)
    revealed: Set[str] = field(default_factory=set)
    completed: bool = False


SESSIONS: Dict[str, SessionState] = {}


def normalize_option(value: Optional[str]) -> str:
    if not value:
        return ""
    return value.strip().upper()


def sanitize_question(question: dict, index: int) -> dict:
    labels = ["A", "B", "C", "D"]
    options = []
    raw_options = question.get("options", [])
    for i in range(4):
        option_text = "Option not provided"
        if i < len(raw_options):
            option_text = str(raw_options[i].get("text", "")).strip() or option_text
        options.append({"label": labels[i], "text": option_text})

    return {
        "id": question.get("id", f"q-{index + 1}"),
        "prompt": str(question.get("prompt", "Question unavailable")).strip(),
        "options": options,
        "correctOption": normalize_option(question.get("correctOption")),
        "explanation": str(question.get("explanation", "No explanation available.")).strip(),
    }


def fallback_quiz(job_title: str, experience_level: str) -> List[dict]:
    bank = [
        {
            "prompt": "Which TensorFlow function allows a trained model to be optimized for production and mobile environments?",
            "options": [
                {"text": "tf.keras.models.save_model()"},
                {"text": "tf.saved_model.save()"},
                {"text": "tf.lite.TFLiteConverter.from_saved_model()"},
                {"text": "tf.function(jit_compile=True)"},
            ],
            "correctOption": "C",
            "explanation": "TFLiteConverter converts a SavedModel into a TensorFlow Lite model for production deployment.",
        },
        {
            "prompt": "Which function is used to display the structure of an object in R?",
            "options": [{"text": "summary()"}, {"text": "str()"}, {"text": "head()"}, {"text": "class()"}],
            "correctOption": "B",
            "explanation": "str() provides a compact view of object type, structure, and sample values.",
        },
        {
            "prompt": "In Python, which data type is immutable?",
            "options": [{"text": "list"}, {"text": "dict"}, {"text": "set"}, {"text": "tuple"}],
            "correctOption": "D",
            "explanation": "A tuple cannot be changed after creation, unlike list, dict, and set.",
        },
        {
            "prompt": "Which SQL clause is used to filter groups after aggregation?",
            "options": [{"text": "WHERE"}, {"text": "GROUP BY"}, {"text": "HAVING"}, {"text": "ORDER BY"}],
            "correctOption": "C",
            "explanation": "HAVING filters grouped data after aggregate functions are applied.",
        },
        {
            "prompt": "What does a load balancer do?",
            "options": [
                {"text": "Distributes traffic across servers"},
                {"text": "Encrypts database rows"},
                {"text": "Compiles source code"},
                {"text": "Stores logs permanently"},
            ],
            "correctOption": "A",
            "explanation": "A load balancer spreads incoming requests over multiple servers for reliability and performance.",
        },
    ]

    questions: List[dict] = []
    for i in range(20):
        base = bank[i % len(bank)]
        questions.append(
            {
                "id": f"q-{i + 1}",
                "prompt": f"[{job_title} - {experience_level}] {base['prompt']}",
                "options": base["options"],
                "correctOption": base["correctOption"],
                "explanation": base["explanation"],
            }
        )
    return questions


async def generate_with_ai(job_title: str, experience_level: str) -> List[dict]:
    if not OPENAI_API_KEY:
        return fallback_quiz(job_title, experience_level)

    system_prompt = (
        "You create role-specific multiple-choice assessments. Return exactly 20 MCQs with 4 options each "
        "(A-D), one correct option, and short easy explanations."
    )
    user_prompt = f"""
Generate a quiz for:
- Job title: {job_title}
- Experience level: {experience_level}

Rules:
1) Exactly 20 questions.
2) 4 options per question.
3) "correctOption" must be one of A, B, C, D.
4) Explanation should be brief and beginner-friendly.
5) Output STRICT JSON only in this shape:
{{
  "questions": [
    {{
      "id": "q-1",
      "prompt": "...",
      "options": [{{"text":"..."}},{{"text":"..."}},{{"text":"..."}},{{"text":"..."}}],
      "correctOption": "A",
      "explanation": "..."
    }}
  ]
}}
"""

    payload = {
        "model": OPENAI_MODEL,
        "temperature": 0.7,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }

    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            body = response.read().decode("utf-8")
            data = json.loads(body)
    except urllib.error.HTTPError as err:
        err_body = err.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"OpenAI API error: {err.code} {err_body}") from err
    except urllib.error.URLError as err:
        raise RuntimeError(f"Network error while calling OpenAI: {err}") from err

    content = data.get("choices", [{}])[0].get("message", {}).get("content")
    if not content:
        raise RuntimeError("No content returned from AI model.")

    parsed = json.loads(content)
    questions = parsed.get("questions", [])
    if len(questions) < 20:
        raise RuntimeError("AI returned fewer than 20 questions.")
    return [sanitize_question(q, i) for i, q in enumerate(questions[:20])]


@app.post("/api/generate-quiz")
async def generate_quiz(payload: GenerateQuizRequest):
    if not payload.jobTitle.strip() or not payload.experienceLevel.strip():
        raise HTTPException(status_code=400, detail="jobTitle and experienceLevel are required.")

    try:
        questions = await generate_with_ai(payload.jobTitle.strip(), payload.experienceLevel.strip())
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to generate quiz: {str(exc)}") from exc

    sanitized_questions = [sanitize_question(q, i) for i, q in enumerate(questions)]
    quiz_id = str(uuid4())
    SESSIONS[quiz_id] = SessionState(
        quiz_id=quiz_id,
        job_title=payload.jobTitle,
        experience_level=payload.experienceLevel,
        questions=sanitized_questions,
    )

    public_questions = [
        {"id": q["id"], "prompt": q["prompt"], "options": q["options"]} for q in sanitized_questions
    ]
    return {
        "quizId": quiz_id,
        "totalQuestions": len(public_questions),
        "questions": public_questions,
        "source": "ai" if OPENAI_API_KEY else "fallback",
    }


@app.post("/api/answer")
def save_answer(payload: AnswerRequest):
    session = SESSIONS.get(payload.quizId)
    if not session:
        raise HTTPException(status_code=404, detail="Quiz session not found.")
    if session.completed:
        raise HTTPException(status_code=400, detail="Quiz already submitted.")

    question = next((q for q in session.questions if q["id"] == payload.questionId), None)
    if not question:
        raise HTTPException(status_code=404, detail="Question not found.")

    selected = normalize_option(payload.selectedOption)
    if selected not in {"A", "B", "C", "D"}:
        raise HTTPException(status_code=400, detail="selectedOption must be A, B, C, or D.")

    session.answers[payload.questionId] = selected
    return {"success": True}


@app.post("/api/reveal")
def reveal_answer(payload: QuizQuestionRequest):
    session = SESSIONS.get(payload.quizId)
    if not session:
        raise HTTPException(status_code=404, detail="Quiz session not found.")

    question = next((q for q in session.questions if q["id"] == payload.questionId), None)
    if not question:
        raise HTTPException(status_code=404, detail="Question not found.")

    session.revealed.add(payload.questionId)
    return {"correctOption": question["correctOption"], "explanation": question["explanation"]}


@app.post("/api/explain")
def explain_answer(payload: QuizQuestionRequest):
    session = SESSIONS.get(payload.quizId)
    if not session:
        raise HTTPException(status_code=404, detail="Quiz session not found.")

    question = next((q for q in session.questions if q["id"] == payload.questionId), None)
    if not question:
        raise HTTPException(status_code=404, detail="Question not found.")
    return {"explanation": question["explanation"]}


@app.post("/api/submit")
def submit_quiz(payload: QuizOnlyRequest):
    session = SESSIONS.get(payload.quizId)
    if not session:
        raise HTTPException(status_code=404, detail="Quiz session not found.")

    session.completed = True
    details = []
    for question in session.questions:
        selected_option = session.answers.get(question["id"])
        was_revealed = question["id"] in session.revealed
        is_correct = (not was_revealed) and (selected_option == question["correctOption"])
        details.append(
            {
                "questionId": question["id"],
                "prompt": question["prompt"],
                "selectedOption": selected_option,
                "correctOption": question["correctOption"],
                "isCorrect": is_correct,
                "wasRevealed": was_revealed,
                "explanation": question["explanation"],
            }
        )

    correct = sum(1 for d in details if d["isCorrect"])
    wrong = len(details) - correct
    return {"quizId": payload.quizId, "total": len(details), "correct": correct, "wrong": wrong, "details": details}


if PUBLIC_DIR.exists():
    app.mount("/", StaticFiles(directory=str(PUBLIC_DIR), html=True), name="public")


@app.get("/{full_path:path}")
def spa_fallback(full_path: str):
    index_file = PUBLIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    raise HTTPException(status_code=404, detail=f"Path not found: /{full_path}")
