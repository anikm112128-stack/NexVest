import { Bell, ChevronDown, CircleHelp, Command, Menu, Presentation, Search } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { Activity as ActivityItem } from '../types'

export function Topbar({ backend, marketLive = false, events = [], onSearch, onPresent, onMenu, notifications = 0 }: { backend: string; marketLive?: boolean; events?: ActivityItem[]; onSearch: (q: string) => void; onPresent: () => void; onMenu: () => void; notifications?: number }) {
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') { event.preventDefault(); inputRef.current?.focus() }
      if (event.key === 'Escape') { setOpen(false); inputRef.current?.blur() }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const submit = (e: React.FormEvent) => { e.preventDefault(); if (query.trim()) { onSearch(query.trim()); setQuery('') } }
  return <header className="topbar">
    <button className="mobile-menu" aria-label="Open navigation" onClick={onMenu}><Menu size={18} /></button>
    <div className="market-state"><span className={`status-led ${marketLive ? 'green-led' : 'amber-led'}`} /><span>INDIA · MARKET</span><span className="top-separator">/</span><span className="top-muted">{marketLive ? 'DELAYED PUBLIC FEED' : 'NO LIVE FEED'}</span></div>
    <form className="global-search" onSubmit={submit} role="search"><Search size={15} /><input ref={inputRef} aria-label="Search company or symbol" value={query} onChange={e => setQuery(e.target.value)} placeholder="Search an Indian company or NVST…" /><kbd>⌘ K</kbd></form>
    <div className="top-actions">
      <span className={`connection ${backend === 'connected' ? 'connection-on' : 'connection-off'}`} title={backend === 'connected' ? 'FastAPI backend connected' : 'Backend unavailable'}><span className="status-led" />{backend === 'connected' ? 'API CONNECTED' : 'API OFFLINE'}</span>
      <button className="present-btn" onClick={onPresent}><Presentation size={14} /><span>Presenter</span></button>
      <div className="notification-wrap">
        <button className="icon-btn" aria-label="Notifications" aria-expanded={open} onClick={() => setOpen(!open)}><Bell size={16} />{notifications > 0 && <span className="notification-count">{notifications}</span>}</button>
        {open && <div className="notification-pop">
          <div className="pop-head"><b>Event stream</b><span className="tag tag-demo">DEMO</span></div>
          {events.length ? <div className="pop-events">{events.slice(-5).reverse().map(event => <div className="pop-event" key={event.id}><span className="status-led blue-led" /><div><b>{event.agent_name ?? event.kind.replaceAll('.', ' ')}</b><p>{event.message}</p><small>{new Date(event.timestamp).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}</small></div></div>)}</div> : <p>{backend === 'connected' ? 'Connected to the NexVest API. Activity appears here when agents execute.' : 'The backend is offline. Agent activity is unavailable.'}</p>}
          <div className="pop-foot"><Command size={12} /> SYSTEM STATUS</div>
        </div>}
      </div>
      <button className="help-btn" title="Help and methodology"><CircleHelp size={16} /></button>
      <button className="user-menu">AM <ChevronDown size={12} /></button>
    </div>
  </header>
}
