# Architecture

## Runtime

- React + TypeScript + Vite, Tailwind CSS 4, React Router, and Lucide React on `127.0.0.1:5173`.
- Python 3.13 + FastAPI + Pydantic Settings + SQLAlchemy + Alembic + Uvicorn on `127.0.0.1:8000`.
- SQLite file at `backend/data/saysai.db`; relative SQLite overrides resolve against `backend/`, independently of the shell’s current directory.
- Vite proxies `/api` to FastAPI. All development startup remains localhost-only.

## Database

The ORM defines `User`, `TeacherProfile`, `StudentProfile`, `Subject`, `ClassSection`, `Enrollment`, `Assessment`, `AssessmentQuestion`, `LearningMaterial`, `AssessmentSession`, `SessionQuestion`, `StudentResponse`, `RubricCriterion`, `AIEvaluation`, `RubricScore`, and `TeacherReview`. The migration chain begins at `c99c8cea30d4` and adds bounded response/review fields in `302143cb2b2a`. Schema changes run through Alembic; the application does not use `create_all`.

A SQLite connect hook enables `PRAGMA foreign_keys=ON` for each connection. Foreign keys use restrictive or cascading behavior according to ownership, enrollments and question sequences are unique, lookup/status indexes are explicit, and checks constrain role/status/grade/time/follow-up/point values. A partial unique index permits only one `in_progress` session per student and assessment. SQLite triggers lock published assessment rows and their questions, materials, and rubric criteria; additional triggers bound future criterion scores.

Ownership is derived through `ClassSection.teacher_id`; student access derives through active `Enrollment`. Student response schemas never serialize teacher rubric descriptors or reference materials.

## Demo identity boundary

`POST /api/demo/session` accepts a role choice and optional seeded user ID, but only selects an active `is_demo` database user with the matching profile and role. The server signs an eight-hour HttpOnly, SameSite=Lax cookie using HMAC and derives role/profile from the database on each protected request. This intentionally open chooser is for localhost demonstrations, not production authentication. The default signing value is explicitly local-only; keep credentials and real participant data out of the frontend and Git.

## M02 request flows

1. Teacher selects a demo identity; backend binds the signed cookie to the seeded user.
2. Teacher dashboard/classes/assessment routes query records scoped to that teacher’s class ownership.
3. Draft create/update and child configuration save in one transaction; publication validates completeness and then locks the configuration.
4. Student identity can only list published assessments in active enrollments.
5. Start checks deadline and enrollment, resumes an existing active session or transactionally creates a session plus sequence-1 snapshot from the approved first question.
6. Session GET verifies student ownership and returns only the current presented question and status.

## Session and AI boundaries for later milestones

`AssessmentSession` already represents `in_progress`, `submitted`, `awaiting_review`, `finalized`, and `processing_failed`. M02 exposes no submit transition. `SessionQuestion` stores ordered snapshots, source question IDs, and parent IDs for future follow-ups. `StudentResponse` reserves protected audio path, original transcript, teacher-corrected transcript, duration, and transcription status. `AIEvaluation` and `RubricScore` store draft recommendations/evidence separately from teacher-confirmed points; `TeacherReview` stores a future explicit teacher decision. There are no empty provider abstractions yet; M03 should add focused storage/transcription/follow-up services at the point of use.

## M02 interface references

The supplied references established the mint background, warm off-white sidebar, green selected navigation, green primary actions, rounded white content surfaces, summary metrics, and vertically organized assessment editor. Their illustrative scores and behavioral flags were omitted; M02 does not fabricate assessments-in-progress, AI results, or audio. Class-creation, settings, and notifications were omitted because they are not operational. Review tabs remain M04 work.
