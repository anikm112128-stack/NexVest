import { useState } from 'react'
import { ArrowDownRight, ChevronRight, FileSearch, Info, Landmark, Radio, RefreshCw, Scale, Sparkles, TrendingDown, Zap } from 'lucide-react'
import type { Investigation, JudgeFeedInput, JudgeFeedItem, ShockResult } from './types'
import { DemoTag } from './components/Widgets'
import { JudgeFeedPanel } from './components/JudgeFeedPanel'
import { MarketModelPanel } from './components/MarketModelPanel'

const shockOptions = [
  { id: 'rbi_rate_hike', title: 'RBI rate hike', sub: 'Unexpected policy tightening', icon: Landmark },
  { id: 'crude_spike', title: 'Crude oil spike', sub: 'Input-cost shock', icon: Zap },
  { id: 'earnings_miss', title: 'Earnings miss', sub: 'Major quarterly shortfall', icon: TrendingDown },
  { id: 'market_drawdown', title: 'Broad market drawdown', sub: 'Sudden risk-off event', icon: ArrowDownRight },
  { id: 'regulatory_change', title: 'Regulatory change', sub: 'Adverse sector action', icon: Scale },
]
const severityOptions = [
  { value: 1, label: 'Mild' },
  { value: 2, label: 'Standard' },
  { value: 3, label: 'Severe' },
]

