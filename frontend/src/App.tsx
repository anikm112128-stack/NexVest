import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { ArrowRight, Check, ChevronRight, CircleAlert, Play, Presentation, X } from 'lucide-react'
import { Sidebar, type PageId } from './components/Sidebar'
import { Topbar } from './components/Topbar'
import type { Activity as ActivityItem, Agent, Dashboard, Evidence, Forecast, Investigation, JudgeFeedInput, Portfolio } from './types'
import { api, wsUrl } from './services/api'
import { AgentNetworkPage, DashboardPage, EvidencePage, InvestigationsPage, MarketPage, PortfolioPage, PredictionCourtPage, RumourPage, SettingsPage } from './pages'

const pageTitles: Record<PageId, string> = { command: 'Command centre', investigations: 'Investigations', agents: 'Agent network', evidence: 'Evidence graph', rumours: 'Rumour DNA', court: 'Prediction court', market: 'Market intelligence', portfolio: 'Paper portfolio', settings: 'Settings' }
const presentationSteps: { title: string; page: PageId; event?: string }[] = [
  { title: 'Launch the sourced Reliance FY25 case', page: 'investigations', event: 'investigation.started' },
  { title: 'Compare consolidated and standalone results', page: 'agents', event: 'debate.opened' },
  { title: 'Inspect forensic verification and Red Team challenge', page: 'investigations', event: 'agent.completed' },
  { title: 'Trace claims to the issuer disclosure', page: 'evidence', event: 'evidence.added' },
  { title: 'Switch to the labelled synthetic model case', page: 'court', event: 'forecast.recorded' },
  { title: 'Apply a hypothetical market shock', page: 'market', event: 'shock.completed' },
  { title: 'Review the paper risk gate and CIO report', page: 'portfolio', event: 'investigation.completed' },
]

