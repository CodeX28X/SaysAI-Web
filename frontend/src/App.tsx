import { Navigate, Route, Routes } from 'react-router-dom'
import { AppLayout } from './layouts/AppLayout'
import { Placeholder } from './pages/Placeholder'
import { RoleSelect } from './pages/RoleSelect'

export default function App() {
 return <Routes><Route path="/" element={<RoleSelect/>}/><Route path="/teacher" element={<AppLayout role="teacher"/>}><Route index element={<Placeholder kind="teacher-home"/>}/><Route path="assessments" element={<Placeholder kind="teacher-assessments"/>}/><Route path="assessments/new" element={<Placeholder kind="teacher-create"/>}/><Route path="results" element={<Placeholder kind="teacher-results"/>}/></Route><Route path="/student" element={<AppLayout role="student"/>}><Route index element={<Placeholder kind="student-home"/>}/><Route path="assessments" element={<Placeholder kind="student-assessments"/>}/><Route path="assessments/:id/session" element={<Placeholder kind="student-session"/>}/></Route><Route path="*" element={<Navigate to="/" replace/>}/></Routes>
}
