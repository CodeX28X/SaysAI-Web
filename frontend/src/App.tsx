import { Navigate, Route, Routes } from 'react-router-dom'
import { AppLayout } from './layouts/AppLayout'
import { RoleSelect } from './pages/RoleSelect'
import { TeacherDashboardPage } from './pages/TeacherDashboard'
import { ClassesPage, ClassDetailPage } from './pages/Classes'
import { AssessmentsPage, AssessmentAttemptsPage } from './pages/Assessments'
import { AssessmentFormPage } from './pages/AssessmentForm'
import { StudentDashboardPage, StudentAssessmentPage, StudentSessionPage } from './pages/Student'
import { ReviewQueuePage, TeacherReviewPage, StudentResultPage } from './pages/Review'

export default function App() {
  return <Routes><Route path="/" element={<RoleSelect/>}/><Route path="/teacher" element={<AppLayout role="teacher"/>}><Route index element={<TeacherDashboardPage/>}/><Route path="classes" element={<ClassesPage/>}/><Route path="classes/:classId" element={<ClassDetailPage/>}/><Route path="assessments" element={<AssessmentsPage/>}/><Route path="assessments/new" element={<AssessmentFormPage/>}/><Route path="assessments/:assessmentId/edit" element={<AssessmentFormPage/>}/><Route path="assessments/:assessmentId" element={<AssessmentAttemptsPage/>}/><Route path="reviews" element={<ReviewQueuePage/>}/><Route path="sessions/:sessionId/review" element={<TeacherReviewPage/>}/></Route><Route path="/student" element={<AppLayout role="student"/>}><Route index element={<StudentDashboardPage/>}/><Route path="assessments" element={<StudentDashboardPage/>}/><Route path="assessments/:assessmentId" element={<StudentAssessmentPage/>}/><Route path="sessions/:sessionId" element={<StudentSessionPage/>}/><Route path="sessions/:sessionId/result" element={<StudentResultPage/>}/></Route><Route path="*" element={<Navigate to="/" replace/>}/></Routes>
}
