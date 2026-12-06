import { useEffect, useState } from 'react'
import { ArrowRight, Plus, Search } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { api, ApiError } from '../services/api'
import type { AssessmentSummary, AttemptSummary, ClassSummary } from '../types/api'
import { EmptyState, ErrorNotice, Loading } from '../components/Feedback'
import { PageTitle } from './TeacherDashboard'
import { StatusBadge } from '../components/StatusBadge'

export function AssessmentsPage() {
  const [items, setItems] = useState<AssessmentSummary[] | null>(null)
  const [classes, setClasses] = useState<ClassSummary[]>([])
  const [error, setError] = useState('')
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('')
  const [classId, setClassId] = useState('')
  useEffect(() => { api.classes().then(setClasses).catch(() => setClasses([])) }, [])
  useEffect(() => {
    const params = new URLSearchParams()
    if (query.trim()) params.set('q', query.trim())
    if (status) params.set('status', status)
    if (classId) params.set('class_id', classId)
    api.assessments(params.toString()).then(setItems).catch(e => setError(e instanceof ApiError ? e.message : 'Could not load assessments.'))
  }, [query, status, classId])
  if (items === null && !error) return <Loading label="Loading assessments…"/>
  return <><PageTitle title="Assessments" eyebrow="ASSESSMENT LIBRARY" description="Create, review, and publish oral assessments for your classes." action={<Link className="button button-primary" to="/teacher/assessments/new"><Plus size={16}/>Create assessment</Link>}/>{error && <ErrorNotice message={error}/>}<section className="filter-bar"><label className="search-field"><Search size={17}/><span className="sr-only">Search assessments</span><input value={query} onChange={event => setQuery(event.target.value)} placeholder="Search title or topic"/></label><label className="filter-select"><span className="sr-only">Filter by status</span><select value={status} onChange={event => setStatus(event.target.value)}><option value="">All statuses</option><option value="draft">Draft</option><option value="published">Published</option></select></label><label className="filter-select"><span className="sr-only">Filter by class</span><select value={classId} onChange={event => setClassId(event.target.value)}><option value="">All classes</option>{classes.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label></section><section className="dashboard-table-panel">{items?.length ? <div className="table-scroll"><table><thead><tr><th>Assessment</th><th>Class</th><th>Status</th><th>Sessions</th><th>Last updated</th><th/></tr></thead><tbody>{items.map(item => <tr key={item.id}><td><strong>{item.title}</strong><span className="cell-subtitle">{item.topic || item.subject_name}</span></td><td>{item.class_name}</td><td><StatusBadge status={item.status}/></td><td>{item.session_count}</td><td>{new Intl.DateTimeFormat('en-PH', { month: 'short', day: 'numeric' }).format(new Date(item.created_at))}</td><td><Link className="button button-outline button-small" to={item.status === 'draft' ? `/teacher/assessments/${item.id}/edit` : `/teacher/assessments/${item.id}`}>{item.status === 'draft' ? 'Edit draft' : 'View sessions'}</Link></td></tr>)}</tbody></table></div> : <EmptyState title={query || status || classId ? 'No matching assessments' : 'No assessments yet'} description={query || status || classId ? 'Try changing your search or filters.' : 'Create a draft, add teacher-approved questions and a rubric, then publish it to an enrolled class.'} action={!query && !status && !classId ? <Link className="button button-primary" to="/teacher/assessments/new"><Plus size={16}/>Create assessment</Link> : undefined}/>}</section></>
}

export function AssessmentAttemptsPage() {
  const { assessmentId } = useParams()
  const [items, setItems] = useState<AttemptSummary[] | null>(null)
  const [title, setTitle] = useState('')
  const [error, setError] = useState('')
  useEffect(() => {
    if (!assessmentId) return
    Promise.all([api.assessment(Number(assessmentId)), api.attempts(Number(assessmentId))]).then(([assessment, attempts]) => { setTitle(assessment.title); setItems(attempts) }).catch(e => setError(e instanceof ApiError ? e.message : 'Could not load assessment sessions.'))
  }, [assessmentId])
  if (error) return <><PageTitle title="Assessment sessions"/><ErrorNotice message={error}/></>
  if (!items) return <Loading label="Loading session records…"/>
  return <><Link className="back-link" to="/teacher/assessments"><ArrowRight className="back-arrow" size={15}/>All assessments</Link><PageTitle title={title} eyebrow="ASSESSMENT RECORDS" description="Review actual submitted sessions, processing status, and finalized teacher decisions."/><section className="dashboard-table-panel">{items.length ? <div className="table-scroll"><table><thead><tr><th>Student</th><th>Grade</th><th>Session status</th><th>Analysis</th><th>Started</th><th/></tr></thead><tbody>{items.map(item => <tr key={item.session_id}><td><strong>{item.student_name}</strong></td><td>Grade {item.grade_level}</td><td><StatusBadge status={item.status}/></td><td>{item.evaluation_status ? <StatusBadge status={item.evaluation_status === 'processing' ? 'analysis_processing' : item.evaluation_status === 'failed' ? 'analysis_failed' : item.evaluation_status}/> : '—'}</td><td>{new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(item.started_at))}</td><td>{['submitted', 'awaiting_review', 'finalized'].includes(item.status) ? <Link className="button button-outline button-small" to={`/teacher/sessions/${item.session_id}/review`}>View details</Link> : 'In progress'}</td></tr>)}</tbody></table></div> : <EmptyState title="No student sessions yet" description="A session appears here after an enrolled student begins this published assessment."/>}</section></>
}
