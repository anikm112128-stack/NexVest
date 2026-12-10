import { useMemo, useState } from 'react'
import { ReactFlow, Background, Controls, Handle, Position, type Edge, type Node, type NodeProps } from '@xyflow/react'
import { CalendarDays, FileCheck2, FileWarning, Search, ShieldCheck } from 'lucide-react'
import type { Evidence, Forecast } from '../types'
import { DemoTag } from './Widgets'

function GraphNode({ data }: NodeProps) {
  const d = data as unknown as Evidence & { onOpen?: () => void; kindLabel?: string }
  return <button type="button" aria-label={`${d.type ?? 'Evidence'}: ${d.label}; status ${d.status ?? 'recorded'}`} className={`evidence-node ev-${d.type ?? 'agent'} ev-${d.status ?? 'recorded'}`} onClick={d.onOpen}>
    <Handle type="target" position={Position.Left} />
    <span className="ev-type">{d.kindLabel ?? d.type ?? 'entity'}</span><b>{d.label}</b>
    <small>{d.status ? d.status.replace(/_/g, ' ') : 'backend record'}</small>
    <Handle type="source" position={Position.Right} />
  </button>
}
const nodeTypes = { evidence: GraphNode }
const baseNode = (id: string, label: string, type: string, position: { x: number; y: number }): Node => ({ id, type: 'evidence', position, data: { id, label, type, status: 'recorded', kindLabel: type } })

