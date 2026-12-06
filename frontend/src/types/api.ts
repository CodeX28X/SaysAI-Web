export type DemoRole = 'teacher' | 'student'
export interface DemoIdentity { user_id: number; display_name: string; role: DemoRole; grade_level: number | null }
export interface ClassSummary { id: number; name: string; code: string; subject_name: string; subject_language: string; grade_level: number; school_year: string; student_count: number; assessment_count: number }
export interface RosterStudent { user_id: number; display_name: string; learner_code: string; grade_level: number }
export interface AssessmentSummary { id: number; title: string; topic: string; class_id: number; class_name: string; subject_name: string; grade_level: number; status: 'draft' | 'published'; created_at: string; deadline: string | null; session_count: number }
export interface TeacherDashboard { teacher_name: string; class_count: number; student_count: number; total_submissions: number; pending_review: number; published_assessments: number; recent_assessments: AssessmentSummary[] }
export interface ClassDetail extends ClassSummary { students: RosterStudent[]; assessments: AssessmentSummary[] }
export interface QuestionDraft { question_text: string; objective_reference: string | null; source: 'teacher' | 'ai_approved' }
export interface ScoringDescriptor { points: number; description: string }
export interface RubricCriterionDraft { name: string; description: string; max_points: number; scoring_descriptors: ScoringDescriptor[] }
export interface AssessmentDraft { class_id: number; title: string; topic: string; description: string; student_instructions: string; learning_objectives: string[]; reference_material: string; language: string; deadline: string | null; time_limit_minutes: number; max_followups_per_question: number; questions: QuestionDraft[]; rubric_criteria: RubricCriterionDraft[] }
export interface AssessmentQuestion extends QuestionDraft { id: number; sequence: number }
export interface RubricCriterion extends RubricCriterionDraft { id: number; sequence: number }
export interface Assessment extends AssessmentDraft { id: number; class_name: string; subject_name: string; grade_level: number; status: 'draft' | 'published'; created_at: string; updated_at: string; published_at: string | null; questions: AssessmentQuestion[]; rubric_criteria: RubricCriterion[]; total_points: number }
export interface AttemptSummary { session_id: number; student_name: string; grade_level: number; status: string; started_at: string }
export interface StudentAssignedAssessment { id: number; title: string; topic: string; class_name: string; subject_name: string; grade_level: number; teacher_name: string; instructions: string; description: string; learning_objectives: string[]; language: string; time_limit_minutes: number; deadline: string | null; question_count: number; status: 'available' | 'in_progress' | 'processing_failed' | 'closed' | 'submitted' | 'awaiting_review' | 'finalized'; session_id: number | null }
export interface StudentDashboard { student_name: string; grade_level: number; classes: string[]; assessments: StudentAssignedAssessment[] }
export interface SessionQuestion { id: number; sequence: number; question_text: string; question_type: 'initial' | 'follow_up'; initial_question_sequence: number | null }
export interface StudentResponse { id: number; session_question_id: number; transcription_status: 'not_started' | 'processing' | 'complete' | 'failed'; transcript_original: string | null; transcription_language: string | null; duration_seconds: number | null; transcription_error: string | null; advancement_status: 'not_started' | 'processing' | 'complete' | 'failed'; advancement_error: string | null }
export interface AssessmentSession { id: number; assessment_id: number; assessment_title: string; class_name: string; student_name: string; status: 'in_progress' | 'processing_failed' | 'submitted' | 'awaiting_review' | 'finalized'; started_at: string; current_question: SessionQuestion | null; current_response: StudentResponse | null; last_response: StudentResponse | null; question_count: number; completed_initial_questions: number; total_initial_questions: number }
export interface ResponseWorkflow { response: StudentResponse; session: AssessmentSession }
export interface QuestionSuggestionRequest { class_id: number; topic: string; learning_objectives: string[]; language: string; student_instructions: string; reference_material: string; existing_questions: string[] }
export interface QuestionSuggestion { question_text: string; model: string }
export interface ApiErrorPayload { message: string; detail?: unknown; missing?: string[] }
