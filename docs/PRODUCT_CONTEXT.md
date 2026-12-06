# Product context

SaysAI is a web-based AI-assisted oral assessment system developed by Central Mindanao University students. Its initial capstone use case is Grades 7–10 language classes at Lantapan National High School. Teachers have limited time to individually examine how learners understand, explain, justify, and reason about academic work.

The planned system structures one-on-one oral assessment through teacher-authored questions, spoken responses, transcription, contextual follow-up questions, and preliminary rubric analysis. It is not an AI-content detector, cheating detector, or autonomous grading system. Teachers hold final academic authority.

## Users and workflows

**Teachers** define objectives, questions, materials, and analytic rubrics; optionally generate question suggestions and approve them; publish stable assessments; review attempts, original audio, original transcripts, AI question sequence, criterion evidence, and draft scores; correct transcripts, adjust/confirm scores, leave feedback, and finalize.

**Students** view assignments and instructions, check microphone access, answer one question at a time by voice, wait for transcription and relevant follow-ups, complete and submit, then view teacher-approved results when available.

**AI processing (future milestone)** validates and preserves original audio; transcribes without overwriting the original transcript; may produce a relevant, clear, non-leading follow-up aligned to the prior response and teacher limits; and prepares evidence-backed rubric drafts for teacher review. Insufficient evidence or unclear audio does not imply a low score.

## M02 implementation and demo limits

The current local MVP seeds fictional teacher Mara Cruz and five fictional students across English 9 and Filipino 10 classes. A published English 9 sample and a Filipino 10 draft are included. The seed is additive and does not create completed attempts, transcripts, rubric scores, or results.

Teachers can create and edit drafts, approve questions and analytic rubric descriptors, review the configuration, and publish. Publication locks the assessment configuration. Rubrics use an unweighted points-based total: the maximum assessment score is the sum of criterion maximum points, and future criterion scores must be bounded by those maxima. Student endpoints return only active-enrollment, published assignments and omit reference material and scoring descriptors.

Students can read the instructions, start or resume an in-progress session, and view its first question. M02 does not capture audio, submit responses, transcribe speech, create follow-ups, score, submit, or finalize an attempt. These states and data boundaries are reserved for subsequent milestones.

Demo role selection is an intentionally open, signed local session for presentation use, not production authentication. Use only fictional identities, sample assessments, and consenting adult voices. Real participant data is prohibited in this demonstration. No Groq credential is needed to start M02 and no live AI results are fabricated.
