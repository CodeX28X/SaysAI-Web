# Implementation plan

| Milestone | Scope | Status |
|---|---|---|
| M01 | Foundation, docs, demo role shells, API health, automation | Complete |
| M02 | Operational database, idempotent demo seed, teacher assessment management, student assessment/session start | Implemented; final browser verification in progress |
| M03 | Browser audio recording, transcription, relevant bounded follow-ups | Not started; requires approval |
| M04 | Evidence-backed draft rubric analysis and teacher review | Not started |
| M05 | End-to-end validation, refinement, and pitch preparation | Not started |

## M02 boundaries

The teacher can inspect classes/rosters, create/edit drafts in a single-page details/rubric/questions form, review, and publish. The student sees only published assigned work and can start/resume a saved session to view its first approved question. Schema migrations and idempotent seed are applied at startup.

No audio recording, response submission, timer enforcement, transcription, follow-up generation, AI scoring, teacher score confirmation, or fake completed sessions exist. Published configurations are immutable; make a separate draft to change content. Demo identity switching is open and unsuitable for production.

## M03 direction

Add browser MediaRecorder with explicit consent/permission handling, protected original audio storage, validation and transcription service, immutable original transcript plus separate teacher correction, and a bounded follow-up orchestrator that respects objectives, approved assessment questions, previous response, and teacher-configured follow-up limits. Persist `StudentResponse` and append `SessionQuestion` records transactionally. Never fabricate a transcript when transcription fails.
