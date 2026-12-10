import { useMemo, useState } from 'react'
import { ReactFlow, Background, Controls, Handle, Position, type Edge, type Node, type NodeProps } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { Activity, ArrowRight, BrainCircuit, Check, Clock3, Cpu, FileText, ShieldAlert, X } from 'lucide-react'
import type { Activity as ActivityItem, Agent, AgentOutput } from '../types'
import { DemoTag } from './Widgets'

const iconFor: Record<string, typeof Cpu> = { cio: BrainCircuit, research: FileText, bull: ArrowRight, bear: ShieldAlert, forensic: Check, red_team: ShieldAlert, forecast: Activity, portfolio: Clock3 }
const outputText = (value?: string | AgentOutput) => {
  if (!value) return ''
  if (typeof value === 'string') return value
  return [value.finding, value.rationale, ...(value.limitations ?? []).map(item => `Limit · ${item}`)].filter(Boolean).join('\n\n')
}
type AgentNodeData = Agent & { active: boolean; task: string; onSelect: () => void }
function AgentNode({ data }: NodeProps) {
  const d = data as unknown as AgentNodeData
  const Icon = iconFor[d.id] ?? Cpu
  return <button className={`agent-node ${d.active ? 'agent-node-active' : ''} agent-${d.status}`} onClick={d.onSelect}>
    <Handle type="target" position={Position.Top} />
    <div className="agent-node-head"><span className="agent-node-icon"><Icon size={16} /></span><span className={`status-led ${d.status === 'working' ? 'amber-led' : d.status === 'complete' ? 'green-led' : ''}`} /></div>
    <b>{d.name}</b><small>{d.role}</small><span className="agent-node-task">{d.task}</span>
    <Handle type="source" position={Position.Bottom} />
  </button>
}
const nodeTypes = { agent: AgentNode }
const places: Record<string, { x: number; y: number }> = { research: { x: 60, y: 25 }, bull: { x: 60, y: 230 }, bear: { x: 60, y: 435 }, cio: { x: 425, y: 230 }, forensic: { x: 425, y: 15 }, red_team: { x: 790, y: 15 }, forecast: { x: 790, y: 230 }, portfolio: { x: 790, y: 435 } }
const links = [['cio', 'research'], ['research', 'bull'], ['research', 'bear'], ['bull', 'forensic'], ['bear', 'forensic'], ['forensic', 'red_team'], ['red_team', 'forecast'], ['forecast', 'portfolio'], ['portfolio', 'cio']]

