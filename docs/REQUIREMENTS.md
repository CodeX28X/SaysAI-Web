# Requirements and implementation status

## Product rules

- Teachers author objectives, initial questions, plain-text reference material, and analytic rubric criteria.
- M02 questions are teacher-authored; no AI generation is exposed. Future generated initial questions require teacher approval before publication.
- Students receive one approved question at a time.
- Keep original audio/transcripts distinct from teacher corrections; AI draft rubric suggestions separate from teacher-confirmed final scores.
- No accent, grammar, emotion, dishonesty, cheating, AI-content detection, or behavioral/camera monitoring.
- Unclear audio or insufficient evidence must not imply a low score. Teachers retain final authority.
- Use fictional demonstration identities and synthetic educational content only.

## M02 delivered

- Sixteen operational SQLAlchemy entities with a documented Alembic migration chain, SQLite foreign keys, uniqueness and status checks, lookup indexes, score bounds, and published-configuration triggers.
- Additive, idempotent demo seed with one teacher, five students, English and Filipino subjects, two sections, enrollments, one complete published assessment, and one draft. The seed makes no sessions or evaluations.
- Server-validated open demo identity switching with signed HttpOnly cookie; teacher class ownership and student enrollment/session ownership enforced on the server.
- Teacher database dashboard, classes/rosters, assessment search and filters, single-page create/edit form, rubric descriptors, question reordering, review/publish, and actual session list.
- Student assigned-assessment dashboard, instructions, persisted start/resume, and first question.

## Database business rules

- Drafts may be incomplete but require a teacher-owned class and title.
- Publish requires topic, description, student instructions, objectives, at least one nonblank initial question, at least one valid criterion, and 0-point and maximum-point scoring descriptors for each criterion. Optional deadlines must be in the future.
- Time limit is 1–120 minutes; follow-up limit is 0–5; criterion maximum is 1–100. The overall point maximum is the sum of criteria.
- Published parent and child configuration is immutable at the API and SQLite-trigger layers.
- Active duplicate sessions are prevented by a partial unique index; repeated start returns the existing in-progress session.
- Session states: `in_progress`, `submitted`, `awaiting_review`, `finalized`, and `processing_failed`. M02 only creates/retrieves `in_progress`; it does not submit an empty session.

## Validation

Run `.scripts\check.ps1`. Backend tests use a new temporary database per test and cover migration from empty, foreign keys, idempotent seed, class ownership, role boundaries, draft/publish validation, published immutability, assigned-only student access, session resume and isolation, and persistence across engine reopen.

## Deferred

Audio, transcription, AI follow-ups, analysis, score review/finalization, class administration, enrollment management, assessment duplication, and production identity/authentication are not M02 functionality. The four research entities remain deferred.
