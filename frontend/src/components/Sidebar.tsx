import { Activity, Atom, BrainCircuit, ChartNoAxesCombined, ChevronLeft, CircleAlert, Command, FileSearch, GitBranch, Landmark, Radio, Scale, Settings, ShieldCheck, WalletCards } from 'lucide-react'
import nexvestLogo from '../assets/nexvest-logo.png'

export type PageId = 'command' | 'investigations' | 'agents' | 'evidence' | 'rumours' | 'court' | 'market' | 'portfolio' | 'settings'
const links: { id: PageId; label: string; icon: typeof Command; section: string }[] = [
  { id: 'command', label: 'Command centre', icon: Command, section: 'WORKSPACE' },
  { id: 'investigations', label: 'Investigations', icon: FileSearch, section: 'WORKSPACE' },
  { id: 'agents', label: 'Agent network', icon: BrainCircuit, section: 'INTELLIGENCE' },
  { id: 'evidence', label: 'Evidence graph', icon: GitBranch, section: 'INTELLIGENCE' },
  { id: 'rumours', label: 'Rumour DNA', icon: Atom, section: 'INTELLIGENCE' },
  { id: 'court', label: 'Prediction court', icon: Scale, section: 'INTELLIGENCE' },
  { id: 'market', label: 'Market intelligence', icon: ChartNoAxesCombined, section: 'MARKETS' },
  { id: 'portfolio', label: 'Paper portfolio', icon: WalletCards, section: 'MARKETS' },
  { id: 'settings', label: 'Settings', icon: Settings, section: 'SYSTEM' },
]

export function Sidebar({ page, setPage, collapsed, setCollapsed, mobileOpen, setMobileOpen }: { page: PageId; setPage: (id: PageId) => void; collapsed: boolean; setCollapsed: (v: boolean) => void; mobileOpen: boolean; setMobileOpen: (v: boolean) => void }) {
  return <>
    {mobileOpen && <button className="mobile-scrim" aria-label="Close menu" onClick={() => setMobileOpen(false)} />}
    <aside aria-label="NexVest workspace navigation" className={`sidebar ${collapsed ? 'sidebar-collapsed' : ''} ${mobileOpen ? 'sidebar-mobile-open' : ''}`}>
      <div className="brand"><img className="brand-logo" src={nexvestLogo} alt="NexVest" /><div className="brand-mark" aria-hidden="true"><ShieldCheck size={19} strokeWidth={2.1} /></div><button type="button" aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} aria-controls="primary-navigation" aria-expanded={!collapsed} className="collapse-btn" onClick={() => setCollapsed(!collapsed)}><ChevronLeft size={15} /></button></div>
      <div className="desk-status"><span className="status-led amber-led" />{!collapsed && <><span>DEMO ENVIRONMENT</span><span className="desk-version">v0.9</span></>}</div>
      <nav id="primary-navigation" className="nav-list" aria-label="Main navigation">
        {['WORKSPACE', 'INTELLIGENCE', 'MARKETS', 'SYSTEM'].map(section => <div key={section} className="nav-section"><div className="nav-label">{!collapsed ? section : <span className="nav-rule" aria-hidden="true" />}</div>{links.filter(link => link.section === section).map(({ id, label, icon: Icon }) => <button type="button" key={id} aria-label={label} aria-current={page === id ? 'page' : undefined} onClick={() => { setPage(id); setMobileOpen(false) }} className={`nav-item ${page === id ? 'nav-item-active' : ''}`} title={collapsed ? label : undefined}><Icon size={16} strokeWidth={1.7} aria-hidden="true" /><span>{!collapsed && label}</span>{id === 'investigations' && page === id && <span className="nav-active-dot" aria-hidden="true" />}</button>)}</div>)}
      </nav>
      <div className="sidebar-bottom">{!collapsed && <div className="secure-note"><Landmark size={14} aria-hidden="true" /><span>Paper research only<br /><b>No brokerage connection</b></span></div>}<div className="profile-row" aria-label="Signed in as Research desk"><div className="avatar" aria-hidden="true">AM</div>{!collapsed && <div className="profile-text"><b>Research desk</b><small>Analyst workspace</small></div>}<CircleAlert size={14} className="profile-alert" aria-hidden="true" /></div></div>
    </aside>
  </>
}
