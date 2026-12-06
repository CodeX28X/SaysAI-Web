import { AlertCircle, CheckCircle2 } from 'lucide-react'

export function Loading({label='Loading your workspace…'}:{label?:string}) { return <div className="page-state" role="status"><span className="spinner"/>{label}</div> }
export function ErrorNotice({message}:{message:string}) { return <div className="notice notice-error" role="alert"><AlertCircle size={18}/><span>{message}</span></div> }
export function SuccessNotice({message}:{message:string}) { return <div className="notice notice-success" role="status"><CheckCircle2 size={18}/><span>{message}</span></div> }
export function EmptyState({title,description,action}:{title:string;description:string;action?:React.ReactNode}) { return <div className="empty-state"><div className="empty-state-mark">S</div><h2>{title}</h2><p>{description}</p>{action}</div> }
