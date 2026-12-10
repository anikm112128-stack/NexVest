import type { Activity, Agent, Dashboard, Evidence, Forecast, Investigation, JudgeFeedInput, JudgeFeedResult, Portfolio } from '../types'

// VITE_API_URL is set in Vercel to the public FastAPI service URL.
// Leaving it empty keeps the local Vite proxy working during development.
const API_BASE_URL = ((import.meta as ImportMeta & { readonly env: { readonly VITE_API_URL?: string } }).env.VITE_API_URL ?? '').trim().replace(/\/+$/, '')

const json = async <T,>(path: string, init?: RequestInit): Promise<T> => {
  const res = await fetch(`${API_BASE_URL}${path}`, { ...init, headers: { 'Content-Type': 'application/json', ...init?.headers } })
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    throw new Error(body?.detail ?? `Service unavailable (${res.status})`)
  }
  return res.json() as Promise<T>
}

export const api = {
  health: () => json<{ status: string; mode: string; database: string }>('/api/health'),
  dashboard: () => json<Dashboard>('/api/dashboard'),
  agents: () => json<Agent[]>('/api/agents'),
  agent: (id: string) => json<Agent & { output?: Record<string, unknown>; activity: Activity[] }>(`/api/agents/${id}`),
  investigations: () => json<Investigation[]>('/api/investigations'),
  investigation: (id: string) => json<Investigation>(`/api/investigations/${id}`),
  startInvestigation: (symbol: string) => json<Investigation>('/api/investigations', { method: 'POST', body: JSON.stringify({ symbol }) }),
  evidence: (id?: string) => json<Evidence[]>(`/api/evidence${id ? `?investigation_id=${encodeURIComponent(id)}` : ''}`),
  forecasts: () => json<Forecast[]>('/api/forecasts'),
  portfolio: () => json<Portfolio>('/api/portfolio'),
  trade: (payload: { symbol: string; side: 'BUY' | 'SELL'; quantity: number; investigation_id: string }) => json<Portfolio>('/api/portfolio/trades', { method: 'POST', body: JSON.stringify(payload) }),
  portfolioConfig: (payload: { initial_capital: number; cash_reserve_pct: number; max_position_pct: number; max_drawdown_pct: number }) => json<Portfolio>('/api/portfolio/config', { method: 'PUT', body: JSON.stringify(payload) }),
  shock: (kind: string, investigation_id?: string) => json<Record<string, unknown>>('/api/market-shock', { method: 'POST', body: JSON.stringify({ kind, investigation_id }) }),
  rumours: () => json<Record<string, unknown>>('/api/rumours'),
  addFeedItem: (payload: JudgeFeedInput) => json<JudgeFeedResult>('/api/feed/items', { method: 'POST', body: JSON.stringify(payload) }),
}

export const wsUrl = (id: string) => {
  if (API_BASE_URL) {
    const backend = new URL(API_BASE_URL)
    backend.protocol = backend.protocol === 'https:' ? 'wss:' : 'ws:'
    return `${backend.origin}/ws/investigations/${encodeURIComponent(id)}`
  }
  return `${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}/ws/investigations/${encodeURIComponent(id)}`
}
export type { Activity }
