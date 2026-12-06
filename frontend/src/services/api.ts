import type { Assessment, AssessmentDraft, AssessmentSession, AssessmentSummary, AttemptSummary, ClassDetail, ClassSummary, CriterionTeacherDecision, DemoIdentity, DemoRole, QuestionSuggestion, QuestionSuggestionRequest, ResponseWorkflow, ReviewDetail, ReviewSessionSummary, StudentAssignedAssessment, StudentDashboard, StudentFinalResult, TeacherDashboard } from '../types/api'

export type HealthStatus = { name:string; version:string; status:string; environment?:string }

export class ApiError extends Error {
  status: number
  detail: unknown
  constructor(status: number, message: string, detail: unknown) { super(message); this.status = status; this.detail = detail }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  const response = await fetch(path, { ...init, headers, credentials: 'include' })
  if (response.status === 204) return undefined as T
  const payload = await response.json().catch(() => ({})) as { detail?: unknown }
  if (!response.ok) {
    const detail = payload.detail
    const message = typeof detail === 'string'
      ? detail
      : typeof detail === 'object' && detail && 'message' in detail
        ? String((detail as {message: unknown}).message)
        : Array.isArray(detail)
          ? `Check the assessment fields: ${detail.map((item) => {
              const issue = item as {loc?: unknown[]; msg?: unknown}
              const field = Array.isArray(issue.loc) ? issue.loc.filter((part) => part !== 'body').join(' ').replaceAll('_', ' ') : ''
              return field ? `${field}: ${String(issue.msg ?? 'is invalid')}` : String(issue.msg ?? 'One or more fields are invalid.')
            }).join('; ')}.`
          : response.status === 401 ? 'Choose a demo identity to continue.' : response.status === 422 ? 'The assessment needs a few changes before it can be saved.' : `Request failed (${response.status}). Please try again.`
    throw new ApiError(response.status, message, detail)
  }
  return payload as T
}

export async function getHealth(): Promise<HealthStatus> { return request<HealthStatus>('/api/health') }

export const api = {
  health: getHealth,
  identities: () => request<DemoIdentity[]>('/api/demo/identities'),
  identity: () => request<DemoIdentity & {demo_mode:boolean}>('/api/demo/me'),
  chooseIdentity: (role: DemoRole, user_id?: number) => request<DemoIdentity>('/api/demo/session', {method:'POST',body:JSON.stringify({role,user_id})}),
  logout: () => request<void>('/api/demo/session', {method:'DELETE'}),
  teacherDashboard: () => request<TeacherDashboard>('/api/teacher/dashboard'),
  classes: () => request<ClassSummary[]>('/api/teacher/classes'),
  classDetail: (id:number) => request<ClassDetail>(`/api/teacher/classes/${id}`),
  assessments: (query='') => request<AssessmentSummary[]>(`/api/teacher/assessments${query ? `?${query}` : ''}`),
  assessment: (id:number) => request<Assessment>(`/api/teacher/assessments/${id}`),
  saveAssessment: (data:AssessmentDraft, id?:number) => request<Assessment>(id ? `/api/teacher/assessments/${id}` : '/api/teacher/assessments', {method:id?'PUT':'POST',body:JSON.stringify(data)}),
  publishAssessment: (id:number) => request<Assessment>(`/api/teacher/assessments/${id}/publish`, {method:'POST'}),
  attempts: (id:number) => request<AttemptSummary[]>(`/api/teacher/assessments/${id}/attempts`),
  generateQuestion: (data:QuestionSuggestionRequest) => request<QuestionSuggestion>('/api/teacher/question-suggestions',{method:'POST',body:JSON.stringify(data)}),
  studentDashboard: () => request<StudentDashboard>('/api/student/dashboard'),
  studentAssessment: (id:number) => request<StudentAssignedAssessment>(`/api/student/assessments/${id}`),
  startSession: (id:number) => request<AssessmentSession>(`/api/student/assessments/${id}/sessions`, {method:'POST'}),
  session: (id:number) => request<AssessmentSession>(`/api/student/sessions/${id}`),
  submitResponse: (sessionId:number, questionId:number, audio:Blob, duration:number) => { const body=new FormData();body.append('session_question_id',String(questionId));body.append('duration_seconds',String(duration));body.append('audio',audio,`response.${audio.type.includes('ogg')?'ogg':audio.type.includes('mp4')?'mp4':audio.type.includes('wav')?'wav':'webm'}`);return request<ResponseWorkflow>(`/api/student/sessions/${sessionId}/responses`,{method:'POST',body}) },
  retryTranscription: (sessionId:number,responseId:number) => request<ResponseWorkflow>(`/api/student/sessions/${sessionId}/responses/${responseId}/retry-transcription`,{method:'POST'}),
  retryQuestionProcessing: (sessionId:number) => request<ResponseWorkflow>(`/api/student/sessions/${sessionId}/retry-question-processing`,{method:'POST'}),
  reviewSessions: () => request<ReviewSessionSummary[]>('/api/teacher/reviews'),
  reviewSession: (id:number) => request<ReviewDetail>(`/api/teacher/sessions/${id}/review`),
  evaluateSession: (id:number) => request<ReviewDetail>(`/api/teacher/sessions/${id}/evaluation`,{method:'POST'}),
  correctTranscript: (sessionId:number,responseId:number,transcript:string) => request<ReviewDetail>(`/api/teacher/sessions/${sessionId}/responses/${responseId}/transcript`,{method:'PUT',body:JSON.stringify({transcript})}),
  saveReview: (id:number,feedback:string,criteria:CriterionTeacherDecision[]) => request<ReviewDetail>(`/api/teacher/sessions/${id}/review`,{method:'PUT',body:JSON.stringify({feedback,criteria})}),
  finalizeReview: (id:number,feedback:string,criteria:CriterionTeacherDecision[]) => request<ReviewDetail>(`/api/teacher/sessions/${id}/finalize`,{method:'POST',body:JSON.stringify({feedback,criteria})}),
  studentResult: (id:number) => request<StudentFinalResult>(`/api/student/sessions/${id}/result`),
}
