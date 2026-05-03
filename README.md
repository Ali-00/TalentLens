# TalentLens

TalentLens is an AI-powered assessment tool that:
- takes `job title` and `experience level`,
- generates 20 MCQ questions one-by-one,
- calculates right/wrong answers,
- allows viewing correct options and explanations after submission.

If a user reveals the correct option for a question, that question is treated as wrong by rule.

## Backend in Python

The complete backend is written in Python using FastAPI:
- API endpoints in `app.py`
- Agentic AI MCQ generation in `app.py` (OpenAI call + strict JSON response handling)
- Fallback question generation when API key is not set

## Run locally (Windows PowerShell)

1. Create and activate virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
3. Copy environment variables:
   ```powershell
   copy .env.example .env
   ```
4. (Optional) Add your `OPENAI_API_KEY` in `.env` for real AI question generation.
5. Start server:
   ```powershell
   uvicorn app:app --reload --port 3000
   ```
6. Open [http://localhost:3000](http://localhost:3000)

## API endpoints

- `POST /api/generate-quiz` -> starts quiz and generates 20 questions
- `POST /api/answer` -> stores one selected option for a question
- `POST /api/submit` -> final score (right/wrong) with detailed question results
- `POST /api/reveal` -> returns correct option and marks question as revealed
- `POST /api/explain` -> returns brief explanation for a question

## Rules implemented

- 20 questions total.
- MCQs shown one-by-one in frontend.
- Revealing a correct option counts that question as wrong in final scoring.
- Explanations are short and easy to understand.

## Notes

- Without `OPENAI_API_KEY`, app uses fallback questions so you can test immediately.
- Quiz session data is in-memory (restart clears active sessions).