export function AgentNetwork({ agents, events, connected }: { agents: Agent[]; events: ActivityItem[]; connected: boolean }) {
  const [selected, setSelected] = useState<string | null>(null)
  const agentMap = useMemo(() => Object.fromEntries(agents.map(a => [a.id, a])), [agents])
  const latestPerAgent = useMemo(() => {
    const latest = new Map<string, ActivityItem>()
    for (const event of events) if (event.agent_id && ['agent.started', 'agent.completed', 'agent.failed'].includes(event.kind)) latest.set(event.agent_id, event)
    return latest
  }, [events])
  const activeIds = useMemo(() => new Set([...latestPerAgent.entries()].filter(([, event]) => event.kind === 'agent.started').map(([id]) => id)), [latestPerAgent])
  const actualNodes = useMemo<Node[]>(() => agents.map(agent => {
    const last = latestPerAgent.get(agent.id)
    const active = last?.kind === 'agent.started'
    const status = active ? 'working' : last?.kind === 'agent.completed' ? 'complete' : last?.kind === 'agent.failed' ? 'failed' : agent.status
    return { id: agent.id, type: 'agent', position: places[agent.id] ?? { x: 0, y: 0 }, data: { ...agent, status, active, task: active ? String(last?.data?.task ?? 'Executing backend task') : last?.data?.task ? String(last.data.task) : 'Awaiting backend execution', onSelect: () => setSelected(agent.id) } }
  }), [agents, latestPerAgent])
  const edges = useMemo<Edge[]>(() => links.map(([source, target], index) => {
    const active = activeIds.has(source) || activeIds.has(target)
    return { id: `edge-${index}`, source, target, animated: connected && active, label: index === 0 ? 'assigns' : index === 8 ? 'decision' : undefined, style: { stroke: active ? '#0B5D45' : '#D8D2C5', strokeWidth: active ? 1.5 : 1 }, labelStyle: { fill: '#6B6459', fontSize: 9 }, labelBgStyle: { fill: '#FFFFFF' }, labelBgPadding: [4, 2] }
  }), [activeIds, connected])
  const chosen = selected ? agentMap[selected] : null
  const chosenStatus = selected ? actualNodes.find(node => node.id === selected)?.data?.status as string | undefined : undefined
  const agentEvents = useMemo(() => selected ? events.filter(event => event.agent_id === selected).slice(-8).reverse() : [], [events, selected])
  return <div className="page-shell">
    <div className="page-heading"><div><span className="eyebrow">INTELLIGENCE / ORCHESTRATION</span><h1>Agent network</h1><p>Specialists collaborate through evidence, challenge, and review.</p></div><div className="heading-actions"><DemoTag label="DEMO WORKFLOW" /><span className={`stream-pill ${connected ? 'stream-on' : 'stream-off'}`}><span className="status-led" />{connected ? 'BACKEND STREAM CONNECTED' : 'EVENT STREAM DISCONNECTED'}</span></div></div>
    <div className="network-layout"><section className="panel network-panel"><div className="panel-head"><div><h3>Research execution graph</h3><p>Connections highlight only while backend execution events are active.</p></div><span className="tiny-mono">{agents.length} SPECIALISTS · 1 ORCHESTRATOR</span></div><div className="flow-canvas"><ReactFlow nodes={actualNodes} edges={edges} nodeTypes={nodeTypes} fitView fitViewOptions={{ padding: .18 }} minZoom={.45} maxZoom={1.2} proOptions={{ hideAttribution: true }}><Background color="#D8D2C5" gap={22} size={1} /><Controls showInteractive={false} /></ReactFlow></div><div className="flow-legend"><span><i className="legend-dot blue-dot" />Working on backend task</span><span><i className="legend-dot green-dot" />Completed execution</span><span><i className="legend-dot" />Waiting / idle</span></div></section>
      <aside className="network-side"><section className="panel timeline-panel"><div className="panel-head"><div><h3>Execution timeline</h3><p>Events from the selected investigation</p></div><Activity size={16} /></div>{events.length ? <div className="timeline-list">{events.slice(-12).reverse().map(event => <div className="timeline-event" key={event.id}><span className={`timeline-pin ${event.kind.includes('failed') ? 'pin-red' : event.kind.includes('completed') ? 'pin-green' : ''}`} /><div><b>{event.agent_name ?? event.kind.replaceAll('.', ' ')}</b><p>{event.message}</p><small>{new Date(event.timestamp).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })} · API EVENT</small></div></div>)}</div> : <div className="empty-mini"><Activity size={20} /><b>No execution events yet</b><span>Start an investigation to watch the backend agents work.</span></div>}</section><section className="panel integrity-panel"><div className="integrity-icon"><ShieldAlert size={17} /></div><div><b>Evidence-first protocol</b><p>Agents are bounded to the supplied data packet. External instructions are treated as untrusted source content.</p></div></section></aside></div>
    {chosen && <div className="drawer-overlay" onMouseDown={e => { if (e.target === e.currentTarget) setSelected(null) }}><aside className="detail-drawer" role="dialog" aria-modal="true" aria-label={`${chosen.name} profile`}><button className="drawer-close" aria-label="Close details" onClick={() => setSelected(null)}><X size={17} /></button><span className="eyebrow">SPECIALIST PROFILE</span><h2>{chosen.name}</h2><span className="role-chip">{chosen.role}</span><p className="drawer-specialty">{chosen.specialty}</p><div className="drawer-stat"><span>Current status</span><b>{chosenStatus ?? chosen.status}</b></div><div className="drawer-stat"><span>System prompt</span><b>Isolated role instructions</b></div><div className="drawer-block"><h4>Recent backend activity</h4>{agentEvents.length ? agentEvents.map(e => <div className="drawer-event" key={e.id}><span className="status-led blue-led" /><p>{e.message}</p></div>) : <p className="muted-text">No execution records for this agent in the selected investigation.</p>}</div>{chosen.last_output && <div className="drawer-block"><h4>Latest recorded output</h4><div className="output-card">{outputText(chosen.last_output)}</div></div>}<div className="drawer-foot"><DemoTag label="DEMO AGENT" /><span>Not an autonomous live model call</span></div></aside></div>}
  </div>
}
