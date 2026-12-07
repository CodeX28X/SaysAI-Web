import { useEffect, useState } from 'react'
import { ChevronDown, ClipboardCheck, ClipboardList, GraduationCap, LayoutDashboard, LogOut, Plus, UsersRound } from 'lucide-react'
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { ApiStatus } from '../components/ApiStatus'
import { Loading } from '../components/Feedback'
import { api } from '../services/api'
import type { ClassSummary, DemoIdentity } from '../types/api'

export function AppLayout({role}:{role:'teacher'|'student'}) {
  const navigate=useNavigate(), location=useLocation()
  const [identity,setIdentity]=useState<DemoIdentity|null>(null)
  const [classes,setClasses]=useState<ClassSummary[]>([])
  const [loading,setLoading]=useState(true)
  useEffect(()=>{let active=true; api.identity().then(value=>{if(active)setIdentity(value)}).catch(()=>{if(active)setIdentity(null)}).finally(()=>{if(active)setLoading(false)}); return()=>{active=false}},[])
  useEffect(()=>{if(role==='teacher'&&identity?.role==='teacher')api.classes().then(setClasses).catch(()=>setClasses([]))},[role,identity?.role,identity?.user_id])
  if(loading)return <Loading label="Opening your demo workspace…"/>
  if(!identity || identity.role!==role)return <Navigate to="/" replace state={{requiredRole:role}}/>
  const isTeacher=role==='teacher'
  const activeClassId=location.pathname.match(/\/teacher\/classes\/(\d+)/)?.[1]??''
  const initials=identity.display_name.split(/\s+/).map(part=>part[0]).slice(0,2).join('').toUpperCase()
  return <div className="app-frame"><aside className="sidebar"><Link
  to={isTeacher ? '/teacher' : '/student'}
  className="flex items-center gap-3 px-2 py-4"
>
  <img
    src="/images/saysai-logo.png"
    alt=""
    className="h-12 w-12 object-contain shrink-0"
  />
  <span className="text-[32px] font-bold tracking-tight text-[#00491E]">
    SaysAI
  </span>
</Link>{isTeacher&&<div className="class-switcher"><label htmlFor="class-switch">MY CLASS</label><div className="select-wrap"><select id="class-switch" value={activeClassId} onChange={event=>event.target.value&&navigate(`/teacher/classes/${event.target.value}`)}><option value="">Choose a class</option>{classes.map(item=><option value={item.id} key={item.id}>{item.name}</option>)}</select><ChevronDown size={16}/></div><Link className="sidebar-create" to="/teacher/assessments/new"><Plus size={15}/>Create assessment</Link></div>}<nav className="side-nav" aria-label="Main navigation">{isTeacher?<><NavLink end to="/teacher" className={({isActive})=>`nav-link ${isActive?'active':''}`}><LayoutDashboard size={18}/>Dashboard</NavLink><NavLink to="/teacher/assessments" className={({isActive})=>`nav-link ${isActive?'active':''}`}><ClipboardList size={18}/>Assessments</NavLink><NavLink to="/teacher/reviews" className={({isActive})=>`nav-link ${isActive?'active':''}`}><ClipboardCheck size={18}/>Results & review</NavLink><NavLink to="/teacher/classes" className={({isActive})=>`nav-link ${isActive?'active':''}`}><UsersRound size={18}/>Students & classes</NavLink></>:<><NavLink end to="/student" className={({isActive})=>`nav-link ${isActive?'active':''}`}><LayoutDashboard size={18}/>Dashboard</NavLink><NavLink to="/student/assessments" className={({isActive})=>`nav-link ${isActive?'active':''}`}><GraduationCap size={18}/>My assessments</NavLink></>}</nav><div className="sidebar-bottom"><span className="demo-side-label"><span className="demo-dot"/>LOCAL DEMO MODE</span><ApiStatus/></div></aside><main className="main-area"><header className="topbar"><div className="mobile-brand">
  <div className="flex items-center gap-2">
    <img
      src="/images/saysai-logo.png"
      alt=""
      className="h-8 w-8 object-contain"
    />
    <span className="text-2xl font-bold tracking-tight text-[#00491E]">
      SaysAI
    </span>
  </div>
</div><span className="demo-pill"><span className="demo-dot"/>DEMO ENVIRONMENT</span><div className="profile"><div className="avatar">{initials}</div><div className="profile-copy"><strong>{identity.display_name}</strong><span>{isTeacher?'Teacher':`Grade ${identity.grade_level} student`}</span></div><button aria-label="Switch demo identity" className="switch-role" onClick={()=>navigate('/')}><LogOut size={17}/></button></div></header><div className="content"><Outlet context={{identity,classes}}/></div></main></div>
}
