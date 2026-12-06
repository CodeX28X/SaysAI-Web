# Architecture

## Runtime

- React + TypeScript + Vite, Tailwind CSS 4, React Router, and Lucide React on `127.0.0.1:5173`.
- Python 3.13 + FastAPI + Pydantic Settings + SQLAlchemy + Alembic + Uvicorn on `127.0.0.1:8000`.
- SQLite file at `backend/data/saysai.db`; relative SQLite overrides resolve against `backend/`, independently of the shell’s current directory.
- Vite proxies `/api` to FastAPI. All development startup remains localhost-only.

## Database

The ORM defines the 16 operational entities: `User`, `TeacherProfile`, `StudentProfile`, `Subject`, `ClassSection`, `Enrollment`, `Assessment`, `AssessmentQuestion`, `LearningMaterial`, `AssessmentSession`, `SessionQuestion`, `StudentResponse`, `RubricCriterion`, `AIEvaluation`, `RubricScore`, and `TeacherReview`. M04 migrations `d6e40a9f01b7` and `e391b4f7026c` add evaluation attempt/evidence metadata, separate transcript-correction timestamps, and preserve score guard triggers after SQLite table rebuilds. Schema changes run through Alembic; the application does not use `create_all`.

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

## M03 oral processing

`AssessmentSession` uses `in_progress`, recoverable `processing_failed`, `submitted`, `awaiting_review`, and `finalized`. Audio is signature-checked, size/duration-limited, saved atomically under ignored `backend/storage/recordings` with a generated basename, and retrieved only through the teacher-owned response route. It is never statically exposed.

The oral service persists each response before provider requests. It claims transcription and advancement in short transactions, performs Groq requests outside transactions, preserves original audio and transcript, and uses a unique response generation key to prevent duplicate questions on retries. Transcription and follow-up failures preserve accepted evidence for retry. The browser chooses a supported MediaRecorder MIME type and retains its local preview until server acknowledgement.

The Groq provider service handles backend-only credentials, bounded retries/timeouts, question suggestions, transcription, structured follow-up decisions, and strict JSON Schema rubric evaluation. `POST /api/teacher/sessions/{id}/evaluation` persists a processing attempt, releases the DB transaction for the provider call, validates provider output against the published rubric and original transcript, then saves a draft or recoverable failed attempt. The backend—not the model—calculates totals. Criterion evidence must cite an exact excerpt from the selected original transcript. Insufficient evidence gets a null AI score, never an inferred zero. A retry creates a new numbered attempt; prior failed attempts and preserved response evidence are not overwritten.

Teacher corrections live in `StudentResponse.transcript_teacher_corrected`; originals remain in `transcript_original`. `RubricScore.ai_recommended_points`, explanation, evidence, and linked response are separate from mutable `teacher_confirmed_points` and criterion feedback until review finalization. `TeacherReview` records the final teacher decision/score/feedback and locks teacher score updates. Student result API returns scores only for a finalized session owned by that student. Review routes use server-validated teacher identity and class ownership; audio is served only by the teacher-owned response route and is never mounted statically.

M04 additive scoring sums criterion points; missing evidence leaves the AI total unavailable. The teacher may still choose a score after considering audio and transcript evidence. Finalization requires an explicit choice for every criterion and remains separate from the AI draft.

## M02 interface references

The supplied references established the mint background, warm off-white sidebar, green selected navigation, green primary actions, rounded white content surfaces, summary metrics, vertically organized assessment editor, and the three M04 review tabs. Illustrative scores and behavioral flags are excluded. Class-creation, settings, and notifications are omitted because they are not operational.
