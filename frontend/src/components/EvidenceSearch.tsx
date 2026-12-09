import { useState } from 'react'
import { CornerDownLeft, Search } from 'lucide-react'
import { api } from '../services/api'
import type { EvidenceSearchResult } from '../types'
import { DemoTag } from './Widgets'

export function EvidenceSearch({ investigationId }: { investigationId?: string }) {
  const [query, setQuery] = useState('')
  const [result, setResult] = useState<EvidenceSearchResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    const q = query.trim()
    if (!q) return
    setBusy(true)
    setError(undefined)
    try { setResult(await api.researchSearch(q, investigationId)) }
    catch (err) { setError(err instanceof Error ? err.message : 'Evidence search failed.') }
    finally { setBusy(false) }
  }

  return <section className="panel evidence-search-panel">
    <div className="panel-head"><div><h2>Grounded retrieval</h2><p>Backend search over this case's evidence records</p></div><DemoTag label="DETERMINISTIC" /></div>
    <form className="evidence-search-form" onSubmit={submit}>
      <Search size={14} />
      <input aria-label="Search evidence records" placeholder="e.g. backlog conversion" value={query} onChange={event => setQuery(event.target.value)} />
      <button type="submit" disabled={busy || !query.trim()}>{busy ? 'Searching…' : 'Search'}<CornerDownLeft size={12} /></button>
    </form>
    {error && <p className="evidence-search-note">{error}</p>}
    {result && <div className="evidence-search-results">
      <div className="evidence-search-meta"><span className="verify-tag">{result.retrieval_mode.replaceAll('_', ' ')}</span><span>{result.results.length} matches · vector store {result.vector_store}</span></div>
      {result.results.length ? result.results.map(row => <div className="evidence-search-row" key={row.id}>
        <div><b>{row.label}</b><small>{row.source} · {row.date}</small></div>
        <span className="evidence-score">{row.similarity != null ? `sim ${row.similarity}` : `score ${row.score?.toFixed(3)}`}</span>
      </div>) : <p className="evidence-search-note">No evidence matched that query. Try a term from the case packet.</p>}
    </div>}
  </section>
}
