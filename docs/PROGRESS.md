# Implementation progress

## M01 — Project foundation

**Status: Complete.** The React, TypeScript, Vite, Tailwind, FastAPI, SQLAlchemy, Alembic, local development scripts, baseline documentation, and health endpoint were established in the M01 foundation commit.

## M02 — Database and core application

**Status: Complete.** Implemented the 16 operational entities, two Alembic revisions, SQLite foreign-key enforcement, published-configuration locks, an additive demo seed, signed local demo identity cookies, teacher class and assessment management, student assignment access, and persisted assessment session creation and retrieval. The student session page presents the first persisted teacher-approved question. Recording, response submission, transcription, follow-up generation, scoring, and teacher finalization remain deferred.

### Verification

- Alembic migration to head and repeatable demo seeding succeeded against the workspace database.
- Frontend TypeScript validation, Oxlint, and production build passed.
- Backend suite: 15 passed. One upstream Starlette/AnyIO deprecation warning remains.
- Browser workflow verified at desktop and narrow widths: teacher dashboard and class data, create and save a draft, reopen and edit the draft, review and publish, switch to an enrolled student, open instructions, start a session, see the first question, and refresh with the session/question preserved. A workspace-service restart also preserved the assessment, session, and first question.
- Invalid publication now presents an actionable validation checklist; server-side rejection and authorization cases are covered by automated tests.
- Browser screenshots were captured in the verification session. The browser integration does not provide a local export path or console/network panel, so screenshots were not added to the repository and console/network inspection is unverified.
- `git diff --check` passed. The M01 foundation commit remains unchanged; M02 is committed on `main` and the working tree is clean.

## M03 — Audio and adaptive questioning

**Status: Implemented; PARTIAL verification.** Added a data-preserving migration for audio/transcription metadata and response idempotency; protected local audio storage; signed-role authorized response, retry, provider-readiness, teacher audio retrieval, and question-suggestion endpoints; Groq question generation, transcription, and structured adaptive follow-up services; bounded session orchestration; teacher-approved editable question suggestions; and student microphone recording, preview, retry, transcript, progress, and submission UI. No AI scoring or teacher finalization was added.

Configured models `openai/gpt-oss-120b` and `whisper-large-v3-turbo` were checked against official Groq model and speech-to-text documentation, and both appeared in the configured account's model listing. A live fictional API workflow generated and published a new assessment, transcribed four responses from a synthetic Windows speech fixture, generated contextual follow-ups, and submitted the persisted session. Question suggestion latency was 2.32 s; response request latencies were 24.97 s, 3.03 s, 10.86 s, and 1.84 s. These include both transcription and any follow-up request. Automated provider calls are mocked. Physical browser microphone verification and browser visual walkthrough remain unverified because CUA could not attach to the browser.

### M03 verification

- Focused oral-workflow tests: 5 passed after correcting the test session factory and temporary recording directory setup.
- Frontend TypeScript, lint, and production build passed.
- Integrated `scripts/check.ps1`: frontend typecheck/lint/build passed; backend suite 20 passed (one upstream Starlette/AnyIO deprecation warning).
- Live fixture workflow: completed and persisted as fictional demo assessment/session records; no score or evaluation was created.
- Browser visual flow and physical microphone: unverified; manual pitch-day verification is required.
- Official model documentation checked: [GPT OSS 120B](https://console.groq.com/docs/model/openai/gpt-oss-120b), [Whisper Large V3 Turbo](https://console.groq.com/docs/model/whisper-large-v3-turbo), and [Groq speech-to-text](https://console.groq.com/docs/speech-to-text).

### Manual microphone check

Run `.\scripts\start-dev.ps1`, open `http://127.0.0.1:5173`, choose an enrolled demo student, open “Live Oral Practice - Metaphor”, start/resume the session, choose **Check microphone**, accept the browser microphone prompt, record a short synthetic educational answer, stop, preview, and submit. Confirm a transcript and next question appear, then continue until the confirmation says the session was submitted. Switch to the demo teacher and confirm the submitted attempt is visible. Use only a consenting adult voice or the provided synthetic audio; no real learner data.
- No M04 rubric scoring or teacher review has been implemented.

## M04 — Rubric analysis and teacher review

**Status: Not started.** AI recommendations must remain separate from teacher-confirmed outcomes.

## M05 — End-to-end testing and pitch preparation

**Status: Not started.**
