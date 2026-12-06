# Operational database plan — implemented in M02 and extended in M03

## Entities

1. `User` — role-constrained teacher or student identity; demo and active flags.
2. `TeacherProfile` — one-to-one user profile.
3. `StudentProfile` — one-to-one user profile; Grade 7–10 and unique learner code.
4. `Subject` — unique subject code/name and language.
5. `ClassSection` — owner teacher, subject, grade, code, school year.
6. `Enrollment` — active/withdrawn student-class link, unique pair.
7. `Assessment` — class, description/instructions/objectives, language, deadline, time/follow-up bounds, draft/published state and timestamps.
8. `AssessmentQuestion` — ordered initial prompt, optional objective reference, teacher/approved source.
9. `LearningMaterial` — plain-text teacher reference content only.
10. `AssessmentSession` — student, assessment, lifecycle timestamps and processing error.
11. `SessionQuestion` — ordered question snapshot, type, source initial question, optional parent.
12. `StudentResponse` — future original audio path, original/corrected transcripts, transcription status and duration.
13. `RubricCriterion` — ordered criterion, description, maximum points, JSON scoring descriptors.
14. `AIEvaluation` — processing/draft/failed attempt, model, explanation, strengths, improvement areas, score availability, attempt number, and transcript version.
15. `RubricScore` — per-criterion AI draft points/explanation/transcript evidence/response link, insufficient-evidence state, and distinct teacher-confirmed points and feedback.
16. `TeacherReview` — immutable explicit confirm/adjust decision, final score, feedback, reviewer and timestamp.

Foreign keys, delete policies, status/grade/score checks, indexes, enrollment/question uniqueness, and an active-session partial unique index are part of the migration chain. SQLite foreign-key enforcement is enabled on each engine connection.

## Migration and protected configuration

Initial migration: `c99c8cea30d4_initial_operational_schema.py`. M02 integrity revision: `302143cb2b2a_bound_response_and_review_scores.py`. M03 oral-processing revision: `f70ab81c4d20_live_oral_assessment.py`. M04 review revisions: `d6e40a9f01b7_ai_evaluation_and_teacher_review.py` and `e391b4f7026c_restore_rubric_score_guards.py`. Startup runs `python -m app.db.seed`, which upgrades Alembic to `head` before seeding. Manual command from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.db.seed
```

Published assessments and related question/material/rubric rows are immutable through API checks and SQLite triggers. Editing published content requires a separate new draft; duplication from a published version is deferred. `seed_key` is unique and reserved for app-managed demo rows. The seed only adds missing items and does not reset or update existing records.

## Scoring rule

Assessment maximum points equal the sum of the criterion maximums. Criteria use integer points, a maximum of 1–100, and require explicit descriptors for both 0 and maximum points before publication. No weighting, AI scoring, score aggregation for students, or final grade is implemented in M02.

## Session lifecycle

Allowed values are `in_progress`, `submitted`, `awaiting_review`, `finalized`, and `processing_failed`. M02 only creates/retrieves in-progress sessions. Its first session question snapshots the first approved assessment question in the same transaction. A partial unique index prevents duplicate in-progress sessions for one student/assessment. Session creation does not imply submission.

The separate `AssessmentQuestion` and `SessionQuestion` records preserve the difference between configured prompts and prompts actually presented. M03 appends bounded follow-ups with `question_type='follow_up'`, parent pointers, and sequence values. Completed processing moves the session to `submitted`; valid AI evaluation moves it to `awaiting_review`; only explicit teacher finalization moves it to `finalized`. Provider errors retain audio/transcripts and create failed evaluation attempts; they never finalize or convert missing evidence to zero.

## M04 evidence and review integrity

Each evaluation has a unique attempt number per session; a partial unique index permits only one `processing` evaluation per session. Each valid AI draft includes every approved criterion exactly once. The backend validates points against criterion maximums and validates evidence excerpts against the cited response's original transcript. A foreign key records the evidence response. If any criterion lacks sufficient evidence, its draft score and overall AI total are nullable. SQLite triggers keep original AI recommendation/evidence immutable, retain per-criterion score bounds, and lock finalized teacher scores and review rows. Corrected transcript text, teacher criterion decisions, final score and feedback remain separate from AI output.

Maximum assessment score is the sum of criterion maximums; no weights are used. A teacher explicitly scores every criterion before finalization, and the server calculates the final total.

## Deferred research entities

`ReferenceTranscript`, `FollowUpQuestionRating`, `EvaluatorAssessmentScore`, and `EvaluatorCriterionScore` remain out of the operational MVP schema.

## M03 schema extension

Migration `f70ab81c4d20` adds question generation key/model/rationale; audio MIME type, bounded byte size, SHA-256; transcription model, language, error and claim timestamp; and question-advancement state/error/claim timestamp. Unique constraints allow one response per presented question and one generated next question per response. The active-session index includes recoverable `processing_failed` sessions. Existing rows are preserved.

Audio files are protected local files under `backend/storage/recordings`; SQLite stores only generated identifiers and metadata. The migration does not add research entities. Successful completion moves to `submitted`; it never moves directly to `finalized`.
