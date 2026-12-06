import { useCallback, useEffect, useMemo, useState } from 'react'
import { ArrowLeft, Brain, Check, CheckCircle2, Clock3, FileAudio, Save, Sparkles, TriangleAlert } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { api, ApiError } from '../services/api'
import type { CriterionTeacherDecision, ReviewDetail, ReviewResponse, ReviewSessionSummary } from '../types/api'
import { EmptyState, ErrorNotice, Loading } from '../components/Feedback'
import { StatusBadge } from '../components/StatusBadge'
import { PageTitle } from './TeacherDashboard'

const when = (value: string | null | undefined) => value ? new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value)) : 'Not recorded'

export function ReviewQueuePage() {
  const [items, setItems] = useState<ReviewSessionSummary[] | null>(null)
  const [error, setError] = useState('')
  useEffect(() => { api.reviewSessions().then(setItems).catch(e => setError(e instanceof ApiError ? e.message : 'Could not load submitted assessment sessions.')) }, [])
  if (error) return <><PageTitle title="Results & review" eyebrow="TEACHER REVIEW"/><ErrorNotice message={error}/></>
  if (!items) return <Loading label="Loading submitted sessions…"/>
  const pending = items.filter(item => item.session_status !== 'finalized')
  const finalized = items.filter(item => item.session_status === 'finalized')
  const rows = [...pending, ...finalized]
  return <><PageTitle title="Results & review" eyebrow="TEACHER REVIEW" description="Review submitted responses, inspect AI draft recommendations, and make the final teacher decision."/><section className="review-queue-stats"><div><span>Pending analysis</span><strong>{items.filter(item => item.session_status === 'submitted' && item.evaluation_status !== 'draft' && item.evaluation_status !== 'processing').length}</strong></div><div><span>Awaiting your review</span><strong>{items.filter(item => item.session_status === 'awaiting_review').length}</strong></div><div><span>Finalized</span><strong>{finalized.length}</strong></div></section><section className="dashboard-table-panel">{rows.length ? <div className="table-scroll"><table><thead><tr><th>Student</th><th>Assessment</th><th>Class</th><th>Submitted</th><th>Review status</th><th/></tr></thead><tbody>{rows.map(item => <tr key={item.session_id}><td><strong>{item.student_name}</strong><span className="cell-subtitle">Grade {item.grade_level}</span></td><td>{item.assessment_title}<span className="cell-subtitle">{item.subject_name}</span></td><td>{item.class_name}</td><td>{when(item.submitted_at)}</td><td><StatusBadge status={item.session_status === 'submitted' && item.evaluation_status === 'processing' ? 'analysis_processing' : item.session_status === 'submitted' && item.evaluation_status === 'failed' ? 'analysis_failed' : item.session_status}/></td><td><Link className="button button-outline button-small" to={`/teacher/sessions/${item.session_id}/review`}>{item.session_status === 'finalized' ? 'View details' : 'Review session'}</Link></td></tr>)}</tbody></table></div> : <EmptyState title="No submitted assessments yet" description="Submitted student sessions will appear here when they are ready for teacher review."/>}</section></>
}

type ReviewTab = 'details' | 'rubric' | 'conversation'

