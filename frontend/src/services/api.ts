export type HealthStatus = { name: string; version: string; status: string; environment: string }

export async function getHealth(): Promise<HealthStatus> {
  const response = await fetch('/api/health')
  if (!response.ok) throw new Error(`API returned ${response.status}`)
  return response.json() as Promise<HealthStatus>
}