export function MarketPage({ selected, result, onShock, busy, feedItems = [], onFeedSubmit, feedBusy = false }: { selected?: Investigation; result?: ShockResult; onShock: (kind: string, severity?: number) => void; busy: boolean; feedItems?: JudgeFeedItem[]; onFeedSubmit: (draft: Omit<JudgeFeedInput, 'investigation_id'>) => void; feedBusy?: boolean }) {
  const [severity, setSeverity] = useState(2)
  const canRun = Boolean(selected?.forecast) && selected?.status === 'completed'
  return <div className="page-shell">
    <div className="page-heading">
      <div><span className="eyebrow">SCENARIO LAB / STRESS TEST</span><h1>Market intelligence</h1><p>Run a hypothetical shock against the disclosed return sample - or draw a surprise round the way a judge would.</p></div>
      <DemoTag label="SIMULATION ONLY" />
    </div>
    <div className="shock-callout">
      <div className="shock-callout-icon"><Zap size={18} /></div>
      <div><b>Market shock round</b><p>Stress tests append a new forecast record. They never overwrite the earlier issued probability or place a portfolio trade.</p></div>
      <div className="shock-launch">
        <div className="severity-picker" role="group" aria-label="Shock severity">{severityOptions.map(option => <button key={option.value} className={severity === option.value ? 'severity-active' : ''} aria-pressed={severity === option.value} onClick={() => setSeverity(option.value)}>{option.label}</button>)}</div>
        <button className="primary-btn" onClick={() => onShock('surprise', severity)} disabled={busy || !canRun}>{busy ? <RefreshCw size={14} className="spin" /> : <Sparkles size={14} />}Surprise shock</button>
      </div>
    </div>
    <div className="shock-layout">
      <section className="panel shock-select-panel">
        <div className="panel-head"><div><h2>Introduce a scenario</h2><p>Applied as a transparent per-session shift to the return sample.</p></div><span className="tiny-mono">{selected ? selected.symbol : 'NO CASE SELECTED'}</span></div>
        <div className="shock-options">{shockOptions.map(({ id, title, sub, icon: Icon }) => <article className="shock-option" key={id}><div className="shock-option-icon"><Icon size={16} /></div><div><b>{title}</b><small>{sub}</small></div><button onClick={() => onShock(id, severity)} disabled={busy || !canRun}>{busy ? <RefreshCw size={14} className="spin" /> : 'Apply'}<ChevronRight size={13} /></button></article>)}</div>
        {!canRun && <div className="inline-warning"><Info size={14} />Run a complete investigation before applying a scenario.</div>}
      </section>
      <section className="panel shock-result-panel">
        <div className="panel-head"><div><h2>{result?.drawn_kind ? `Surprise round · ${result.drawn_kind.replaceAll('_', ' ')}` : 'Before vs after'}</h2><p>Forecast changes returned by the backend</p></div><span className="tag tag-demo">APPEND-ONLY</span></div>
        {result ? <>
          <div className="before-after"><ForecastColumn title="BEFORE · RECORDED" probabilities={result.before?.probabilities} /><div className="shock-arrow"><ChevronRight size={19} /></div><ForecastColumn title="AFTER · SHOCKED" probabilities={result.after?.probabilities} /></div>
          {result.brief && <div className="shock-brief">
            <div className="shock-brief-head"><span className={`severity-chip severity-${result.brief.severity}`}>{result.brief.severity_label}</span><b>{result.brief.headline}</b></div>
            <ul>{result.brief.plain_language.map(line => <li key={line}>{line}</li>)}</ul>
            <div className="shock-brief-foot"><span>Recommended: {result.brief.recommended_action}</span><small>{result.brief.caveat}</small></div>
          </div>}
          <div className="shock-result-note"><b>{result.after?.shock?.replaceAll('_', ' ') ?? 'Hypothetical shock applied'}</b><p>{result.impact?.model_note ?? result.label}. No observation has changed.</p></div>
        </> : <div className="empty-mini shock-empty"><Zap size={20} /><b>Awaiting a hypothetical shock</b><span>Pick a scenario, or draw a surprise round, to compare distributions side by side.</span></div>}
      </section>
    </div>
    <div className="market-lower-grid">
      <section className="panel">
        <div className="panel-head"><div><h2>Market state</h2><p>Provider availability</p></div><Radio size={15} /></div>
        <div className="provider-status"><span className={`status-led ${selected?.data_mode === 'live_delayed' ? 'green-led' : 'amber-led'}`} /><div><b>{selected?.data_mode === 'live_delayed' ? 'Delayed public price feed in use' : 'Live NSE/BSE feed unavailable'}</b><small>{selected?.data_mode === 'live_delayed' ? 'Unofficial public data, labelled on every quote. Not an exchange feed.' : 'No real-time market, news, or company filing provider is configured.'}</small></div></div>
        <div className="provider-status"><span className="status-led green-led" /><div><b>Research service online</b><small>Backend agents and append-only forecast ledger are available.</small></div></div>
      </section>
      <section className="panel">
        <div className="panel-head"><div><h2>Scenario controls</h2><p>Current investigation</p></div><FileSearch size={15} /></div>
        <div className="selected-case-row"><span className="case-pill">{selected?.symbol ?? 'NONE'}</span><span>{selected?.company ?? 'Select a completed case'}</span><span className={`status-badge status-${selected?.status ?? 'queued'}`}>{selected?.status ?? 'idle'}</span></div>
        <div className="provider-footnote">Portfolio impact uses historical value-at-risk on the disclosed return sample and current paper exposure - not a live risk model.</div>
      </section>
    </div>
    <MarketModelPanel symbol={selected?.symbol} />
    <JudgeFeedPanel items={feedItems} selected={selected} onSubmit={onFeedSubmit} busy={feedBusy} />
  </div>
}

function ForecastColumn({ title, probabilities }: { title: string; probabilities?: { up_5: number; range_5: number; down_5: number } }) {
  return <div className="forecast-column"><span>{title}</span>{probabilities ? <>
    <div><small>RISE ≥ 5%</small><b>{(probabilities.up_5 * 100).toFixed(1)}%</b></div>
    <div><small>WITHIN ±5%</small><b>{(probabilities.range_5 * 100).toFixed(1)}%</b></div>
    <div><small>FALL ≥ 5%</small><b>{(probabilities.down_5 * 100).toFixed(1)}%</b></div>
  </> : <p>Run the case forecast first.</p>}</div>
}