export function EvidenceGraph({ evidence, company = 'NexVest Demo Industries', forecast, report, dataMode = 'synthetic_demo' }: { evidence: Evidence[]; company?: string; forecast?: Forecast; report?: Record<string, any>; dataMode?: 'synthetic_demo' | 'historical_snapshot' }) {
  const [selected, setSelected] = useState<Evidence | null>(null)
  const [kind, setKind] = useState('all')
  const [status, setStatus] = useState('all')
  const [agent, setAgent] = useState('all')
  const [query, setQuery] = useState('')
  const filtered = evidence.filter(item => (kind === 'all' || item.type === kind) && (status === 'all' || item.status === status) && (agent === 'all' || (item.agent ?? 'research') === agent) && `${item.label} ${item.detail} ${item.source}`.toLowerCase().includes(query.toLowerCase()))
  const idKey = filtered.map(item => item.id).join('|')
  const nodes = useMemo<Node[]>(() => {
    if (!evidence.length || !filtered.length) return []
    const list: Node[] = [
      { id: 'company', type: 'default', position: { x: 515, y: 205 }, data: { label: company }, style: { background: '#151c2a', border: '1px solid #5b8cff', color: '#e8edfa', fontSize: 12, padding: '14px 18px', borderRadius: 3, width: 205, textAlign: 'center' } },
    ]
    filtered.forEach((item, idx) => {
      const left = idx % 2 === 0
      const row = Math.floor(idx / 2)
      const y = 20 + row * 125
      list.push({ id: item.id, type: 'evidence', position: { x: left ? 45 : 800, y }, data: { ...item, onOpen: () => setSelected(item) } })
      list.push({ id: `source-${item.id}`, type: 'default', position: { x: left ? 285 : 1045, y: y + 14 }, data: { label: `SOURCE · ${item.source.split('·')[0].trim()}` }, style: { background: '#111925', border: '1px solid #334156', color: '#aeb9cc', fontSize: 9, padding: 9, borderRadius: 3, width: 165 } })
    })
    const supplemental = [
      { id: 'agent-research', label: 'Research Agent', type: 'agent', position: { x: 260, y: 478 } },
      { id: 'agent-forensic', label: 'Forensic Analyst', type: 'agent', position: { x: 485, y: 478 } },
      { id: 'agent-red', label: 'Red Team', type: 'agent', position: { x: 710, y: 478 } },
    ]
    supplemental.forEach(item => list.push({ ...baseNode(item.id, item.label, item.type, item.position), data: { id: item.id, label: item.label, type: item.type, kindLabel: item.type, status: 'recorded' } }))
    if (forecast) {
      const relative = forecast.benchmark_probabilities
      const forecastText = relative ? `Beat NIFTY ${Math.round(relative.beat_index * 100)}% · track ${Math.round(relative.track_index * 100)}% · trail ${Math.round(relative.lag_index * 100)}%` : `Rise ${Math.round(forecast.probabilities.up_5 * 100)}% · range ${Math.round(forecast.probabilities.range_5 * 100)}% · fall ${Math.round(forecast.probabilities.down_5 * 100)}%`
      list.push({ id: 'dataset-forecast', type: 'default', position: { x: 930, y: 340 }, data: { label: 'demo_returns.csv · 50 synthetic pairs' }, style: { background: '#111925', border: '1px solid #334156', color: '#aeb9cc', fontSize: 9, padding: 9, borderRadius: 3, width: 205 } })
      list.push({ ...baseNode('forecast', forecastText, 'forecast', { x: 935, y: 478 }), style: { background: '#151e30', border: '1px solid #496398', color: '#c8d8f8', padding: 10, width: 215 }, data: { id: 'forecast', label: `Empirical forecast · ${forecast.horizon_days} sessions`, type: 'forecast', kindLabel: 'forecast', status: forecast.data_mode } })
    }
    if (report) {
      list.push({ ...baseNode('cio', 'Chief Intelligence Officer', 'agent', { x: 1200, y: 478 }), style: { background: '#182338', border: '1px solid #526da0', color: '#c4d5f7', padding: 10, width: 190 }, data: { id: 'cio', label: 'Chief Intelligence Officer', type: 'agent', kindLabel: 'agent', status: 'evidence gated' } })
      list.push({ ...baseNode('conclusion', String(report.decision ?? 'Research conclusion'), 'conclusion', { x: 1440, y: 478 }), style: { background: '#211e17', border: '1px solid #73603a', color: '#e0c680', padding: 10, width: 190 }, data: { id: 'conclusion', label: String(report.decision ?? 'Research conclusion'), type: 'conclusion', kindLabel: 'decision', status: 'primary-source gate' } })
    }
    return list
  }, [idKey, company, forecast?.id, report?.decision])
  const edges = useMemo<Edge[]>(() => {
    const links: Edge[] = filtered.flatMap((item, idx) => {
      return [
        { id: `company-${item.id}`, source: 'company', target: item.id, label: item.type === 'risk' ? 'CHALLENGES' : item.type === 'rumour' ? 'UNVERIFIED CLAIM' : 'OBSERVED IN', style: { stroke: item.type === 'risk' ? '#f05b68' : '#526789' }, labelStyle: { fill: '#8d9ab0', fontSize: 8 }, labelBgStyle: { fill: '#101521' }, labelBgPadding: [4, 2], type: 'smoothstep' },
        { id: `source-link-${item.id}`, source: item.id, target: `source-${item.id}`, label: 'DERIVED FROM', style: { stroke: '#34445e' }, labelStyle: { fill: '#748198', fontSize: 7 }, labelBgStyle: { fill: '#101521' }, labelBgPadding: [3, 2], type: 'smoothstep' },
        { id: `research-link-${item.id}`, source: 'agent-research', target: item.id, label: 'COLLECTED', style: { stroke: '#35496c' }, labelStyle: { fill: '#7187ad', fontSize: 7 }, type: 'smoothstep' },
        ...(report?.forensic ? [{ id: `forensic-link-${item.id}`, source: 'agent-forensic', target: item.id, label: 'REVIEWED', style: { stroke: '#526548' }, labelStyle: { fill: '#96a77c', fontSize: 7 }, type: 'smoothstep' } as Edge] : []),
        ...(item.type === 'rumour' && report?.red_team ? [{ id: `red-link-${item.id}`, source: 'agent-red', target: item.id, label: 'CHALLENGED', style: { stroke: '#795246' }, labelStyle: { fill: '#c4937e', fontSize: 7 }, type: 'smoothstep' } as Edge] : []),
      ]
    })
    if (forecast) {
      links.push({ id: 'company-forecast', source: 'company', target: 'forecast', label: 'FORECASTS', style: { stroke: '#5273b0' }, labelStyle: { fill: '#88a4dc', fontSize: 8 }, type: 'smoothstep' })
      links.push({ id: 'dataset-forecast-link', source: 'dataset-forecast', target: 'forecast', label: 'SAMPLE DATA', style: { stroke: '#34445e' }, labelStyle: { fill: '#748198', fontSize: 7 }, type: 'smoothstep' })
    }
    if (forecast && report) links.push({ id: 'forecast-cio', source: 'forecast', target: 'cio', label: 'INFORMS', style: { stroke: '#5273b0' }, labelStyle: { fill: '#88a4dc', fontSize: 8 }, type: 'smoothstep' })
    if (report) links.push({ id: 'cio-decision', source: 'cio', target: 'conclusion', label: 'EVIDENCE GATE', style: { stroke: '#7b6944' }, labelStyle: { fill: '#d1b873', fontSize: 8 }, type: 'smoothstep' })
    return links
  }, [idKey, forecast?.id, report?.decision, Boolean(report?.forensic), Boolean(report?.red_team)])
  const kinds = [...new Set(evidence.map(item => item.type))]
  const statuses = [...new Set(evidence.map(item => item.status))]
  const agents = [...new Set(evidence.map(item => item.agent ?? 'research'))]
  return <div className="page-shell"><div className="page-heading"><div><span className="eyebrow">TRACEABILITY / PROVENANCE</span><h1>Evidence graph</h1><p>Claims stay connected to source records, agent reviews, forecasts, and the final decision.</p></div><DemoTag label={dataMode === 'historical_snapshot' ? 'HISTORICAL FY25 SOURCES' : 'SYNTHETIC EVIDENCE'} /></div>
    <section className="panel evidence-panel"><div className="graph-toolbar"><div className="graph-toolbar-copy"><b>{company}</b><span>{filtered.length} evidence records · {dataMode === 'historical_snapshot' ? 'issuer disclosure snapshot' : 'synthetic demo records'}</span></div><div className="graph-controls"><label className="graph-search"><Search size={14} aria-hidden="true" /><input aria-label="Filter graph evidence" placeholder="Filter evidence" value={query} onChange={e => setQuery(e.target.value)} /></label><select aria-label="Filter evidence type" value={kind} onChange={e => setKind(e.target.value)}><option value="all">All types</option>{kinds.map(value => <option key={value} value={value}>{value}</option>)}</select><select aria-label="Filter verification status" value={status} onChange={e => setStatus(e.target.value)}><option value="all">All statuses</option>{statuses.map(value => <option key={value} value={value}>{value.replace(/_/g, ' ')}</option>)}</select><select aria-label="Filter evidence agent" value={agent} onChange={e => setAgent(e.target.value)}><option value="all">All agents</option>{agents.map(value => <option key={value} value={value}>{value}</option>)}</select></div></div>
      <div className="evidence-flow">{nodes.length ? <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} fitView fitViewOptions={{ padding: .18 }} minZoom={.28} maxZoom={1.2} proOptions={{ hideAttribution: true }} onNodeClick={(_, node) => { const record = evidence.find(item => item.id === node.id); if (record) setSelected(record) }}><Background color="#263247" gap={22} size={1} /><Controls showInteractive={false} /></ReactFlow> : <div className="graph-empty"><FileWarning size={22} /><b>No evidence records</b><p>Start an investigation to build an evidence graph from its backend outputs.</p></div>}</div>
      <div className="flow-legend evidence-legend"><span><i className="legend-dot blue-dot" />Entity / claim</span><span><i className="legend-dot" />Source record</span><span><i className="legend-dot green-dot" />Agent review</span><span><ShieldCheck size={12} />Internal check only ≠ official verification</span></div>
    </section>
    {selected && <section className="panel selected-evidence" aria-live="polite"><div className="selected-evidence-head"><div><span className="eyebrow">SELECTED EVIDENCE / {selected.type.toUpperCase()}</span><h2>{selected.label}</h2></div><span className="verify-tag">{selected.status.replace(/_/g, ' ')}</span></div><p>{selected.detail}</p><div className="evidence-meta"><span><FileCheck2 size={14} />{selected.source}</span><span><CalendarDays size={14} />{selected.date}</span><span>Agent · {selected.agent ?? 'Research Agent'}</span></div>{selected.source_url && <a className="source-link" href={selected.source_url} target="_blank" rel="noreferrer">Open original source ↗</a>}</section>}
  </div>
}
