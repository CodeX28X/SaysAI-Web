# Implementation plan

| Milestone | Scope | Status |
|---|---|---|
| M01 | Project foundation, docs, demo role shells, API health, automation | In progress |
| M02 | Database, assessment management, teacher/student workflows | Not started; requires approval |
| M03 | Browser audio recording, transcription, adaptive questions | Not started |
| M04 | Rubric draft analysis and teacher review | Not started |
| M05 | End-to-end validation, refinement, pitch preparation | Not started |

## M01 boundaries

Deliver a runnable React/Vite frontend and FastAPI backend on localhost; reusable visual primitives; demo role selection and clearly marked teacher/student placeholders; health connectivity; reproducible setup/start/check scripts; data protection defaults; product and architecture documentation. No database models, real authentication, assessment CRUD, recording, provider calls, generated questions, or scoring are part of M01.

## M02 direction

Implement the 16 operational entities and immutable published-assessment basis described in `DATABASE_PLAN.md`. Add fictional seeded demo users and server-side role/ownership checks. Build teacher assessment authoring and student assignment views. Preserve approval of AI-suggested initial questions as a teacher action.
