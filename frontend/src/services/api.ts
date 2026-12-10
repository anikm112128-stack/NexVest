import type { Activity, Agent, Dashboard, Evidence, EvidenceSearchResult, Forecast, Health, Investigation, JudgeFeedInput, JudgeFeedItem, JudgeFeedResult, ManipulationScanResult, MarketFundamentals, MarketModelOverview, MarketModelPrediction, Portfolio, RumourData, ShockResult } from '../types'

// Optional absolute backend URL (e.g. a deployed FastAPI service). Leaving it
// empty keeps the local Vite proxy working during development.
const API_BASE_URL = (import.meta.env.VITE_API_URL ?? '').trim().replace(/\/+$/, '')
const REQUEST_TIMEOUT_MS = 20_000

const json = async <T,>(path: string, init?: RequestInit): Promise<T> => {
  let res: Response
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init?.headers },
      // Never leave a button stuck on "busy" because the backend stopped answering.
      signal: init?.signal ?? AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    })
  } catch (error) {
    if ((error as { name?: string } | null)?.name === 'TimeoutError') {
      throw new Error('The backend did not respond in time. Check that it is running and try again.')
    }
    throw error
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    throw new Error(body?.detail ?? `Service unavailable (${res.status})`)
  }
  return res.json() as Promise<T>
}

export const api = {
  health: () => json<Health>('/api/health'),
  dashboard: () => json<Dashboard>('/api/dashboard'),
  agents: () => json<Agent[]>('/api/agents'),
  agent: (id: string) => json<Agent & { output?: Record<string, unknown>; activity: Activity[] }>(`/api/agents/${id}`),
  investigations: () => json<Investigation[]>('/api/investigations'),
  investigation: (id: string) => json<Investigation>(`/api/investigations/${id}`),
  startInvestigation: (symbol: string) => json<Investigation>('/api/investigations', { method: 'POST', body: JSON.stringify({ symbol }) }),
  companySearch: (q: string) => json<{ results: Array<{ symbol: string; name: string; exchange: string; sector?: string; data_mode?: string; price?: number; change_pct?: number }>; status: string; message?: string }>(`/api/companies/search?q=${encodeURIComponent(q)}`),
  evidence: (id?: string) => json<Evidence[]>(`/api/evidence${id ? `?investigation_id=${encodeURIComponent(id)}` : ''}`),
  researchSearch: (q: string, investigationId?: string) => json<EvidenceSearchResult>(`/api/research/search?q=${encodeURIComponent(q)}${investigationId ? `&investigation_id=${encodeURIComponent(investigationId)}` : ''}`),
  forecasts: () => json<Forecast[]>('/api/forecasts'),
  resolveForecast: (id: string, outcome: 'up' | 'range' | 'down') => json<Forecast>(`/api/forecasts/${id}/outcome`, { method: 'POST', body: JSON.stringify({ outcome }) }),
  portfolio: () => json<Portfolio>('/api/portfolio'),
  trade: (payload: { symbol: string; side: 'BUY' | 'SELL'; quantity: number; investigation_id: string }) => json<Portfolio>('/api/portfolio/trades', { method: 'POST', body: JSON.stringify(payload) }),
  portfolioConfig: (payload: { initial_capital: number; cash_reserve_pct: number; max_position_pct: number; max_drawdown_pct: number }) => json<Portfolio>('/api/portfolio/config', { method: 'PUT', body: JSON.stringify(payload) }),
  shock: (kind: string, investigation_id?: string, severity = 2) => json<ShockResult>('/api/market-shock', { method: 'POST', body: JSON.stringify({ kind, investigation_id, severity }) }),
  rumours: () => json<RumourData>('/api/rumours'),
  scanManipulation: (text: string) => json<ManipulationScanResult>('/api/verify/manipulation', { method: 'POST', body: JSON.stringify({ text }) }),
  feedItems: () => json<JudgeFeedItem[]>('/api/feed/items'),
  addFeedItem: (payload: JudgeFeedInput) => json<JudgeFeedResult>('/api/feed/items', { method: 'POST', body: JSON.stringify(payload) }),
  marketModel: () => json<MarketModelOverview>('/api/market/model'),
  marketModelPrediction: (symbol: string) => json<MarketModelPrediction>(`/api/market/model/prediction/${encodeURIComponent(symbol)}`),
  marketFundamentals: (symbol: string) => json<MarketFundamentals>(`/api/market/fundamentals/${encodeURIComponent(symbol)}`),
}

export const wsUrl = (id: string) => {
  const encoded = encodeURIComponent(id)
  if (API_BASE_URL) {
    const backend = new URL(API_BASE_URL)
    backend.protocol = backend.protocol === 'https:' ? 'wss:' : 'ws:'
    return `${backend.origin}/ws/investigations/${encoded}`
  }
  return `${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}/ws/investigations/${encoded}`
}
