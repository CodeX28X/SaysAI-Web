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
14. `AIEvaluation` — future draft-only score, total, status and explanation.
15. `RubricScore` — future AI recommended points/evidence and distinct optional teacher-confirmed points.
16. `TeacherReview` — future explicit confirm/adjust decision, final score, feedback and reviewer.

Foreign keys, delete policies, status/grade/score checks, indexes, enrollment/question uniqueness, and an active-session partial unique index are part of the migration chain. SQLite foreign-key enforcement is enabled on each engine connection.

## Migration and protected configuration

Initial migration: `c99c8cea30d4_initial_operational_schema.py`. Constraint follow-up: `302143cb2b2a_bound_response_and_review_scores.py`. Startup runs `python -m app.db.seed`, which upgrades Alembic to `head` before seeding. Manual command from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.db.seed
```

Published assessments and related question/material/rubric rows are immutable through API checks and SQLite triggers. Editing published content requires a separate new draft; duplication from a published version is deferred. `seed_key` is unique and reserved for app-managed demo rows. The seed only adds missing items and does not reset or update existing records.

## Scoring rule

Assessment maximum points equal the sum of the criterion maximums. Criteria use integer points, a maximum of 1–100, and require explicit descriptors for both 0 and maximum points before publication. No weighting, AI scoring, score aggregation for students, or final grade is implemented in M02.

## Session lifecycle

Allowed values are `in_progress`, `submitted`, `awaiting_review`, `finalized`, and `processing_failed`. M02 only creates/retrieves in-progress sessions. Its first session question snapshots the first approved assessment question in the same transaction. A partial unique index prevents duplicate in-progress sessions for one student/assessment. Session creation does not imply submission.

The separate `AssessmentQuestion` and `SessionQuestion` records preserve the difference between configured prompts and prompts actually presented. M03 can append bounded follow-ups with `question_type='follow_up'`, parent pointers, and sequence values.

## Deferred research entities

`ReferenceTranscript`, `FollowUpQuestionRating`, `EvaluatorAssessmentScore`, and `EvaluatorCriterionScore` remain out of the operational MVP schema.

## M03 schema extension

Migration `f70ab81c4d20` adds question generation key/model/rationale; audio MIME type, bounded byte size, SHA-256; transcription model, language, error and claim timestamp; and question-advancement state/error/claim timestamp. Unique constraints allow one response per presented question and one generated next question per response. The active-session index includes recoverable `processing_failed` sessions. Existing rows are preserved.

Audio files are protected local files under `backend/storage/recordings`; SQLite stores only generated identifiers and metadata. The migration does not add research entities. Successful completion moves to `submitted`; it never moves directly to `finalized`.
