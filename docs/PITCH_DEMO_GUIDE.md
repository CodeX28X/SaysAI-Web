# SaysAI Pitch Demo Guide

**Prepared for December 7, 2026 · localhost demo · fictional identities only**

## Start and readiness

```powershell
cd C:\Development\WebProjects\SaysAI-Web-MVP
.\scripts\start-dev.ps1
```

If the script reports ports 5173 or 8000 already occupied, reuse the SaysAI workspace servers if `http://127.0.0.1:5173` and `http://127.0.0.1:8000/api/health` respond. Check the frontend proxy at `http://127.0.0.1:5173/api/health` and safe provider readiness at `http://127.0.0.1:8000/api/health/providers`. Do not terminate an unknown port owner. Startup safely migrates and seeds additively; it does not reset the database. Keep `backend/data/saysai.db` and `backend/storage/recordings` together.

## Demo identities

- Teacher: **Mara Cruz**
- English 9 students: **Jamie Reyes**, **Ana Dela Cruz**, and **Miguel Santos**
- Filipino 10 students: **Liza Bautista** and **Noah Flores**

Choose identities from the landing-page selector. Demo role switching is intentionally open for localhost and is not production authentication. Use fictional content only.

## Pitch assessment

Prepare or verify the recommended assessment with:

```powershell
.\scripts\prepare-pitch-demo.ps1
```

It upgrades to Alembic head, runs additive baseline seed, then creates the stable-key **PITCH DEMO — Understanding Figurative Language** only if absent. Repeated runs leave the same assessment; no sessions or scores are created by preparation. It is published for English 9 with one initial question, one possible follow-up, six-minute limit, and three criteria of four points each (12 total). Published configuration cannot be edited.

For a fresh run in this database, select **Jamie Reyes** or **Miguel Santos**; both are enrolled in English 9 and have no attempt for this assessment. Ana Dela Cruz has the completed backup attempt. Existing attempts and audio are evidence and must be kept. Starting again resumes an active session; it does not replace completed attempts. If all students have tried it, create and publish a separate assessment instead of editing this one.

## Live demonstration flow

1. Enter as **Mara Cruz**. Show the database-backed teacher dashboard, class selector/classes, and assessment list.
2. Optionally open **Create Assessment**, enter assessment details, plain-text reference content, three rubric criteria/descriptors, and one question. AI question generation is optional and uses Groq; review/edit the suggestion before publishing. Save a draft or review and publish. Published settings are immutable.
3. Switch to an enrolled student with no prior attempt, open the pitch assessment, read the instructions, and start it.
4. Permit microphone access only after the speaker is ready. Check microphone state; record a **consenting adult** answer; stop, preview, then submit. Wait for the actual transcript and next question. The browser retains the preview until upload succeeds.
5. Suggested answer: “Figurative language is a way of expressing ideas using words that have a meaning beyond their literal definition. For example, when someone says a person has a heart of stone, they do not mean the person's heart is actually made of stone. They mean the person is insensitive or lacks compassion. The expression communicates the idea more vividly.”
6. If the system generates a follow-up, answer the question shown in the UI. Give a brief explanation and support it with an example/context clue. Do not assume that any particular follow-up will be generated. Continue until the submission confirmation appears.
7. Switch to **Mara Cruz** → **Results & review** → open the submitted session. Review Details, Rubric Results, and Conversation; play original audio and verify evidence against the original transcript.
8. Enter teacher-confirmed points for every criterion and teacher feedback. Choose **Review & Finalize**, inspect the confirmation dialog, and confirm only after reviewing the evidence. Finalization locks the teacher decision while retaining the separate AI draft.
9. Switch to the same student and choose **View result**. This page shows only the teacher-approved score and feedback.

## Completed backup

The preserved local database contains this real, completed example:

- Assessment: **PITCH DEMO — Understanding Figurative Language** (English 9)
- Student: **Ana Dela Cruz**
- Session: **4**, finalized
- Teacher review: `http://127.0.0.1:5173/teacher/sessions/4/review`
- Student result: `http://127.0.0.1:5173/student/sessions/4/result`

It contains synthetic Windows speech audio, actual Groq Whisper transcripts, one Groq-generated relevant follow-up, and an actual Groq rubric evaluation with verbatim evidence links. Each of three draft scores was 4/4 (server total 12/12); the teacher separately reviewed and finalized 12/12 with feedback. This is a previously completed demonstration, not live processing. Use the result route for the backup walkthrough.

This session ID depends on the current DB. Preserve DB and recordings together; this is not a portable backup/export. A service restart preserved these rows. Never reset/delete the database as a pitch-day shortcut.

## Recovery

- **Microphone absent/denied:** connect/enable the input, check browser site permission for `127.0.0.1`, reload, and choose **Check microphone** again. Retry permission before recording. Automated M05 did not request microphone access or make a physical recording; do the manual check before promising live capture.
- **Upload failure:** keep the page open; the browser preview remains until acceptance. Retry submission or deliberately re-record with speaker agreement.
- **Transcription failure:** original audio is preserved server-side; use **Retry transcription**. An unclear recording is not a zero.
- **Follow-up failure:** use retry question processing; accepted audio/transcript remain stored.
- **Provider unavailable:** check the readiness endpoint; set `GROQ_API_KEY` only in ignored `backend/.env`. Never expose it in frontend variables, screenshots, or logs. There is no fabricated/offline AI mode. Switch to the clearly labeled completed backup and say the results were generated earlier.
- **DB/recording missing:** stop before starting sessions. Restore the matching database and audio directory together.

## Restart and test

Stop only the two SaysAI processes, then from the repo root run `.\scripts\start-dev.ps1`. It applies migrations and additive seed data. Verify the backend health, frontend proxy health, and provider status URLs above. Run `.\scripts\check.ps1` for TypeScript, lint, build, and backend tests.

## Verification and limitations

Verified in M05: health/proxy; configured model readiness; two live synthetic English transcriptions; one real bounded follow-up; session completion; live numeric evaluation and exact evidence; server score arithmetic; teacher review/finalization; student result; browser audio playback; default and 390px student result layout; no console errors/warnings captured. Observed latencies: follow-up response/transcription/completion request 3.22 s and numeric evaluation 4.44 s. The initial answer request timing was not captured. These are point observations, not guarantees.

Unverified: physical microphone capture and a full fresh browser-recording journey; browser-driven new assessment creation and live question-generation walkthrough. Synthetic audio was submitted to the real local API and does not count as a physical mic test. Browser screenshots were inspected but no local export path was available.

Known limits: demo auth is not production auth; local audio is not encrypted at rest; provider latency varies; Filipino/Bisaya recognition is not validated; teacher must confirm AI draft scores; no real student data, cloud deployment, file ingestion, registration, or academic misconduct detection.
