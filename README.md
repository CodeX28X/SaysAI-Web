# SaysAI Web MVP

SaysAI is a teacher-guided oral assessment system for secondary language classes. The local MVP lets a fictional demo teacher configure and publish an assessment, then lets an enrolled student record spoken responses, receive live transcription and bounded adaptive questions, and submit a persisted session for later teacher review.

> **Local demo only.** Role selection is intentionally open for a localhost presentation and is not production authentication. Use fictional identities and sample materials only. M04 provides evidence-backed AI draft analysis and explicit teacher review. AI recommendations are never final grades.

## Start locally

Requires Windows, Node.js 24+, npm 11+, Python 3.13 available as `py -3.13`, and Git. Dependencies were installed in M01; use the existing project environment.

```powershell
cd C:\Development\WebProjects\SaysAI-Web-MVP
.\scripts\start-dev.ps1
```

Startup checks that ports 5173 and 8000 are available, applies pending Alembic migrations, idempotently adds missing fictional demo records, then starts Vite and FastAPI on `127.0.0.1`. It never terminates unrelated processes. Open `http://127.0.0.1:5173`.

For a new checkout only, install from the lockfiles once with `.\scripts\setup.ps1`. Do not run `npm ci` while Vite is running because Windows can lock its native dependency.

## Database and demo seed