export default function App() {
  const [page, setPage] = useState<PageId>('command')
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [dashboard, setDashboard] = useState<Dashboard | null>(null)
  const [health, setHealth] = useState<{ status: string; mode: string; database: string; llm_provider?: string; agent_mode?: string } | null>(null)
  const [agents, setAgents] = useState<Agent[]>([])
  const [investigations, setInvestigations] = useState<Investigation[]>([])
  const [evidence, setEvidence] = useState<Evidence[]>([])
  const [forecasts, setForecasts] = useState<Forecast[]>([])
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null)
  const [rumours, setRumours] = useState<Record<string, any> | null>(null)
  const [selectedId, setSelectedId] = useState<string>()
  const [streamEvents, setStreamEvents] = useState<ActivityItem[]>([])
  const [streamState, setStreamState] = useState<'disconnected' | 'connecting' | 'connected'>('disconnected')
  const [loading, setLoading] = useState(true)
  const [startBusy, setStartBusy] = useState(false)
  const [tradeBusy, setTradeBusy] = useState(false)
  const [configBusy, setConfigBusy] = useState(false)
  const [shockBusy, setShockBusy] = useState(false)
  const [feedBusy, setFeedBusy] = useState(false)
  const [shockResult, setShockResult] = useState<Record<string, any>>()
  const [toast, setToast] = useState<string>()
  const [presentation, setPresentation] = useState(false)
  const [presentationStep, setPresentationStep] = useState(0)
  const selectedIdRef = useRef<string | undefined>(undefined)
  const refreshInFlightRef = useRef(false)
  const mainRef = useRef<HTMLElement>(null)

  const selected = useMemo(() => investigations.find(item => item.id === selectedId) ?? dashboard?.investigations.find(item => item.id === selectedId), [investigations, dashboard, selectedId])
  const socketEvents = selectedId ? streamEvents.filter(event => event.investigation_id === selectedId) : []
  const backendConnected = health?.status === 'ok'

  useEffect(() => { selectedIdRef.current = selectedId }, [selectedId])
  useEffect(() => { mainRef.current?.focus({ preventScroll: true }) }, [page])

  const refresh = useCallback(async (initial = false) => {
    if (refreshInFlightRef.current) return
    refreshInFlightRef.current = true
    if (initial) setLoading(true)
    try {
      const [h, d, a, i, p] = await Promise.allSettled([api.health(), api.dashboard(), api.agents(), api.investigations(), api.portfolio()])
      if (h.status === 'fulfilled') setHealth(h.value); else setHealth(null)
      if (d.status === 'fulfilled') setDashboard(d.value)
      if (a.status === 'fulfilled') setAgents(a.value)
      if (i.status === 'fulfilled') setInvestigations(i.value)
      if (p.status === 'fulfilled') setPortfolio(p.value)
      if (i.status === 'fulfilled' && i.value.length && !selectedIdRef.current) setSelectedId(i.value[0].id)
    } finally {
      setLoading(false)
      refreshInFlightRef.current = false
    }
  }, [])

  useEffect(() => {
    void refresh(true)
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
    let live = true
    if (page === 'court') void api.forecasts().then(rows => { if (live) setForecasts(rows) }).catch(() => { if (live) setForecasts([]) })
    if (page === 'rumours') void api.rumours().then(data => { if (live) setRumours(data) }).catch(() => { if (live) setRumours(null) })
    return () => { live = false }
  }, [page])

  useEffect(() => {
    setEvidence([])
    if (!selectedId) return
    let live = true
    void api.evidence(selectedId).then(rows => { if (live) setEvidence(rows) }).catch(() => { if (live) setEvidence([]) })
    return () => { live = false }
  }, [selectedId])

  useEffect(() => {
    if (!selectedId || !backendConnected) { setStreamState('disconnected'); return }
    setStreamState('connecting')
    const socket = new WebSocket(wsUrl(selectedId))
    socket.onopen = () => setStreamState('connected')
    socket.onmessage = message => {
      try {
        const event = JSON.parse(message.data) as ActivityItem
        if (event.kind === 'stream.ready') { setStreamState('connected'); return }
        if (event.id) setStreamEvents(previous => previous.some(existing => existing.id === event.id) ? previous : [...previous.slice(-299), event])
        if (event.kind === 'evidence.added' && event.data?.evidence) setEvidence(previous => previous.some(row => row.id === (event.data!.evidence as Evidence).id) ? previous : [...previous, event.data!.evidence as Evidence])
        if (event.kind === 'investigation.completed' || event.kind === 'investigation.failed' || event.kind === 'shock.completed') void refresh(false)
      } catch { /* Ignore malformed frames and keep the connection status visible. */ }
    }
    socket.onerror = () => setStreamState('disconnected')
    socket.onclose = () => setStreamState('disconnected')
    return () => socket.close()
  }, [selectedId, backendConnected, refresh])

  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(undefined), 4200)
    return () => window.clearTimeout(timer)
  }, [toast])

  const startInvestigation = async (symbol = 'NSE:RELIANCE', navigateToWorkspace = true) => {
    if (!backendConnected) { setToast('Backend is offline. Start FastAPI to run an investigation.'); return }
    setStartBusy(true)
    try {
      const item = await api.startInvestigation(symbol)
      setInvestigations(previous => [item, ...previous.filter(existing => existing.id !== item.id)])
      selectedIdRef.current = item.id
      setSelectedId(item.id)
      setStreamEvents([])
      setShockResult(undefined)
      if (navigateToWorkspace) setPage('investigations')
      setToast('Investigation queued. Agent updates are arriving from the backend event stream.')
      window.setTimeout(() => void refresh(false), 450)
    } catch (error) { setToast(error instanceof Error ? error.message : 'Could not start investigation.') }
    finally { setStartBusy(false) }
  }

  const onSearch = (query: string) => {
    const q = query.trim().toUpperCase()
    if (['NVST', 'SIM:NVST', 'NEXVEST', 'NEXVEST DEMO INDUSTRIES'].includes(q)) void startInvestigation('SIM:NVST')
    else if (['RELIANCE', 'RELIANCE INDUSTRIES', 'RELIANCE INDUSTRIES LIMITED', 'NSE:RELIANCE'].includes(q)) void startInvestigation('NSE:RELIANCE')
    else setToast('Live company discovery is unavailable. Try NSE:RELIANCE (historical FY25) or SIM:NVST (synthetic scenario).')
  }

  const doTrade = async (side: 'BUY' | 'SELL', quantity: number) => {
    if (!selected || !Number.isInteger(quantity) || quantity <= 0) { setToast('Select a completed investigation and enter a whole-number quantity.'); return }
    if (selected.data_mode !== 'synthetic_demo' || selected.symbol !== 'SIM:NVST') { setToast('Paper orders are restricted to the fictional SIM:NVST security; the historical Reliance case has no live quote.') ; return }
    setTradeBusy(true)
    try { const next = await api.trade({ symbol: 'SIM:NVST', side, quantity, investigation_id: selected.id }); setPortfolio(next); setToast(`${side} saved to paper portfolio. No broker order was sent.`); void refresh(false) }
    catch (error) { setToast(error instanceof Error ? error.message : 'Paper trade failed.') }
    finally { setTradeBusy(false) }
  }

  const doShock = async (kind: string) => {
    if (!selected) { setToast('Complete an investigation before applying a shock.'); return }
    if (selected.data_mode !== 'synthetic_demo' || selected.symbol !== 'SIM:NVST') { setToast('Market shocks run only on SIM:NVST. Reliance has no connected price-return series.'); return }
    setShockBusy(true)
    try { const result = await api.shock(kind, selected.id); setShockResult(result); setPage('market'); setToast('Simulation completed. A new forecast was appended; the earlier record remains unchanged.'); void refresh(false) }
    catch (error) { setToast(error instanceof Error ? error.message : 'Shock simulation failed.') }
    finally { setShockBusy(false) }
  }

  const addJudgeFeedItem = async (payload: Omit<JudgeFeedInput, 'investigation_id'>) => {
    if (!selected || selected.status !== 'completed') { setToast('Select a completed investigation before adding a judge feed item.'); return }
    setFeedBusy(true)
    try {
      const result = await api.addFeedItem({ ...payload, investigation_id: selected.id })
      setInvestigations(previous => previous.map(item => item.id === selected.id ? { ...item, status: 'running' } : item))
      setToast('Judge item added as untrusted input. Specialist agents are rerunning on the backend.')
      void refresh(false)
      return result
    } catch (error) { setToast(error instanceof Error ? error.message : 'Could not add the judge feed item.') }
    finally { setFeedBusy(false) }
  }

  const saveConfig = async (payload: { initial_capital: number; cash_reserve_pct: number; max_position_pct: number; max_drawdown_pct: number }) => {
    setConfigBusy(true)
    try { const next = await api.portfolioConfig(payload); setPortfolio(next); setToast('Paper portfolio controls saved on the backend.') }
    catch (error) { setToast(error instanceof Error ? error.message : 'Could not save portfolio settings.') }
    finally { setConfigBusy(false) }
  }

  const selectInvestigation = (id: string) => { selectedIdRef.current = id; setSelectedId(id); setStreamEvents([]); setShockResult(undefined) }
  const setRoute = (next: PageId) => { setPage(next); setMobileOpen(false) }
  const runPresenter = () => {
    setPresentation(true)
    setPresentationStep(0)
    void startInvestigation('NSE:RELIANCE')
  }
  const stepDone = (step: typeof presentationSteps[number]) => socketEvents.some(event => event.kind === step.event || (step.event === 'agent.completed' && ['forensic','red_team'].includes(event.agent_id ?? '') && event.kind === 'agent.completed'))
  const nextPresentationStep = () => {
    const next = Math.min(presentationStep + 1, presentationSteps.length - 1)
    setPresentationStep(next)
    setPage(presentationSteps[next].page)
    if (next === 4 && selected?.symbol !== 'SIM:NVST') void startInvestigation('SIM:NVST', false)
    if (next === 5 && selected?.status === 'completed' && !shockResult) void doShock('rbi_rate_hike')
  }

  const currentEvents = socketEvents.length ? socketEvents : selected?.events ?? []
  const currentEvidence = selectedId ? evidence.filter(row => !selected || selected.id === selectedId) : evidence

  return <div className={`app-root ${collapsed ? 'app-collapsed' : ''}`}>
    <a className="skip-link" href="#main-content">Skip to main content</a>
    <Sidebar page={page} setPage={setRoute} collapsed={collapsed} setCollapsed={setCollapsed} mobileOpen={mobileOpen} setMobileOpen={setMobileOpen} />
    <div className="main-stage"><Topbar backend={backendConnected ? 'connected' : 'offline'} onSearch={onSearch} onPresent={runPresenter} onMenu={() => setMobileOpen(true)} onSettings={() => setRoute('settings')} mobileOpen={mobileOpen} notifications={socketEvents.length ? Math.min(socketEvents.length, 9) : 0} />
      <motion.main ref={mainRef} id="main-content" key={page} tabIndex={-1} className="page-transition" aria-label={pageTitles[page]} initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .18, ease: 'easeOut' }}>
        {page === 'command' && <DashboardPage dashboard={dashboard} investigations={investigations} selectedId={selectedId} onSelect={id => { selectInvestigation(id); setPage('investigations') }} onStart={() => void startInvestigation()} loading={loading} onNavigate={setPage} startBusy={startBusy} />}
        {page === 'investigations' && <InvestigationsPage investigations={investigations} selected={selected} evidence={currentEvidence} agents={agents} connected={streamState === 'connected'} onStart={() => void startInvestigation()} onSelect={selectInvestigation} startBusy={startBusy} loading={loading} />}
        {page === 'agents' && <AgentNetworkPage agents={agents} events={currentEvents} connected={streamState === 'connected'} />}
        {page === 'evidence' && <EvidencePage evidence={currentEvidence} selected={selected} />}
        {page === 'rumours' && <RumourPage data={rumours} loading={!rumours} />}
        {page === 'court' && <PredictionCourtPage forecasts={forecasts} investigations={investigations} />}
        {page === 'market' && <MarketPage dashboard={dashboard} selected={selected} result={shockResult} onShock={kind => void doShock(kind)} busy={shockBusy} onFeedItem={item => void addJudgeFeedItem(item)} feedBusy={feedBusy} />}
        {page === 'portfolio' && <Suspense fallback={<div className="empty-inline" role="status">Loading portfolio analytics…</div>}><PortfolioPage portfolio={portfolio} selected={selected} onTrade={(side, qty) => void doTrade(side, qty)} busy={tradeBusy} /></Suspense>}
        {page === 'settings' && <SettingsPage health={health} portfolio={portfolio} onSave={payload => void saveConfig(payload)} busy={configBusy} />}
      </motion.main><footer className="app-footer"><span><span className="status-led amber-led" />SYNTHETIC DEMO DATA · NO LIVE NSE/BSE FEED</span><span>Evidence-led research terminal <i>·</i> Paper trading only</span></footer>
    </div>
    {presentation && <aside className="presentation-dock" aria-label="Competition presentation flow"><div className="presentation-head"><div><span className="eyebrow">COMPETITION FLOW</span><b>Research demonstration</b></div><button type="button" aria-label="Close presenter mode" onClick={() => setPresentation(false)}><X size={16} /></button></div><div className="presentation-progress" role="progressbar" aria-label="Presentation progress" aria-valuemin={1} aria-valuemax={presentationSteps.length} aria-valuenow={presentationStep + 1}><i style={{ width: `${((presentationStep + 1) / presentationSteps.length) * 100}%` }} /></div><div className="presentation-steps">{presentationSteps.map((step, idx) => <button type="button" key={step.title} className={`${idx === presentationStep ? 'present-step-active' : ''} ${stepDone(step) ? 'present-step-done' : ''}`} aria-current={idx === presentationStep ? 'step' : undefined} onClick={() => { setPresentationStep(idx); setPage(step.page); if (idx === 4 && selected?.symbol !== 'SIM:NVST') void startInvestigation('SIM:NVST', false) }}><span>{stepDone(step) ? <Check size={12} /> : String(idx + 1).padStart(2, '0')}</span>{step.title}{idx === presentationStep && <ChevronRight size={13} />}</button>)}</div><div className="presentation-current"><Presentation size={14} /><p>{presentationSteps[presentationStep].title}</p></div><div className="presentation-actions"><button type="button" onClick={() => { setPresentationStep(0); void startInvestigation('NSE:RELIANCE') }}><Play size={13} />Restart case</button><button type="button" className="present-next" onClick={nextPresentationStep}>Next step <ArrowRight size={13} /></button></div></aside>}
    {toast && <div className="toast" role="status"><CircleAlert size={15} /><span>{toast}</span><button onClick={() => setToast(undefined)} aria-label="Dismiss message"><X size={14} /></button></div>}
  </div>
}
