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

**Status: Not started.** Awaiting explicit approval after M02 review.

## M04 — Rubric analysis and teacher review

**Status: Not started.** AI recommendations must remain separate from teacher-confirmed outcomes.

## M05 — End-to-end testing and pitch preparation

**Status: Not started.**
