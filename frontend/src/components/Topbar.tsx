import { Bell, ChevronDown, CircleHelp, Command, Menu, Presentation, Search } from 'lucide-react'
import { useState } from 'react'

export function Topbar({ backend, onSearch, onPresent, onMenu, notifications = 0 }: { backend: string; onSearch: (q: string) => void; onPresent: () => void; onMenu: () => void; notifications?: number }) {
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const submit = (e: React.FormEvent) => { e.preventDefault(); if (query.trim()) { onSearch(query.trim()); setQuery('') } }
  return <header className="topbar">
    <button className="mobile-menu" aria-label="Open navigation" onClick={onMenu}><Menu size={18} /></button>
    <div className="market-state"><span className="status-led amber-led" /><span>INDIA · SIMULATION</span><span className="top-separator">/</span><span className="top-muted">NO LIVE FEED</span></div>
    <form className="global-search" onSubmit={submit}><Search size={15} /><input aria-label="Search company or symbol" value={query} onChange={e => setQuery(e.target.value)} placeholder="Search company or symbol..." /><kbd>⌘ K</kbd></form>
    <div className="top-actions"><span className={`connection ${backend === 'connected' ? 'connection-on' : 'connection-off'}`} title={backend === 'connected' ? 'FastAPI backend connected' : 'Backend unavailable'}><span className="status-led" />{backend === 'connected' ? 'API CONNECTED' : 'API OFFLINE'}</span><button className="present-btn" onClick={onPresent}><Presentation size={14} /><span>Presenter</span></button><div className="notification-wrap"><button className="icon-btn" aria-label="Notifications" onClick={() => setOpen(!open)}><Bell size={16} />{notifications > 0 && <span className="notification-count">{notifications}</span>}</button>{open && <div className="notification-pop"><div className="pop-head"><b>Event stream</b><span className="tag tag-demo">DEMO</span></div><p>{backend === 'connected' ? 'Connected to the NexVest API. Activity appears here when agents execute.' : 'The backend is offline. Agent activity is unavailable.'}</p><div className="pop-foot"><Command size={12} /> SYSTEM STATUS</div></div>}</div><button className="help-btn" title="Help and methodology"><CircleHelp size={16} /></button><button className="user-menu">AM <ChevronDown size={12} /></button></div>
  </header>
}
