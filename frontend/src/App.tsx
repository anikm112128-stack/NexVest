import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { MotionConfig, motion } from 'framer-motion'
import { ArrowRight, Check, ChevronRight, CircleAlert, Play, Presentation, X } from 'lucide-react'
import { Sidebar, type PageId } from './components/Sidebar'
import { Topbar } from './components/Topbar'
import type { Activity as ActivityItem, Agent, Dashboard, Evidence, Forecast, Health, Investigation, JudgeFeedInput, JudgeFeedItem, Portfolio, RumourData, ShockResult } from './types'
import { api, wsUrl } from './services/api'
import { DashboardPage } from './pages/DashboardPage'
import { InvestigationsPage } from './pages/InvestigationsPage'
import { AgentNetworkPage, EvidencePage, PredictionCourtPage, RumourPage } from './pages/IntelligencePages'
import { SettingsPage } from './pages/SettingsPage'
import { MarketPage } from './MarketPage'
import PortfolioPage from './PortfolioPage'

const pageTitles: Record<PageId, string> = { command: 'Command centre', investigations: 'Investigations', agents: 'Agent network', evidence: 'Evidence graph', rumours: 'Rumour DNA', court: 'Prediction court', market: 'Market intelligence', portfolio: 'Paper portfolio', settings: 'Settings' }
const presentationSteps: { title: string; page: PageId; event?: string }[] = [
  { title: 'Launch a research case', page: 'investigations', event: 'investigation.started' },
  { title: 'Watch independent Bull and Bear analysis', page: 'agents', event: 'debate.opened' },
  { title: 'Inspect forensic verification and red-team challenge', page: 'investigations', event: 'agent.completed' },
  { title: 'Trace claims through the Evidence Graph', page: 'evidence', event: 'evidence.added' },
  { title: 'Review the empirical probability forecast', page: 'court', event: 'forecast.recorded' },
  { title: 'Apply a hypothetical market shock', page: 'market', event: 'shock.completed' },
  { title: 'Review the portfolio gate and CIO report', page: 'portfolio', event: 'investigation.completed' },
]

