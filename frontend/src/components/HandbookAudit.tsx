import type { HandbookAudit as HandbookAuditData } from '../types'

const title = (value: string) => value.replaceAll('_', ' ').replace(/^\w/, letter => letter.toUpperCase())

export function HandbookAudit({ audit }: { audit?: HandbookAuditData }) {
  if (!audit) return <div className="empty-inline">The handbook audit appears after the investigation completes.</div>
  const passed = audit.checks.filter(check => check.passed).length
  return <div className="audit-panel">
    <div className="audit-head">
      <div>
        <span className="eyebrow">SUBMISSION REVIEW / {audit.policy_version}</span>
        <h3>{audit.status === 'pass' ? 'All handbook checks passed' : 'Review required before submission'}</h3>
        <p>{audit.note}</p>
      </div>
      <span className={`coverage-chip ${audit.status === 'pass' ? 'coverage-full' : ''}`}>{passed} / {audit.checks.length} checks</span>
    </div>
    <div className="audit-list">{audit.checks.map(check => <article className={`audit-row ${check.passed ? 'audit-pass' : 'audit-fail'}`} key={check.id}>
      <span className="audit-status">{check.passed ? 'PASS' : check.status.toUpperCase()}</span>
      <div><b>{title(check.id)}</b><p>{check.detail}</p></div>
      <span className="audit-category">{title(check.category)}</span>
    </article>)}</div>
  </div>
}
