import type { ClaimsLedger as ClaimsLedgerData } from '../types'

export function ClaimsLedger({ ledger }: { ledger?: ClaimsLedgerData }) {
  if (!ledger) return null
  return <section className="panel claims-panel">
    <div className="panel-head"><div><h2>Claims ledger</h2><p>Every specialist finding traced to evidence records</p></div><span className={`coverage-chip ${ledger.coverage_pct === 100 ? 'coverage-full' : ''}`}>{ledger.coverage_pct}% cited</span></div>
    <div className="claims-summary">
      <div><b>{ledger.cited}</b><span>of {ledger.total} claims cited</span></div>
      <div><b>{ledger.dangling_refs}</b><span>dangling references</span></div>
      <p>{ledger.policy}</p>
    </div>
    <div className="claims-list">{ledger.claims.map(claim => <article key={claim.id} className={`claim-row ${claim.cited ? '' : 'claim-uncited'}`}>
      <div className="claim-head"><span className="claim-agent">{claim.agent}</span><b>{claim.statement}</b><span className={`claim-state ${claim.cited ? 'cited' : 'uncited'}`}>{claim.cited ? `${claim.sources.length} source${claim.sources.length === 1 ? '' : 's'}` : 'UNCITED'}</span></div>
      {claim.sources.length > 0 && <div className="claim-sources">{claim.sources.map(source => <span key={source.id} title={source.source}>{source.label}</span>)}</div>}
      {claim.dangling_refs.length > 0 && <small className="claim-dangling">{claim.dangling_refs.length} reference(s) point at evidence that is not in this case.</small>}
    </article>)}</div>
  </section>
}