export function TeacherReviewPage() {
  const { sessionId } = useParams()
  const [review, setReview] = useState<ReviewDetail | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [tab, setTab] = useState<ReviewTab>('details')
  const [busy, setBusy] = useState('')
  const [confirmFinalize, setConfirmFinalize] = useState(false)
  const [scores, setScores] = useState<Record<number, string>>({})
  const [criterionFeedback, setCriterionFeedback] = useState<Record<number, string>>({})
  const [feedback, setFeedback] = useState('')
  const [transcripts, setTranscripts] = useState<Record<number, string>>({})

  const load = useCallback(async () => {
    if (!sessionId) return
    const value = await api.reviewSession(Number(sessionId))
    setReview(value)
    setFeedback(value.final_review?.feedback ?? value.teacher_feedback_draft ?? '')
    setScores(Object.fromEntries(value.criteria.map(item => [item.criterion_id, String(item.teacher_confirmed_points ?? item.ai_recommended_points ?? '')])))
    setCriterionFeedback(Object.fromEntries(value.criteria.map(item => [item.criterion_id, item.teacher_feedback ?? ''])))
    setTranscripts(Object.fromEntries(value.responses.map(item => [item.id, item.transcript_teacher_corrected ?? item.transcript_original ?? ''])))
  }, [sessionId])
  useEffect(() => {
    const timer = window.setTimeout(() => { void load().catch(e => setError(e instanceof ApiError ? e.message : 'Could not load this assessment review.')) }, 0)
    return () => window.clearTimeout(timer)
  }, [load])
  useEffect(() => {
    if (review?.evaluation?.status !== 'processing' || !sessionId) return
    const timer = window.setInterval(() => { void api.reviewSession(Number(sessionId)).then(setReview).catch(() => undefined) }, 2500)
    return () => window.clearInterval(timer)
  }, [review?.evaluation?.status, sessionId])

  const decisions = useMemo<CriterionTeacherDecision[]>(() => review?.criteria.map(item => ({
    criterion_id: item.criterion_id,
    points: scores[item.criterion_id] === '' || scores[item.criterion_id] === undefined ? null : Number(scores[item.criterion_id]),
    feedback: criterionFeedback[item.criterion_id]?.trim() || null,
  })) ?? [], [review, scores, criterionFeedback])
  const completeTeacherScores = Boolean(review?.criteria.length) && decisions.every((item, index) => Number.isInteger(item.points) && item.points! >= 0 && item.points! <= (review?.criteria[index]?.max_points ?? -1))
  const proposedScore = completeTeacherScores ? decisions.reduce((sum, item) => sum + (item.points ?? 0), 0) : null
  const maximumScore = review?.criteria.reduce((sum, item) => sum + item.max_points, 0) ?? 0
  const locked = review?.session_status === 'finalized'

  const runEvaluation = async () => {
    if (!sessionId) return
    setBusy('evaluation'); setError(''); setNotice('')
    try { const result = await api.evaluateSession(Number(sessionId)); setReview(result); setFeedback(result.teacher_feedback_draft ?? ''); setScores(Object.fromEntries(result.criteria.map(item => [item.criterion_id, String(item.teacher_confirmed_points ?? item.ai_recommended_points ?? '')]))); setCriterionFeedback(Object.fromEntries(result.criteria.map(item => [item.criterion_id, item.teacher_feedback ?? '']))) }
    catch (e) { setError(e instanceof ApiError ? e.message : 'AI analysis failed. Your session evidence is preserved. Retry analysis when ready.') }
    finally { setBusy('') }
  }
  const saveDraft = async () => {
    if (!sessionId) return
    setBusy('save'); setError(''); setNotice('')
    try { setReview(await api.saveReview(Number(sessionId), feedback, decisions)); setNotice('Teacher score selections and feedback were saved. The AI draft remains unchanged.') }
    catch (e) { setError(e instanceof ApiError ? e.message : 'Could not save the teacher review draft.') }
    finally { setBusy('') }
  }
  const saveTranscript = async (response: ReviewResponse) => {
    if (!sessionId) return
    setBusy(`transcript-${response.id}`); setError(''); setNotice('')
    try { setReview(await api.correctTranscript(Number(sessionId), response.id, transcripts[response.id] ?? '')); setNotice('Teacher transcript correction saved. The original AI transcript and draft evaluation were preserved.') }
    catch (e) { setError(e instanceof ApiError ? e.message : 'Could not save the transcript correction.') }
    finally { setBusy('') }
  }
  const finalize = async () => {
    if (!sessionId || !completeTeacherScores) return
    setBusy('finalize'); setError('')
    try { setReview(await api.finalizeReview(Number(sessionId), feedback, decisions)); setConfirmFinalize(false); setNotice('Your final teacher decision has been recorded.') }
    catch (e) { setError(e instanceof ApiError ? e.message : 'Could not finalize this review.') }
    finally { setBusy('') }
  }
  const showEvidence = (responseId: number | null) => {
    if (!responseId) return
    setTab('conversation')
    window.setTimeout(() => document.getElementById(`review-response-${responseId}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 80)
  }

  if (error && !review) return <><PageTitle title="Assessment result"/><ErrorNotice message={error}/></>
  if (!review) return <Loading label="Loading teacher review…"/>
  return <>
    <Link className="back-link" to="/teacher/reviews"><ArrowLeft size={15}/>Results & review</Link>
    <div className="review-header-grid"><section className="review-student-header"><div className="avatar review-avatar">{review.student_name.split(/\s+/).map(part => part[0]).slice(0, 2).join('').toUpperCase()}</div><div><div className="eyebrow">{review.subject_name} · GRADE {review.grade_level}</div><h1>{review.student_name}</h1><p>{review.assessment_title} · {review.class_name}</p></div><StatusBadge status={review.session_status}/></section><section className="review-ai-score"><span>AI DRAFT RECOMMENDATION</span><strong>{review.evaluation?.status === 'draft' && review.evaluation.draft_score !== null ? `${review.evaluation.draft_score} / ${review.evaluation.total_points}` : '—'}</strong>{review.evaluation?.percentage !== null && review.evaluation?.percentage !== undefined && <small>{review.evaluation.percentage}% · teacher review required</small>}{review.final_review && <div className="review-final-score"><span>FINAL TEACHER SCORE</span><strong>{review.final_review.final_score} / {review.final_review.total_points}</strong></div>}</section></div>
    {error && <ErrorNotice message={error}/>} {notice && <div className="notice notice-success" role="status"><CheckCircle2 size={17}/>{notice}</div>}
    {review.evaluation?.status === 'processing' && <div className="notice notice-info" role="status"><span className="spinner"/>AI analysis is being prepared. You can review the page when processing finishes.</div>}
    <div className="review-layout"><main className="review-main"><nav className="review-tabs" aria-label="Assessment result tabs">{(['details', 'rubric', 'conversation'] as const).map(item => <button key={item} type="button" className={tab === item ? 'active' : ''} onClick={() => setTab(item)}>{item === 'details' ? 'Details' : item === 'rubric' ? 'Rubric Results' : 'Conversation'}</button>)}</nav>
      {tab === 'details' && <section className="review-tab-panel"><h2>Assessment details</h2><div className="review-detail-grid"><div><span>Title</span><strong>{review.assessment_title}</strong></div><div><span>Topic</span><strong>{review.topic || '—'}</strong></div><div><span>Class & subject</span><strong>{review.class_name} · {review.subject_name}</strong></div><div><span>Session</span><strong>#{review.session_id}</strong></div><div><span>Started</span><strong>{when(review.started_at)}</strong></div><div><span>Submitted</span><strong>{when(review.submitted_at)}</strong></div><div><span>Session duration</span><strong>{review.duration_seconds === null ? '—' : `${Math.floor(review.duration_seconds / 60)}m ${review.duration_seconds % 60}s`}</strong></div></div><h3>Learning objectives</h3><ul className="review-objectives">{review.learning_objectives.map(value => <li key={value}>{value}</li>)}</ul><h3>Student instructions</h3><p className="review-prose">{review.instructions}</p><h3>Reference material</h3><p className="review-prose">{review.reference_material || 'No reference material was attached to this assessment.'}</p></section>}
      {tab === 'rubric' && <section className="review-tab-panel"><div className="review-panel-heading"><div><h2>Rubric results</h2><p>AI recommendations are drafts. Confirm or adjust every criterion using the response evidence.</p></div>{!review.evaluation || review.evaluation.status === 'failed' ? <button className="button button-primary" type="button" onClick={() => void runEvaluation()} disabled={busy === 'evaluation'}><Sparkles size={15}/>{busy === 'evaluation' ? 'Analyzing responses…' : review.evaluation?.status === 'failed' ? 'Retry analysis' : 'Generate analysis'}</button> : null}</div>
        {review.evaluation?.status === 'failed' && <div className="notice notice-error"><TriangleAlert size={17}/><span>{review.evaluation.explanation || 'Analysis could not be completed.'} Response audio and transcripts are preserved. You can retry.</span></div>}
        {review.evaluation?.status === 'processing' && <div className="review-empty-analysis"><span className="spinner"/>Preparing structured rubric recommendations…</div>}
        {!review.evaluation && review.session_status !== 'finalized' && <div className="review-empty-analysis"><Brain size={22}/><span>AI analysis has not been generated. Choose Generate analysis when ready.</span></div>}
        {review.evaluation?.status === 'draft' && <div className="review-evaluation-meta"><span>Draft from {review.evaluation.model_identifier} · {when(review.evaluation.completed_at)}</span><span>Evidence basis: original AI transcripts</span></div>}
        <div className="review-criteria-list">{review.criteria.map(item => <article className="review-criterion" key={item.criterion_id}><div className="review-criterion-heading"><div><span>CRITERION</span><h3>{item.name}</h3><p>{item.description}</p></div><strong>Max {item.max_points}</strong></div>
          {item.insufficient_evidence ? <div className="review-insufficient"><TriangleAlert size={16}/>Insufficient transcript evidence for an AI recommendation. Choose a score based on your review; no zero was inferred.</div> : item.ai_recommended_points !== null && <div className="review-evidence"><div><span>AI DRAFT · {item.ai_recommended_points} / {item.max_points}</span><p>{item.explanation}</p></div><blockquote>{item.transcript_evidence}</blockquote>{item.evidence_response_id && <button className="text-link" type="button" onClick={() => showEvidence(item.evidence_response_id)}>View response evidence <ArrowLeft size={13}/></button>}</div>}
          {item.ai_recommended_points === null && !item.insufficient_evidence && review.evaluation?.status === 'draft' && <div className="review-insufficient">No score recommendation was stored for this criterion.</div>}
          <div className="review-teacher-score"><label><span>Teacher-confirmed score</span><div className="input-with-suffix"><input aria-label={`Teacher score for ${item.name}`} type="number" min={0} max={item.max_points} step={1} value={scores[item.criterion_id] ?? ''} disabled={Boolean(locked)} onChange={event => setScores(current => ({...current, [item.criterion_id]: event.target.value}))}/><span>/ {item.max_points} points</span></div></label><label className="review-feedback-field"><span>Criterion feedback <small>optional</small></span><textarea rows={2} maxLength={1500} value={criterionFeedback[item.criterion_id] ?? ''} disabled={Boolean(locked)} onChange={event => setCriterionFeedback(current => ({...current, [item.criterion_id]: event.target.value}))} placeholder="Add a note for the student"/></label></div>
        </article>)}</div>
        <div className="review-totals"><span>{review.evaluation?.draft_score === null && review.evaluation?.status === 'draft' ? 'AI draft total unavailable while any criterion has insufficient evidence' : `AI draft total: ${review.evaluation?.draft_score ?? '—'} / ${maximumScore}`}</span><strong>Teacher proposed total: {proposedScore === null ? `— / ${maximumScore}` : `${proposedScore} / ${maximumScore}`}</strong></div>
      </section>}
      {tab === 'conversation' && <section className="review-tab-panel"><div className="review-panel-heading"><div><h2>Assessment conversation</h2><p>Original AI transcripts remain preserved. Corrected text is a separate teacher record.</p></div><span className="review-source-badge">AI draft uses original transcripts</span></div><div className="review-conversation">{review.questions.map(question => {const response = review.responses.find(item => item.session_question_id === question.id); return <article className="review-turn" key={question.id} id={response ? `review-response-${response.id}` : undefined}><div className={`review-question-bubble ${question.question_type}`}><span>{question.question_type === 'initial' ? `INITIAL QUESTION ${review.questions.filter(item => item.question_type === 'initial' && item.sequence <= question.sequence).length}` : 'AI FOLLOW-UP'} · {when(question.created_at)}</span><p>{question.question_text}</p></div>{response ? <div className="review-response-block"><div className="review-response-heading"><span className="avatar avatar-small">{review.student_name.split(/\s+/).map(part => part[0]).slice(0, 2).join('').toUpperCase()}</span><strong>Student response</strong><time>{when(response.created_at)}{response.duration_seconds ? ` · ${response.duration_seconds}s` : ''}</time></div>{response.audio_available ? <audio className="review-audio" controls preload="none" src={response.audio_url}>Audio playback is not supported by this browser.</audio> : <div className="review-audio-missing"><FileAudio size={16}/>Original audio is not available in local storage.</div>}<div className="review-transcript original"><span>ORIGINAL AI TRANSCRIPT{response.transcription_language ? ` · ${response.transcription_language}` : ''}</span><p>{response.transcript_original || 'No usable transcript was saved.'}</p></div><label className="review-transcript-editor"><span>Teacher-corrected transcript</span><textarea rows={3} maxLength={12000} value={transcripts[response.id] ?? ''} disabled={Boolean(locked)} onChange={event => setTranscripts(current => ({...current, [response.id]: event.target.value}))}/>{!locked && <button className="button button-outline button-small" type="button" disabled={busy === `transcript-${response.id}`} onClick={() => void saveTranscript(response)}><Save size={14}/>{busy === `transcript-${response.id}` ? 'Saving…' : 'Save correction'}</button>}{response.transcript_corrected_at && <small>Last corrected {when(response.transcript_corrected_at)}</small>}</label></div> : <div className="review-no-response">No response was recorded for this question.</div>}</article>})}</div></section>}
    </main><aside className="review-aside"><section className="review-summary-panel"><h2><Brain size={18}/>AI assessment summary</h2>{review.evaluation?.status === 'draft' ? <div className="review-summary-body"><div className="review-summary-callout">{review.evaluation.explanation}</div><h3>Strengths</h3>{review.evaluation.strengths.length ? <ul>{review.evaluation.strengths.map((item, index) => <li key={index}>{item}</li>)}</ul> : <p>No strengths were recorded.</p>}<h3>Areas for improvement</h3>{review.evaluation.areas_for_improvement.length ? <ul>{review.evaluation.areas_for_improvement.map((item, index) => <li key={index}>{item}</li>)}</ul> : <p>No improvement notes were recorded.</p>}{review.evaluation.insufficient_evidence && <div className="review-insufficient"><TriangleAlert size={15}/>At least one criterion needs teacher judgment due to insufficient evidence.</div>}<span className="review-summary-draft">AI draft · {review.evaluation.model_identifier}</span></div> : <div className="review-summary-pending">{review.evaluation?.status === 'processing' ? <><span className="spinner"/>Analysis is processing.</> : review.evaluation?.status === 'failed' ? 'Analysis is unavailable. Retry from the Rubric Results tab.' : 'No AI summary is available yet.'}</div>}</section>
      {review.final_review ? <section className="review-final-panel"><h2>Final teacher decision</h2><div className="review-final-number">{review.final_review.final_score} <span>/ {review.final_review.total_points}</span></div><p>{review.final_review.percentage}% · {review.final_review.decision}</p><p>{review.final_review.feedback || 'No teacher feedback was provided.'}</p><small>Finalized by {review.final_review.teacher_name} · {when(review.final_review.reviewed_at)}</small></section> : review.evaluation?.status === 'draft' && <section className="review-final-panel"><h2>Final decision</h2><label className="review-feedback-field"><span>Teacher feedback</span><textarea rows={4} maxLength={5000} value={feedback} onChange={event => setFeedback(event.target.value)} placeholder="Share clear, constructive feedback"/></label><div className="review-final-preview"><span>Proposed final score</span><strong>{proposedScore === null ? `Complete all scores · / ${maximumScore}` : `${proposedScore} / ${maximumScore}`}</strong></div><button className="button button-outline review-save-button" type="button" disabled={busy !== '' || Boolean(locked)} onClick={() => void saveDraft()}><Save size={15}/>{busy === 'save' ? 'Saving review…' : 'Save review draft'}</button><button className="button button-primary review-finalize-button" type="button" disabled={!completeTeacherScores || busy !== '' || Boolean(locked)} onClick={() => setConfirmFinalize(true)}><Check size={15}/>Review & Finalize</button><small>Finalization records your decision and locks the assessment result.</small></section>}
    </aside></div>
    {confirmFinalize && <div className="dialog-backdrop" role="presentation" onMouseDown={() => setConfirmFinalize(false)}><section className="dialog" role="dialog" aria-modal="true" aria-labelledby="finalize-title" onMouseDown={event => event.stopPropagation()}><h2 id="finalize-title">Confirm your final assessment decision</h2><p>You are recording the final teacher-approved score for {review.student_name}. SaysAI will preserve the original AI recommendations separately, and the student will see this confirmed result.</p><div className="review-confirm-score">Final score preview <strong>{proposedScore} / {maximumScore} ({maximumScore ? ((proposedScore ?? 0) / maximumScore * 100).toFixed(2) : 0}%)</strong></div><div className="dialog-actions"><button className="button button-outline" type="button" disabled={busy === 'finalize'} onClick={() => setConfirmFinalize(false)}>Continue reviewing</button><button className="button button-primary" type="button" disabled={busy === 'finalize'} onClick={() => void finalize()}><Check size={15}/>{busy === 'finalize' ? 'Finalizing…' : 'Confirm final decision'}</button></div></section></div>}
  </>
}

export function StudentResultPage() {
  const { sessionId } = useParams()
  const [result, setResult] = useState<Awaited<ReturnType<typeof api.studentResult>> | null>(null)
  const [error, setError] = useState('')
  useEffect(() => { if (sessionId) api.studentResult(Number(sessionId)).then(setResult).catch(e => setError(e instanceof ApiError ? e.message : 'Could not load this result.')) }, [sessionId])
  if (error) return <><PageTitle title="Assessment result"/><ErrorNotice message={error}/></>
  if (!result) return <Loading label="Loading your assessment result…"/>
  return <><Link className="back-link" to="/student"><ArrowLeft size={15}/>My assessments</Link><PageTitle title={result.assessment_title} eyebrow="ASSESSMENT RESULT" description={result.finalized ? 'Your teacher reviewed and finalized this result.' : 'Your submission is saved. Your teacher has not finalized a result yet.'}/>{result.finalized ? <section className="student-final-result"><div className="eyebrow">TEACHER-APPROVED RESULT</div><strong className="student-final-score">{result.final_score} <span>/ {result.total_points}</span></strong><div className="student-final-percent">{result.percentage}%</div><StatusBadge status="finalized"/><div className="student-result-feedback"><h2>Teacher feedback</h2><p>{result.feedback || 'No additional feedback was provided.'}</p></div><small>Finalized {when(result.finalized_at)}</small></section> : <section className="student-pending-result"><Clock3 size={24}/><h2>{result.status === 'awaiting_review' ? 'Awaiting teacher review' : 'Submission received'}</h2><p>Your answers are saved. Any preliminary AI analysis is for your teacher only. You will see your result here after your teacher makes the final decision.</p><StatusBadge status={result.status}/></section>}</>
}
