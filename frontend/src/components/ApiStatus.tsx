import { useEffect, useState } from 'react'
import { getHealth, type HealthStatus } from '../services/api'

export function ApiStatus() {
  const [health, setHealth] = useState<HealthStatus | null>(null)
  const [failed, setFailed] = useState(false)
  useEffect(() => { getHealth().then(setHealth).catch(() => setFailed(true)) }, [])
  return <span className={`api-status ${health ? 'is-online' : ''}`}><i />{health ? `API ${health.status}` : failed ? 'API unavailable' : 'Connecting to API'}</span>
}
