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
- M04 rubric scoring and teacher review were delivered in the next milestone.

## M04 — Rubric analysis and teacher review

**Status: Implemented; PARTIAL verification.** Added a persisted evaluation attempt lifecycle (`processing`, `draft`, `failed`), strict structured Groq rubric evaluation, server-side validation of exact criteria, score bounds and transcript evidence, null scores for insufficient evidence, teacher review queue/details, separate transcript corrections, per-criterion teacher decisions, explicit finalization, immutable final review, and finalized student result access. Teacher dashboards and assessment attempts show real session/review statuses. Added Alembic revisions `d6e40a9f01b7` and `e391b4f7026c`; the follow-up preserves score-bound triggers after SQLite batch rebuilding.

### M04 verification

- Initial regression uncovered that SQLite batch rebuilding removed M03 rubric-score bound triggers. Added `e391b4f7026c`; migration now reaches head and the original database bound test passes.
- Final `scripts/check.ps1`: TypeScript validation passed, Oxlint passed with no warnings, production build passed, and **26 backend tests passed**. One upstream Starlette/AnyIO deprecation warning remains.
- Live provider readiness returned both configured models as available: `openai/gpt-oss-120b` and `whisper-large-v3-turbo`. Groq's current [structured outputs documentation](https://console.groq.com/docs/structured-outputs) lists GPT-OSS 120B as supporting strict JSON Schema mode.
- Live rubric evaluation on the existing synthetic completed session succeeded and persisted in **3.12 seconds**. Groq marked the criterion insufficiently supported and returned no AI numeric score; the system retained null rather than inferring zero.
- Reviewed original synthetic audio/transcript. The teacher explicitly assigned 2/4 for a relevant explanation without surrounding textual evidence, supplied feedback, and finalized. The AI null score/evidence state remained unchanged. The student result endpoint returned a score only after finalization. Teacher-owned audio retrieval returned 200 (398,178 bytes).
- A fresh FastAPI app lifespan read the finalized session back from SQLite, verifying persistence. Workspace services were restarted and the script's idempotent seed completed.
- Browser inspection verified the teacher dashboard, review queue, result header, details/rubric/conversation tabs, audio player availability, and finalized student result. Desktop layout inspected at 1280×900; narrow teacher review and student result layouts were inspected at 390×844 with no horizontal page overflow. No browser console errors/warnings were captured.
- The finalization API and explicit teacher scoring were verified live; the finalization confirmation dialog was not opened in the browser because the existing synthetic live session was already finalized before the browser pass. The adjustment/finalization controls are therefore not fully browser-verified.
- Screenshots were captured/viewed in the browser session; the browser integration did not provide local export paths, so no screenshot files were added to the repository.
- Physical microphone and live M03 microphone workflow remain unverified from M03; the M04 browser pass did not retest assessment creation. No M05 work was started. No research records or real learner information were used.

### M04 limitations

- AI analysis is based on original transcripts; re-analysis specifically against corrected transcript versions is deferred.
- AI recommendations are not grades. The teacher must choose every criterion score and explicitly finalize.
- Demo identity selection remains open and is unsuitable for production or real learner data.

### Remaining manual browser verification

Run `.\scripts\start-dev.ps1` and select Jamie Reyes or Miguel Santos for the unused pitch assessment. Open its instructions, explicitly request microphone access, record/preview/submit a consenting adult answer, and continue until submission. Browser M05 verified teacher Details/Rubric/Conversation, audio playback, explicit finalization confirmation, and the finalized student result. Before a live pitch, still verify a changed criterion score and recalculated teacher total in a fresh review; AI recommendations remain separate. Use only synthetic content and consenting adult audio.

## M05 — End-to-end testing and pitch preparation

**Status: Implemented; PARTIAL verification.** Added `backend/app/db/pitch_demo.py` and `scripts/prepare-pitch-demo.ps1`. Preparation is additive and idempotent. It created published assessment ID 6 without changing the five existing assessments, three sessions, or existing evaluation. A repeat returned the same assessment and created no duplicate session/evaluation. No schema migration was needed.

- Both configured Groq models `openai/gpt-oss-120b` and `whisper-large-v3-turbo` reported available through safe readiness; no credentials were emitted.
- Two synthetic English answers were transcribed live. The initial response produced a relevant follow-up; the follow-up response/transcription/completion request took 3.22 s. The initial request latency was not captured. No physical microphone audio was captured.
- Initial numeric evaluation attempts failed because Groq used ellipses/non-contiguous evidence, which strict validation correctly rejected. Updated the system instruction to require exact contiguous quotes; after restarting the service, actual live attempt 3 passed in 4.44 s. Each of the three criteria received a numeric 4/4 recommendation, excerpts were verified against original transcripts, and the server calculated 12/12. Validation bounds were not weakened.
- Browser review showed saved details, rubric, conversation, AI evidence, and original transcripts. The preserved synthetic audio played in the browser; the control switched to Pause and back. Teacher feedback and an explicit confirmation dialog were used to finalize 12/12. AI recommendation remained distinct. Ana Dela Cruz saw the teacher-approved result and feedback.
- Student result was inspected at default desktop and 390×844. No browser console errors/warnings were captured. Screenshots were visually inspected, but no local export path was available.
- The completed backup is assessment 6, session 4, student Ana Dela Cruz, with live transcripts, generated follow-up, evaluation attempt 3, evidence, and final review. After finalization, the workspace backend was restarted; the teacher review still returned the finalized draft and decision, both protected audio files returned 200, and Ana’s student result remained available. Alembic remained at head.
- Physical microphone recording and the full fresh browser-recording journey remain manual. Browser-driven assessment creation/question-generation flow also remains unverified in M05.

Pitch runbook: [PITCH_DEMO_GUIDE.md](PITCH_DEMO_GUIDE.md).
