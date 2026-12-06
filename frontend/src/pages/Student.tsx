import { useEffect, useRef, useState } from 'react'
import { ArrowRight, BookOpenCheck, CalendarDays, Check, Clock3, Headphones, Mic, RotateCcw, Square, Upload } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, ApiError } from '../services/api'
import type { AssessmentSession, ResponseWorkflow, StudentAssignedAssessment, StudentDashboard } from '../types/api'
import { EmptyState, ErrorNotice, Loading } from '../components/Feedback'
import { PageTitle } from './TeacherDashboard'
import { StatusBadge } from '../components/StatusBadge'
import { formatDate } from '../utils/dates'

const MAX_RECORDING_SECONDS = 180
const MAX_AUDIO_BYTES = 15_000_000
const MIME_PREFERENCES = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/ogg', 'audio/mp4']

export function StudentDashboardPage() {
  const [data, setData] = useState<StudentDashboard | null>(null)
  const [error, setError] = useState('')
  useEffect(() => { api.studentDashboard().then(setData).catch(e => setError(e instanceof ApiError ? e.message : 'Could not load your assessments.')) }, [])
  if (error) return <><PageTitle title="Your learning space"/><ErrorNotice message={error}/></>
  if (!data) return <Loading label="Loading your learning space…"/>
  return <>
    <PageTitle title={`Welcome back, ${data.student_name}.`} eyebrow={`GRADE ${data.grade_level} · YOUR LEARNING SPACE`} description="Your teacher-approved oral assessments are here. Take your time and explain your thinking in your own words."/>
    <section className="student-class-strip"><BookOpenCheck size={18}/><span><small>YOUR CLASSES</small><strong>{data.classes.length ? data.classes.join(' · ') : 'No enrolled classes'}</strong></span></section>
    <div className="student-section-heading"><div><h2>Assigned assessments</h2><p>{data.assessments.length} published {data.assessments.length === 1 ? 'assessment' : 'assessments'}</p></div></div>
    {data.assessments.length ? <div className="student-assessment-list">{data.assessments.map(item => <StudentAssessmentCard item={item} key={item.id}/>)}</div> : <EmptyState title="Nothing assigned yet" description="When your teacher publishes an assessment for your class, it will appear here."/>}
  </>
}

function StudentAssessmentCard({ item }: { item: StudentAssignedAssessment }) {
  const navigate = useNavigate()
  const finalized = item.status === 'finalized' && item.session_id !== null
  const closed = item.status === 'closed' || item.status === 'submitted' || item.status === 'awaiting_review' || (item.status === 'finalized' && !finalized)
  return <article className="student-assessment-card"><div className="student-card-main"><div className="student-card-icon"><BookOpenCheck size={21}/></div><div><div className="student-card-subtitle">{item.subject_name} · Grade {item.grade_level}</div><h3>{item.title}</h3><p>{item.topic}</p><div className="student-meta"><span><Clock3 size={14}/>{item.time_limit_minutes} minutes</span><span><CalendarDays size={14}/>{formatDate(item.deadline)}</span><span>{item.question_count} initial {item.question_count === 1 ? 'question' : 'questions'}</span></div></div></div><div className="student-card-action"><StatusBadge status={item.status}/><button className="button button-primary" disabled={closed} onClick={() => navigate(finalized ? `/student/sessions/${item.session_id}/result` : `/student/assessments/${item.id}`)}>{finalized ? 'View result' : item.status === 'submitted' || item.status === 'awaiting_review' ? 'Submitted' : closed ? 'Closed' : item.status === 'in_progress' || item.status === 'processing_failed' ? 'Resume assessment' : 'View instructions'}<ArrowRight size={15}/></button></div></article>
}

