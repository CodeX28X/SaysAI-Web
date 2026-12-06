# SaysAI Web MVP

SaysAI is a teacher-guided oral assessment system for secondary language classes. The M02 vertical slice lets a fictional demo teacher configure/publish an assessment for an enrolled class, then lets an enrolled demo student read its instructions, start a persisted session, and see the first approved question.

> **Local demo only.** Role selection is intentionally open for a localhost presentation and is not production authentication. Use fictional identities and sample materials only. M02 does not record audio, transcribe speech, generate follow-up questions, score responses, or finalize grades.

## Start locally

Requires Windows, Node.js 24+, npm 11+, Python 3.13 available as `py -3.13`, and Git. Dependencies were installed in M01; use the existing project environment.

```powershell
cd C:\Development\WebProjects\SaysAI-Web-MVP
.\scripts\start-dev.ps1
```

Startup checks that ports 5173 and 8000 are available, applies pending Alembic migrations, idempotently adds missing fictional demo records, then starts Vite and FastAPI on `127.0.0.1`. It never terminates unrelated processes. Open `http://127.0.0.1:5173`.

For a new checkout only, install from the lockfiles once with `.scriptssetup.ps1`. Do not run `npm ci` while Vite is running because Windows can lock its native dependency.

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

Teacher ownership, student enrollment, assessment publication, session ownership, and role checks run on the backend. Student responses omit rubrics and reference materials. Published assessment configuration is immutable in API rules and SQLite triggers.

## M02 workflow and limits

Teacher dashboard, class rosters, draft creation/editing, questions, plain-text reference material, rubric descriptors, review, and publishing use live database records. Students only see published work in enrolled classes. Starting twice resumes the same `in_progress` session. That transaction also snapshots the first initial question into `session_questions`.

Rubric maximums use straightforward additive points: total maximum points are the sum of each criterion’s maximum. Every published criterion needs explicit descriptors at zero and maximum points. No weights are used. Students see learning objectives and teacher instructions; they do not receive rubric descriptors or reference material.

M02 creates and retrieves sessions only. The session remains `in_progress`; there is no response submission, timer enforcement, audio capture, transcription, evaluation, or teacher finalization. The schema reserves distinct fields/tables for original and corrected transcripts, AI recommendations, teacher scores, and review. Published assessment duplication is deferred; create a new draft when content changes are needed.

## Verify

```powershell
.\scripts\check.ps1
```

This runs TypeScript validation, Oxlint, a production build, and backend tests using isolated temporary SQLite databases. It does not migrate, seed, or delete the development database.

## Design references

Original supplied images in `docs/design-references/` informed the mint canvas, warm ivory sidebar, green active navigation, summary cards, and single-page assessment form. Illustrative counts, example scores, behavioral flags, and nonfunctional notification/settings controls were excluded. The result-review screens remain deferred until M04.

## Next milestone

M03 adds audio recording, transcription, and adaptive questioning after approval. See [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md).
