# CampusConnect – AI-Powered College Communication Platform

React (Vite) frontend + FastAPI backend + SQLite database.

## Run in VS Code (two terminals)

**Terminal 1 – backend**
```
cd backend
python -m venv venv
venv\Scripts\activate          # Windows   (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
uvicorn main:app --reload
```
API docs: http://localhost:8000/docs  (database `campus.db` is created and seeded on first run)

**Terminal 2 – frontend**
```
cd frontend
npm install
npm run dev
```
Open http://localhost:5173

## Demo logins
- Admin: `admin@college.edu` / `admin123`
- Student (CSE, year 3): `student@college.edu` / `student123`
- Faculty (can upload drafts, cannot publish): `faculty@college.edu` / `faculty123`

## Features
Student login with stream-based filtering, club groups, edit notices, complaint box (anonymous option),
personalized notifications (upcoming + changed notices for your stream), chatbot (retrieves the relevant notices, then an LLM answers from them; keyword fallback), PDF + image + WhatsApp import, AI or rule-based detail extraction and summaries, academic-year filtering, faculty role, WhatsApp chat import, OCR + detail extraction (date, time, venue, stream).

## Notes
- OCR needs the Tesseract engine installed on your PC (https://github.com/UB-Mannheim/tesseract/wiki). Without it the
  "paste text → Extract details" path still works.
- Login tokens are signed with `SECRET_KEY` (set your own for production), so logins survive server restarts.
- Chatbot: set `ANTHROPIC_API_KEY` (and optionally `CLAUDE_MODEL`) before starting the backend for LLM answers grounded in the announcements. Without a key it falls back to keyword retrieval.
- Colours and the look of the site are defined at the top of `frontend/src/styles.css` (light and dark mode follow your device).