export function StudentAssessmentPage() {
  const { assessmentId } = useParams()
  const navigate = useNavigate()
  const [item, setItem] = useState<StudentAssignedAssessment | null>(null)
  const [error, setError] = useState('')
  const [starting, setStarting] = useState(false)
  useEffect(() => { if (assessmentId) api.studentAssessment(Number(assessmentId)).then(setItem).catch(e => setError(e instanceof ApiError ? e.message : 'Could not open this assessment.')) }, [assessmentId])
  if (error) return <><Link className="back-link" to="/student"><ArrowRight className="back-arrow" size={15}/>My assessments</Link><ErrorNotice message={error}/></>
  if (!item) return <Loading label="Loading assessment instructions…"/>
  const start = async () => { setStarting(true); setError(''); try { const session = await api.startSession(item.id); navigate(`/student/sessions/${session.id}`) } catch (e) { setError(e instanceof ApiError ? e.message : 'Could not start this assessment.') } finally { setStarting(false) } }
  return <><Link className="back-link" to="/student"><ArrowRight className="back-arrow" size={15}/>My assessments</Link><div className="instructions-shell"><div className="eyebrow">{item.subject_name.toUpperCase()} · GRADE {item.grade_level}</div><h1>{item.title}</h1><p className="instructions-topic">{item.topic}</p><div className="instruction-meta"><span><Clock3 size={16}/>{item.time_limit_minutes} minute time limit</span><span><CalendarDays size={16}/>{formatDate(item.deadline)}</span><span>Teacher · {item.teacher_name}</span></div><section className="instruction-block"><h2>About this assessment</h2><p>{item.description}</p></section><section className="instruction-block"><h2>Instructions</h2><p>{item.instructions}</p></section><section className="instruction-block"><h2>What you’ll think about</h2><ul className="objective-list">{item.learning_objectives.map((objective, index) => <li key={index}>{objective}</li>)}</ul></section><div className="microphone-note"><Mic size={18}/><div><strong>Your spoken answers are transcribed for the session</strong><p>When you are ready, SaysAI will ask for microphone access. Your original recording is saved securely for your teacher to review. You can listen to each recording before submitting it.</p></div></div>{error && <ErrorNotice message={error}/>}<div className="instruction-actions"><button className="button button-primary" disabled={starting || item.status === 'closed'} onClick={() => void start()}>{starting ? 'Opening your session…' : item.status === 'in_progress' || item.status === 'processing_failed' ? 'Resume assessment' : 'Start assessment'}<ArrowRight size={16}/></button><span>One question at a time · {item.language}</span></div></div></>
}