The default database lives at `backend/data/saysai.db`, resolved from the project location rather than the PowerShell current directory. Override with `DATABASE_URL` in ignored `backend/.env`; relative SQLite paths are anchored to `backend/`. Startup runs migrations and the seed. To run manually:

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.db.seed
Pop-Location
```

Seeded identities: teacher Mara Cruz; students Jamie Reyes (default), Ana Dela Cruz, Miguel Santos, Liza Bautista, and Noah Flores. Choose a student on the role selector. Demo accounts have no passwords. The signed, HttpOnly demo cookie lasts eight hours. The server derives each account role from its seeded database record; this open selector is not a security boundary for deployment.

Seeded classes: English 9 · Sampaguita and Filipino 10 · Mahogany. The published English assessment “Understanding Figurative Language” has two initial questions and a 12-point rubric. The Filipino 10 example remains a draft. Seeding is additive and leaves existing records untouched; no sessions or scores are fabricated.

## Implemented API

- `GET /api/health`
- `GET /api/demo/identities`, `POST /api/demo/session`, `GET /api/demo/me`, `DELETE /api/demo/session`
- `GET /api/teacher/dashboard`
- `GET /api/teacher/classes`, `GET /api/teacher/classes/{class_id}`
- `GET /api/teacher/assessments`, `POST /api/teacher/assessments`, `GET /api/teacher/assessments/{assessment_id}`, `PUT /api/teacher/assessments/{assessment_id}`
- `POST /api/teacher/assessments/{assessment_id}/publish`, `GET /api/teacher/assessments/{assessment_id}/attempts`
- `GET /api/student/dashboard`, `GET /api/student/assessments/{assessment_id}`
- `POST /api/student/assessments/{assessment_id}/sessions`, `GET /api/student/sessions/{session_id}`
- `POST /api/teacher/question-suggestions` (editable AI suggestion for teacher approval)
- `POST /api/student/sessions/{session_id}/responses` (multipart audio upload and processing)
- `POST /api/student/sessions/{session_id}/responses/{response_id}/retry-transcription`
- `POST /api/student/sessions/{session_id}/retry-question-processing`
- `GET /api/teacher/responses/{response_id}/audio` (teacher-owned session access only)
- `GET /api/teacher/reviews`, `GET /api/teacher/sessions/{session_id}/review`
- `POST /api/teacher/sessions/{session_id}/evaluation` (live Groq rubric draft)
- `PUT /api/teacher/sessions/{session_id}/responses/{response_id}/transcript` (separate teacher correction)
- `PUT /api/teacher/sessions/{session_id}/review`, `POST /api/teacher/sessions/{session_id}/finalize`
- `GET /api/student/sessions/{session_id}/result` (finalized results only)
- `GET /api/health/providers` (safe readiness status and configured model IDs; no credentials)

Teacher ownership, student enrollment, assessment publication, session ownership, and role checks run on the backend. Student responses omit rubrics and reference materials. Published assessment configuration is immutable in API rules and SQLite triggers.

## M02 workflow and limits

Teacher dashboard, class rosters, draft creation/editing, questions, plain-text reference material, rubric descriptors, review, and publishing use live database records. Students only see published work in enrolled classes. Starting twice resumes the same `in_progress` session. That transaction also snapshots the first initial question into `session_questions`.

Rubric maximums use straightforward additive points: total maximum points are the sum of each criterion’s maximum. Every published criterion needs explicit descriptors at zero and maximum points. No weights are used. Students see learning objectives and teacher instructions; they do not receive rubric descriptors or reference material.

## M03 live oral workflow

The browser requests microphone access only after the student's action. MediaRecorder chooses a supported browser format, shows a local preview, and keeps the audio in the page until the server acknowledges storage. Uploads are capped at 15 MB and three minutes. Accepted audio uses generated identifiers under `backend/storage/recordings`, outside the frontend and Git. The server checks audio signatures and WAV duration, persists audio before calling Groq, and never trusts the submitted filename or MIME type.

The current session question is the only response accepted. Original transcript and recording metadata remain on `student_responses`; teacher corrections are separate. Groq transcription uses `whisper-large-v3-turbo` without forcing a language. Adaptive decisions use the configured chat model and may create one follow-up at a time. The server enforces the teacher's follow-up cap, question order, and completion. A submitted session awaits analysis and is never marked finalized automatically.

Provider configuration is optional for startup; live AI features report a clear unavailable state without a key. Set `GROQ_API_KEY`, `GROQ_CHAT_MODEL`, and `GROQ_STT_MODEL` in ignored `backend/.env`. The currently documented defaults are `openai/gpt-oss-120b` and `whisper-large-v3-turbo`. No provider credential is sent to the browser. Failed transcription preserves audio for retry; failed follow-up generation preserves the transcript for question-processing retry.

## M02 rubric rules

Rubric maximums use straightforward additive points: total maximum points are the sum of each criterion’s maximum. Every published criterion needs explicit descriptors at zero and maximum points. No weights are used. Students see learning objectives and teacher instructions; they do not receive rubric descriptors or reference material.

Published assessment duplication is deferred; create a new draft when content changes are needed.

## M04 AI analysis and teacher review

After a submitted session has complete transcripts, the teacher can request Groq analysis. The backend uses `openai/gpt-oss-120b` strict JSON Schema output and validates that exactly the approved criteria are present, score bounds are respected, and each cited excerpt appears in the cited original transcript. The server calculates totals. If any criterion lacks clear evidence, its AI score and overall AI total remain null; the teacher must make an explicit decision. Failed or malformed provider responses remain visible as failed attempts and can be retried without changing original audio/transcripts.

AI draft fields are immutable. Teacher-confirmed criterion scores, per-criterion feedback, corrected transcripts, and the final `TeacherReview` are separate. Finalization requires an explicit teacher score for every criterion and locks the result. Students can retrieve a score and feedback only after finalization. Rubric points remain additive: overall maximum equals the sum of criterion maximums; no weights are applied.

M04 migrations: `d6e40a9f01b7` adds evaluation attempts, evidence links, draft feedback and correction timestamps. `e391b4f7026c` preserves bounded-score triggers after SQLite's table rebuild. From `backend/`, run `.\.venv\Scripts\python.exe -m alembic upgrade head`; from the repository root, run `.\scripts\start-dev.ps1`. The database remains `backend/data/saysai.db`; audio remains protected under `backend/storage/recordings`.

## Verify

```powershell
.\scripts\check.ps1
```

This runs TypeScript validation, Oxlint, a production build, and backend tests using isolated temporary SQLite databases. It does not migrate, seed, or delete the development database.

## Design references

Original supplied images in `docs/design-references/` informed the mint canvas, warm ivory sidebar, green active navigation, summary cards, single-page assessment form, and M04 details, rubric, and conversation review tabs. Illustrative counts and scores are not used as operational data. Behavioral flags and nonfunctional notification/settings controls were excluded.

## Pitch preparation

M05 results and the localhost runbook are in [docs/PITCH_DEMO_GUIDE.md](docs/PITCH_DEMO_GUIDE.md). The local DB contains a genuine completed synthetic-audio/Groq session; preserve its database and protected recordings together. Physical browser microphone capture remains unverified. See [docs/PROGRESS.md](docs/PROGRESS.md).
