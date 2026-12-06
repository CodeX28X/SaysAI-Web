# Implementation plan

| Milestone | Scope | Status |
|---|---|---|
| M01 | Foundation, docs, demo role shells, API health, automation | Complete |
| M02 | Operational database, idempotent demo seed, teacher assessment management, student assessment/session start | Complete |
| M03 | Browser audio recording, transcription, relevant bounded follow-ups | Implemented; verification in progress |
| M04 | Evidence-backed draft rubric analysis and teacher review | Not started |
| M05 | End-to-end validation, refinement, and pitch preparation | Not started |

## M02 boundaries

The teacher can inspect classes/rosters, create/edit drafts in a single-page details/rubric/questions form, review, and publish. The student sees only published assigned work and can start/resume a saved session to view its first approved question. Schema migrations and idempotent seed are applied at startup.

Published configurations are immutable; make a separate draft to change content. Demo identity switching is open and unsuitable for production.

## M03 direction

Implemented browser MediaRecorder with explicit permission handling, protected original audio, validation, Groq transcription, distinct original transcript, bounded follow-up orchestration, response persistence, provider retries, and assessment submission. Live provider checks use synthetic content only. Physical microphone and full live browser flow must be marked separately based on actual verification. Never fabricate a transcript when transcription fails.