function MicrophoneRecorder({ session, onWorkflow, onError }: { session: AssessmentSession; onWorkflow: (workflow: ResponseWorkflow) => void; onError: (message: string) => void }) {
  const [micStatus, setMicStatus] = useState<'unchecked' | 'ready' | 'denied' | 'missing' | 'unsupported'>('unchecked')
  const [recording, setRecording] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const [audio, setAudio] = useState<Blob | null>(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [message, setMessage] = useState('')
  const streamRef = useRef<MediaStream | null>(null)
  const recorderRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const elapsedRef = useRef(0)
  const timerRef = useRef<number | null>(null)
  const previewRef = useRef('')

  const stopTracks = () => { streamRef.current?.getTracks().forEach(track => track.stop()); streamRef.current = null }
  const clearAudio = () => { setAudio(null); if (previewRef.current) URL.revokeObjectURL(previewRef.current); previewRef.current = ''; setPreviewUrl('') }
  useEffect(() => () => { if (timerRef.current !== null) window.clearInterval(timerRef.current); const recorder=recorderRef.current;if(recorder?.state==='recording'){recorder.onstop=null;recorder.ondataavailable=null;recorder.onerror=null;recorder.stop()} stopTracks(); if (previewRef.current) URL.revokeObjectURL(previewRef.current) }, [])

  const enableMicrophone = async () => {
    setMessage('')
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') { setMicStatus('unsupported'); setMessage('This browser does not support microphone recording. Try a current version of Chrome or Edge.'); return }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } })
      if (!stream.getAudioTracks().length) { stream.getTracks().forEach(track => track.stop()); setMicStatus('missing'); setMessage('No microphone was found. Connect a microphone and try again.'); return }
      stopTracks()
      streamRef.current = stream
      setMicStatus('ready')
    } catch (error) {
      const name = error instanceof DOMException ? error.name : ''
      if (name === 'NotFoundError' || name === 'DevicesNotFoundError') { setMicStatus('missing'); setMessage('No microphone was found. Connect a microphone and try again.') }
      else if (name === 'NotAllowedError' || name === 'PermissionDeniedError' || name === 'SecurityError') { setMicStatus('denied'); setMessage('Microphone permission was denied. Allow microphone access in the browser and try again.') }
      else { setMicStatus('unsupported'); setMessage('The microphone could not be opened. Check the browser permission and device, then try again.') }
    }
  }

  const stopRecording = () => {
    if (timerRef.current !== null) { window.clearInterval(timerRef.current); timerRef.current = null }
    const recorder = recorderRef.current
    if (recorder?.state === 'recording') recorder.stop()
  }

  const beginRecording = async () => {
    if (!streamRef.current) { await enableMicrophone(); return }
    clearAudio()
    chunksRef.current = []
    elapsedRef.current = 0
    setElapsed(0)
    setMessage('')
    try {
      const mimeType = MIME_PREFERENCES.find(type => MediaRecorder.isTypeSupported(type))
      const recorder = mimeType ? new MediaRecorder(streamRef.current, { mimeType }) : new MediaRecorder(streamRef.current)
      recorderRef.current = recorder
      recorder.ondataavailable = event => { if (event.data.size > 0) chunksRef.current.push(event.data) }
      recorder.onerror = () => { setMessage('Recording stopped unexpectedly. Check your microphone, then record the answer again.'); setRecording(false); stopTracks() }
      recorder.onstop = () => {
        if (timerRef.current !== null) { window.clearInterval(timerRef.current); timerRef.current = null }
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' })
        setRecording(false)
        stopTracks()
        setMicStatus('unchecked')
        if (!blob.size) { setMessage('No audio was captured. Check your microphone and record again.'); return }
        if (blob.size > MAX_AUDIO_BYTES) { setMessage('This recording is larger than the 15 MB limit. Record a shorter answer and try again.'); return }
        setAudio(blob)
        const url=URL.createObjectURL(blob);previewRef.current=url;setPreviewUrl(url)
      }
      recorder.start(250)
      setRecording(true)
      timerRef.current = window.setInterval(() => {
        const next = Math.min(MAX_RECORDING_SECONDS, Math.floor((Date.now() - (recorderRef.current?.state === 'recording' ? startedAtRef.current : Date.now())) / 1000))
        elapsedRef.current = next
        setElapsed(next)
        if (next >= MAX_RECORDING_SECONDS) stopRecording()
      }, 250)
      startedAtRef.current = Date.now()
    } catch {
      setMessage('This browser could not start audio recording. Choose a supported microphone and retry.')
      setRecording(false)
      stopTracks()
    }
  }
  const startedAtRef = useRef(0)

  const submitRecording = async () => {
    if (!audio || !session.current_question) return
    setSubmitting(true)
    setMessage('')
    try {
      const result = await api.submitResponse(session.id, session.current_question.id, audio, Math.max(1, elapsedRef.current))
      clearAudio()
      onWorkflow(result)
    } catch (error) {
      onError(error instanceof ApiError ? error.message : 'The recording could not be uploaded. Your answer is still available here; check the connection and retry.')
    } finally { setSubmitting(false) }
  }

  return <section className="recording-panel" aria-label="Record spoken response">
    <div className="recording-heading"><div className="recording-mark"><Mic size={18}/></div><div><strong>Record your answer</strong><p>Your recording stays in this browser until the server confirms it is saved.</p></div><span className={`mic-status mic-${micStatus}`}>{micStatus === 'ready' ? 'Microphone ready' : micStatus === 'denied' ? 'Permission needed' : micStatus === 'missing' ? 'No microphone' : micStatus === 'unsupported' ? 'Not supported' : 'Microphone not checked'}</span></div>
    {!recording && !audio && <div className="recording-actions">{micStatus !== 'ready' && <button type="button" className="button button-outline" onClick={() => void enableMicrophone()}><Mic size={15}/>Check microphone</button>}<button type="button" className="button button-primary" disabled={micStatus !== 'ready'} onClick={() => void beginRecording()}><Mic size={15}/>Start recording</button></div>}
    {recording && <div className="recording-live"><span className="recording-dot"/><span>Recording</span><strong>{elapsed}s</strong><span className="recording-limit">Up to 3 minutes</span><button type="button" className="button button-outline" onClick={stopRecording}><Square size={14}/>Stop recording</button></div>}
    {audio && !recording && <div className="audio-review"><audio controls src={previewUrl}>Audio preview</audio><div className="recording-actions"><button type="button" className="button button-outline" disabled={submitting} onClick={() => { clearAudio(); setMicStatus('unchecked'); setMessage('Record a new answer when you are ready.') }}><RotateCcw size={14}/>Re-record</button><button type="button" className="button button-primary" disabled={submitting} onClick={() => void submitRecording()}><Upload size={15}/>{submitting ? 'Saving and transcribing…' : 'Submit answer'}</button></div><small>{elapsed} seconds · {Math.ceil(audio.size / 1024)} KB · Review your recording before submitting.</small></div>}
    {message && <p className="recording-message" role="status">{message}</p>}
    <p className="recording-privacy">Your original audio is preserved for teacher review. SaysAI uses its transcript to decide whether a relevant follow-up is appropriate. It does not score your response during this assessment.</p>
  </section>
}