export default function App() {
  const [page, setPage] = useState<PageId>('command')
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [dashboard, setDashboard] = useState<Dashboard | null>(null)
  const [health, setHealth] = useState<Health | null>(null)
  const [agents, setAgents] = useState<Agent[]>([])
  const [investigations, setInvestigations] = useState<Investigation[]>([])
  const [evidence, setEvidence] = useState<Evidence[]>([])
  const [forecasts, setForecasts] = useState<Forecast[]>([])
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null)
  const [rumours, setRumours] = useState<RumourData | null>(null)
  const [selectedId, setSelectedId] = useState<string>()
  const [streamEvents, setStreamEvents] = useState<ActivityItem[]>([])
  const [streamState, setStreamState] = useState<'disconnected' | 'connecting' | 'connected'>('disconnected')
  const [loading, setLoading] = useState(true)
  const [startBusy, setStartBusy] = useState(false)
  const [tradeBusy, setTradeBusy] = useState(false)
  const [configBusy, setConfigBusy] = useState(false)
  const [shockBusy, setShockBusy] = useState(false)
  const [shockResult, setShockResult] = useState<ShockResult>()
  const [feedItems, setFeedItems] = useState<JudgeFeedItem[]>([])
  const [feedBusy, setFeedBusy] = useState(false)
  const [toast, setToast] = useState<string>()
  const [presentation, setPresentation] = useState(false)
  const [presentationStep, setPresentationStep] = useState(0)
  const selectedIdRef = useRef<string | undefined>(undefined)
  const refreshInFlightRef = useRef(false)

  const selected = useMemo(() => investigations.find(item => item.id === selectedId) ?? dashboard?.investigations.find(item => item.id === selectedId), [investigations, dashboard, selectedId])
  const socketEvents = selectedId ? streamEvents.filter(event => event.investigation_id === selectedId) : []
  const backendConnected = health?.status === 'ok'

  useEffect(() => { selectedIdRef.current = selectedId }, [selectedId])

  const refresh = useCallback(async (initial = false) => {
    if (refreshInFlightRef.current) return
    refreshInFlightRef.current = true
    if (initial) setLoading(true)
    try {
      const [h, d, a, i, f, p, r, n] = await Promise.allSettled([api.health(), api.dashboard(), api.agents(), api.investigations(), api.forecasts(), api.portfolio(), api.rumours(), api.feedItems()])
      if (h.status === 'fulfilled') setHealth(h.value); else setHealth(null)
      if (d.status === 'fulfilled') setDashboard(d.value)
      if (a.status === 'fulfilled') setAgents(a.value)
      if (i.status === 'fulfilled') setInvestigations(i.value)
      if (f.status === 'fulfilled') setForecasts(f.value)
      if (p.status === 'fulfilled') setPortfolio(p.value)
      if (r.status === 'fulfilled') setRumours(r.value)
      if (n.status === 'fulfilled') setFeedItems(n.value)
      if (i.status === 'fulfilled' && i.value.length && !selectedIdRef.current) setSelectedId(i.value[0].id)
    } finally {
      setLoading(false)
      refreshInFlightRef.current = false
    }
  }, [])

  useEffect(() => {
    void refresh(true)
    // Poll slowly while the tab is visible and refresh immediately when it is
    // focused again; the WebSocket carries live events in between.
    const refreshWhenVisible = () => { if (document.visibilityState === 'visible') void refresh(false) }
    const timer = window.setInterval(refreshWhenVisible, 30_000)
    document.addEventListener('visibilitychange', refreshWhenVisible)
    window.addEventListener('focus', refreshWhenVisible)
    return () => {
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', refreshWhenVisible)
      window.removeEventListener('focus', refreshWhenVisible)
    }
  }, [refresh])

  useEffect(() => {
    setEvidence([])
    if (!selectedId) return
    let live = true
    void api.evidence(selectedId).then(rows => { if (live) setEvidence(rows) }).catch(() => { if (live) setEvidence([]) })
    return () => { live = false }
  }, [selectedId])

  useEffect(() => {
    if (!selectedId || !backendConnected) { setStreamState('disconnected'); return }
    let live = true
    let socket: WebSocket | undefined
    let retry: number | undefined
    let attempt = 0
    const connect = () => {
      if (!live) return
      setStreamState('connecting')
      socket = new WebSocket(wsUrl(selectedId))
      socket.onopen = () => { attempt = 0; setStreamState('connected') }
      socket.onmessage = message => {
        try {
          const event = JSON.parse(message.data) as ActivityItem
          if (event.kind === 'stream.ready') { setStreamState('connected'); return }
          if (event.id) setStreamEvents(previous => previous.some(existing => existing.id === event.id) ? previous : [...previous.slice(-299), event])
          if (event.kind === 'evidence.added' && event.data?.evidence) setEvidence(previous => previous.some(row => row.id === (event.data!.evidence as Evidence).id) ? previous : [...previous, event.data!.evidence as Evidence])
          if (event.kind === 'investigation.completed' || event.kind === 'investigation.failed' || event.kind === 'shock.completed') void refresh(false)
        } catch { /* Ignore malformed frames and keep the connection status visible. */ }
      }
      socket.onerror = () => socket?.close()
      socket.onclose = () => {
        if (!live) return
        setStreamState('disconnected')
        // Reconnect with exponential backoff so a backend restart never
        // leaves the desk silently offline during a live demo.
        retry = window.setTimeout(connect, Math.min(1000 * 2 ** attempt++, 15_000))
      }
    }
    connect()
    return () => { live = false; if (retry) window.clearTimeout(retry); socket?.close() }
  }, [selectedId, backendConnected, refresh])

  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(undefined), 4200)
    return () => window.clearTimeout(timer)
  }, [toast])

  const startInvestigation = async (symbol = 'SIM:NVST') => {
    if (!backendConnected) { setToast('Backend is offline. Start FastAPI to run an investigation.'); return }
    setStartBusy(true)
    try {
      const item = await api.startInvestigation(symbol)
      setInvestigations(previous => [item, ...previous.filter(existing => existing.id !== item.id)])
      selectedIdRef.current = item.id
      setSelectedId(item.id)
      setStreamEvents([])
      setShockResult(undefined)
      setPage('investigations')
      setToast(symbol === 'SIM:NVST' ? 'Investigation queued. Agent updates are arriving from the backend event stream.' : `Live-market investigation queued for ${symbol}. Agent updates are arriving from the backend event stream.`)
      window.setTimeout(() => void refresh(false), 450)
    } catch (error) { setToast(error instanceof Error ? error.message : 'Could not start investigation.') }
    finally { setStartBusy(false) }
  }

  const onSearch = async (query: string) => {
    const q = query.trim()
    if (!q) return
    try {
      const found = await api.companySearch(q)
      const first = found.results[0]
      if (!first) { setToast(found.message ?? 'No matching Indian equity found.'); return }
      await startInvestigation(first.symbol)
    } catch (error) { setToast(error instanceof Error ? error.message : 'Company lookup failed.') }
  }

  const doTrade = async (side: 'BUY' | 'SELL', quantity: number) => {
    if (!selected || !Number.isInteger(quantity) || quantity <= 0) { setToast('Select a completed investigation and enter a whole-number quantity.'); return }
    setTradeBusy(true)
    try { const next = await api.trade({ symbol: selected.symbol, side, quantity, investigation_id: selected.id }); setPortfolio(next); setToast(`${side} saved to paper portfolio. No broker order was sent.`); void refresh(false) }
    catch (error) { setToast(error instanceof Error ? error.message : 'Paper trade failed.') }
    finally { setTradeBusy(false) }
  }

  const doShock = async (kind: string, severity = 2) => {
    if (!selected) { setToast('Complete an investigation before applying a shock.'); return }
    setShockBusy(true)
    try { const result = await api.shock(kind, selected.id, severity); setShockResult(result); setPage('market'); setToast(kind === 'surprise' ? `Surprise round drawn: ${result.drawn_kind?.replaceAll('_', ' ')}. A new forecast was appended; the earlier record remains unchanged.` : 'Simulation completed. A new forecast was appended; the earlier record remains unchanged.'); void refresh(false) }
    catch (error) { setToast(error instanceof Error ? error.message : 'Shock simulation failed.') }
    finally { setShockBusy(false) }
  }

  const saveConfig = async (payload: { initial_capital: number; cash_reserve_pct: number; max_position_pct: number; max_drawdown_pct: number }) => {
    setConfigBusy(true)
    try { const next = await api.portfolioConfig(payload); setPortfolio(next); setToast('Paper portfolio controls saved on the backend.') }
    catch (error) { setToast(error instanceof Error ? error.message : 'Could not save portfolio settings.') }
    finally { setConfigBusy(false) }
  }

  const submitFeed = async (draft: Omit<JudgeFeedInput, 'investigation_id'>) => {
    if (!selected) { setToast('Select a completed investigation before adding a judge item.'); return }
    setFeedBusy(true)
    try {
      await api.addFeedItem({ ...draft, investigation_id: selected.id })
      setToast('Judge item queued. The backend is reopening the case and will stream its review.')
      void refresh(false)
    } catch (error) { setToast(error instanceof Error ? error.message : 'Could not add the judge feed item.') }
    finally { setFeedBusy(false) }
  }

  const resolveForecast = async (id: string, outcome: 'up' | 'range' | 'down') => {
    try { await api.resolveForecast(id, outcome); setToast('Demo outcome recorded; the Brier score is attached to this forecast.'); void refresh(false) }
    catch (error) { setToast(error instanceof Error ? error.message : 'Could not record the forecast outcome.') }
  }

  const selectInvestigation = (id: string) => { selectedIdRef.current = id; setSelectedId(id); setStreamEvents([]); setShockResult(undefined) }
  const setRoute = (next: PageId) => { setPage(next); setMobileOpen(false) }
  const runPresenter = () => {
    setPresentation(true)
    if (!selected || selected.status === 'failed') { setPresentationStep(0); void startInvestigation('SIM:NVST') }
    else { setPage(presentationSteps[presentationStep].page) }
  }
  const stepDone = (step: typeof presentationSteps[number]) => socketEvents.some(event => event.kind === step.event || (step.event === 'agent.completed' && ['forensic','red_team'].includes(event.agent_id ?? '') && event.kind === 'agent.completed'))
  const nextPresentationStep = () => {
    const next = Math.min(presentationStep + 1, presentationSteps.length - 1)
    setPresentationStep(next)
    setPage(presentationSteps[next].page)
    if (next === 5 && selected?.status === 'completed' && !shockResult) void doShock('rbi_rate_hike')
  }

  const currentEvents = socketEvents.length ? socketEvents : selected?.events ?? []
  const currentEvidence = evidence

  return <MotionConfig reducedMotion="user"><div className={`app-root ${collapsed ? 'app-collapsed' : ''}`}>
    <a className="skip-link" href="#main-content">Skip to main content</a>
    <Sidebar page={page} setPage={setRoute} collapsed={collapsed} setCollapsed={setCollapsed} mobileOpen={mobileOpen} setMobileOpen={setMobileOpen} />
    <div className="main-stage"><Topbar backend={backendConnected ? 'connected' : 'offline'} marketLive={dashboard?.indices_source === 'live_delayed'} events={socketEvents} onSearch={onSearch} onPresent={runPresenter} onMenu={() => setMobileOpen(true)} notifications={socketEvents.length ? Math.min(socketEvents.length, 9) : 0} />
      <motion.main key={page} id="main-content" tabIndex={-1} className="page-transition" aria-label={pageTitles[page]} initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .18, ease: 'easeOut' }}>
        {page === 'command' && <DashboardPage dashboard={dashboard} investigations={investigations} selectedId={selectedId} onSelect={id => { selectInvestigation(id); setPage('investigations') }} onStart={() => void startInvestigation()} loading={loading} onNavigate={setPage} startBusy={startBusy} />}
        {page === 'investigations' && <InvestigationsPage investigations={investigations} selected={selected} evidence={currentEvidence} connected={streamState === 'connected'} onStart={symbol => void startInvestigation(symbol)} onSelect={selectInvestigation} startBusy={startBusy} loading={loading} />}
        {page === 'agents' && <AgentNetworkPage agents={agents} events={currentEvents} connected={streamState === 'connected'} />}
        {page === 'evidence' && <EvidencePage evidence={currentEvidence} selected={selected} />}
        {page === 'rumours' && <RumourPage data={rumours} loading={!rumours} />}
        {page === 'court' && <PredictionCourtPage forecasts={forecasts} onResolve={resolveForecast} />}
        {page === 'market' && <MarketPage selected={selected} result={shockResult} onShock={(kind, severity) => void doShock(kind, severity)} busy={shockBusy} feedItems={feedItems} onFeedSubmit={draft => void submitFeed(draft)} feedBusy={feedBusy} />}
        {page === 'portfolio' && <PortfolioPage portfolio={portfolio} selected={selected} onTrade={(side, qty) => void doTrade(side, qty)} busy={tradeBusy} />}
        {page === 'settings' && <SettingsPage health={health} portfolio={portfolio} onSave={payload => void saveConfig(payload)} busy={configBusy} />}
      </motion.main><footer className="app-footer"><span><span className="status-led amber-led" />{dashboard?.indices_source === 'live_delayed' ? 'DELAYED PUBLIC MARKET DATA · RESEARCH INPUTS LABELLED' : 'SYNTHETIC DEMO DATA · NO LIVE NSE/BSE FEED'}</span><span>Evidence-led research terminal <i>·</i> Paper trading only</span></footer>
    </div>
    {presentation && <aside className="presentation-dock"><div className="presentation-head"><div><span className="eyebrow">COMPETITION FLOW</span><b>Research demonstration</b></div><button aria-label="Close presenter mode" onClick={() => setPresentation(false)}><X size={16} /></button></div><div className="presentation-progress"><i style={{ width: `${((presentationStep + 1) / presentationSteps.length) * 100}%` }} /></div><div className="presentation-steps">{presentationSteps.map((step, idx) => <button key={step.title} className={`${idx === presentationStep ? 'present-step-active' : ''} ${stepDone(step) ? 'present-step-done' : ''}`} onClick={() => { setPresentationStep(idx); setPage(step.page) }}><span>{stepDone(step) ? <Check size={12} /> : String(idx + 1).padStart(2, '0')}</span>{step.title}{idx === presentationStep && <ChevronRight size={13} />}</button>)}</div><div className="presentation-current"><Presentation size={14} /><p>{presentationSteps[presentationStep].title}</p></div><div className="presentation-actions"><button onClick={() => { setPresentationStep(0); void startInvestigation('SIM:NVST') }}><Play size={13} />Restart case</button><button className="present-next" onClick={nextPresentationStep}>Next step <ArrowRight size={13} /></button></div></aside>}
    {toast && <div className="toast" role="status"><CircleAlert size={15} /><span>{toast}</span><button onClick={() => setToast(undefined)} aria-label="Dismiss message"><X size={14} /></button></div>}
  </div></MotionConfig>
}
