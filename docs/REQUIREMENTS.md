# Requirements and implementation status

## Product rules

- Teachers author objectives, initial questions, plain-text reference material, and analytic rubric criteria.
- AI-assisted initial questions are editable suggestions. Teachers explicitly add/approve them before publication.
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

## M03 delivered

- Protected, generated-name local audio storage; signature validation; 15 MB and 180-second bounds; per-question response idempotency.
- Browser microphone readiness, MediaRecorder format detection, recording preview/re-record, upload acknowledgement, transcript and question-processing retries.
- Groq question suggestion, transcription and structured adaptive follow-up endpoints; server-enforced per-initial-question follow-up limit.
- Original transcript and audio evidence preservation; recoverable processing failure state; truthful session submission after all configured initial questions are answered.
- Secure teacher-owned audio retrieval and safe provider readiness endpoint.

## Database business rules

- Drafts may be incomplete but require a teacher-owned class and title.
- Publish requires topic, description, student instructions, objectives, at least one nonblank initial question, at least one valid criterion, and 0-point and maximum-point scoring descriptors for each criterion. Optional deadlines must be in the future.
- Time limit is 1–120 minutes; follow-up limit is 0–5; criterion maximum is 1–100. The overall point maximum is the sum of criteria.
- Published parent and child configuration is immutable at the API and SQLite-trigger layers.
- Active duplicate sessions are prevented by a partial unique index; repeated start returns the existing in-progress session.
- Session states: `in_progress`, `submitted`, `awaiting_review`, `finalized`, and `processing_failed`. M02 only creates/retrieves `in_progress`; it does not submit an empty session.

## M03 business rules

Audio is stored before transcription. Provider failure does not erase audio or turn an answer into a low score. Duplicate accepted requests do not replace the original response. Follow-up generation is bounded by server-side assessment configuration, and only one next prompt can be generated for a response. `submitted` is awaiting later analysis/review, never a final grade.

## M04 delivered

- Teacher review queue and protected per-session details for submitted, awaiting-review, or finalized sessions.
- Groq `openai/gpt-oss-120b` strict JSON Schema evaluation using teacher-approved criteria and original transcript evidence only.
- Server validation of the exact criterion set, bounded points, response ownership, exact transcript excerpts, and insufficient evidence. Totals are server-calculated; missing evidence leaves the AI total unavailable, not zero.
- Persisted processing/draft/failed evaluation attempts, model metadata, bounded semantic retry, and analysis retry without overwriting previous evidence.
- Separate teacher transcript corrections, per-criterion teacher score/feedback, final teacher review, and finalized student result access.
- Explicit teacher finalization required; finalized score/review updates are locked and AI results are never represented as final.
- Dashboard and assessment attempt review data use real statuses; audio playback is behind teacher ownership checks.
- Alembic additions: `d6e40a9f01b7` and `e391b4f7026c`.

## Validation

Run `scripts\check.ps1`. Backend tests use a new temporary database per test and cover migration from empty, foreign keys, idempotent seed, class ownership, role boundaries, draft/publish validation, published immutability, assigned-only student access, session resume/isolation, audio validation, transcription and bounded follow-up recovery, AI evidence validation, failure retry, teacher/student score separation, explicit finalization, and student result permissions. External provider calls are mocked in automated tests; live provider checks are reported separately. The M04 live synthetic session used Groq and was explicitly teacher-reviewed; see `PROGRESS.md`.

## Deferred

Class administration, enrollment management, assessment duplication, production identity/authentication, production deployment, and the four research entities remain deferred. M05 end-to-end refinement and pitch preparation have not started.