export function StudentSessionPage() {
  const { sessionId } = useParams()
  const [session, setSession] = useState<AssessmentSession | null>(null)
  const [error, setError] = useState('')
  const [processing, setProcessing] = useState(false)
  useEffect(() => { if (sessionId) api.session(Number(sessionId)).then(setSession).catch(e => setError(e instanceof ApiError ? e.message : 'Could not load your saved session.')) }, [sessionId])
  if (error && !session) return <><Link className="back-link" to="/student"><ArrowRight className="back-arrow" size={15}/>My assessments</Link><ErrorNotice message={error}/></>
  if (!session) return <Loading label="Restoring your assessment session…"/>
  const applyWorkflow = (workflow: ResponseWorkflow) => { setSession(workflow.session); setError(''); setProcessing(false) }
  const retryTranscription = async () => { if (!session.current_response) return; setProcessing(true); setError(''); try { applyWorkflow(await api.retryTranscription(session.id, session.current_response.id)) } catch (e) { setError(e instanceof ApiError ? e.message : 'Transcription retry failed. Your original audio remains saved.') } finally { setProcessing(false) } }
  const retryQuestionProcessing = async () => { setProcessing(true); setError(''); try { applyWorkflow(await api.retryQuestionProcessing(session.id)) } catch (e) { setError(e instanceof ApiError ? e.message : 'Question processing could not be retried. Your response remains saved.') } finally { setProcessing(false) } }
  const current = session.current_question
  const currentResponse = session.current_response
  const isDone = session.status === 'submitted' || !current
  return <><Link className="back-link" to={`/student/assessments/${session.assessment_id}`}><ArrowRight className="back-arrow" size={15}/>Assessment instructions</Link><div className="oral-session oral-session-live">
    <div className="oral-session-top"><div><div className="eyebrow">{session.class_name} · {session.student_name}</div><h1>{session.assessment_title}</h1></div><StatusBadge status={session.status}/></div>
    {!isDone && <div className="session-progress"><span>{current.question_type === 'initial' ? `INITIAL QUESTION ${current.initial_question_sequence ?? 1} OF ${session.total_initial_questions}` : `FOLLOW-UP TO QUESTION ${current.initial_question_sequence ?? '—'}`}</span><span>{session.completed_initial_questions} initial {session.completed_initial_questions === 1 ? 'answer' : 'answers'} transcribed</span></div>}
    {isDone ? <section className="session-complete"><div className="completion-icon"><Check size={24}/></div><div className="eyebrow">ASSESSMENT SUBMITTED</div><h2>Your responses are saved.</h2><p>Your teacher will review your work. No AI score or final grade has been created.</p><Link className="button button-primary" to="/student">Return to your assessments <ArrowRight size={15}/></Link></section> : <>
      <section className="question-focus"><div className="question-focus-label">{current.question_type === 'initial' ? 'TEACHER-APPROVED INITIAL QUESTION' : 'FOLLOW-UP QUESTION'}</div><h2>{current.question_text}</h2><p>Take your time. Explain your thinking in your own words. One question is active at a time.</p></section>
      {session.last_response?.transcription_status === 'complete' && session.last_response.id !== currentResponse?.id && <section className="transcript-card"><div className="transcript-title"><Headphones size={16}/><strong>Your previous answer was transcribed</strong><span>{session.last_response.transcription_language ?? 'Language not detected'}</span></div><p>{session.last_response.transcript_original}</p><small>This is an automated transcript of your recording. Your original audio is also saved for your teacher.</small></section>}
      {session.status === 'processing_failed' && currentResponse && <div className="processing-recovery"><strong>{currentResponse.transcription_status === 'failed' ? 'We could not get a clear transcript.' : 'Your answer is saved; question processing needs a retry.'}</strong><p>{currentResponse.transcription_status === 'failed' ? 'Your recording is preserved. An unclear or failed transcript is not treated as a low score.' : 'The saved response will not be uploaded or transcribed again.'}</p>{error && <ErrorNotice message={error}/>}<button type="button" className="button button-primary" disabled={processing} onClick={() => void (currentResponse.transcription_status === 'failed' ? retryTranscription() : retryQuestionProcessing())}><RotateCcw size={15}/>{processing ? 'Retrying…' : currentResponse.transcription_status === 'failed' ? 'Retry transcription' : 'Retry question processing'}</button></div>}
      {session.status === 'in_progress' && !currentResponse && <MicrophoneRecorder session={session} onWorkflow={applyWorkflow} onError={setError}/>}
      {session.status === 'in_progress' && currentResponse?.transcription_status === 'complete' && currentResponse.advancement_status === 'failed' && <div className="processing-recovery"><strong>Your answer is saved and transcribed.</strong><p>Question generation did not finish. Your response is preserved.</p>{error && <ErrorNotice message={error}/>}<button type="button" className="button button-primary" disabled={processing} onClick={() => void retryQuestionProcessing()}><RotateCcw size={15}/>{processing ? 'Retrying…' : 'Retry question processing'}</button></div>}
      {currentResponse?.transcription_status === 'processing' && <div className="processing-recovery"><span className="spinner"/><strong>Transcribing your saved recording…</strong><p>Keep this page open. If processing stops, refresh to restore the session.</p></div>}
      {error && session.status !== 'processing_failed' && <ErrorNotice message={error}/>}
    </>}
    <div className="session-footer"><span><RotateCcw size={15}/>Started {new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(session.started_at))}</span><Link to="/student">Exit for now <ArrowRight size={15}/></Link></div>
  </div></>
}
