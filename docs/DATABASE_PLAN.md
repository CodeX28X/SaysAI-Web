# Database plan (M02)

M01 intentionally has no operational database schema. M02 will align SQLAlchemy models and Alembic migrations with the 16-entity operational ERD:

1. User
2. TeacherProfile
3. StudentProfile
4. Subject
5. ClassSection
6. Enrollment
7. Assessment
8. AssessmentQuestion
9. LearningMaterial
10. AssessmentSession
11. SessionQuestion
12. StudentResponse
13. RubricCriterion
14. AIEvaluation
15. RubricScore
16. TeacherReview

Teachers manage class sections; students join through Enrollment; assessments belong to sections and contain initial questions, learning materials, and rubric criteria. Sessions preserve student participation. SessionQuestion stores sequence, parent relationship, and initial/follow-up origin. StudentResponse references protected original audio, original transcript, and metadata. AIEvaluation and criterion RubricScore represent draft analysis and evidence. TeacherReview stores correction, final score decisions, feedback, and finalization separately.

## Integrity decisions

A published assessment's question and rubric configuration must not silently change for active or completed sessions. Use a version/snapshot or immutable published revision referenced by each session; define migration and edit behavior in M02. Original transcript and teacher correction are distinct fields/records. AI scores and teacher-confirmed scores are separate.

Use SQLite for the localhost MVP while keeping SQLAlchemy URL configuration portable to PostgreSQL. Add constraints, ownership scoping, and indexes with model implementation.

## Deferred research entities

`ReferenceTranscript`, `FollowUpQuestionRating`, `EvaluatorAssessmentScore`, and `EvaluatorCriterionScore` are excluded from MVP operations. They may be added later for WER, independent follow-up ratings, ICC, and MAE research.
