import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react'

export const inr = (n: number, digits = 2) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: digits, minimumFractionDigits: digits }).format(n)
export const number = (n: number, digits = 2) => new Intl.NumberFormat('en-IN', { maximumFractionDigits: digits, minimumFractionDigits: digits }).format(n)
export function Sparkline({ values, positive = true }: { values: number[]; positive?: boolean }) {
  const finite = values.filter(Number.isFinite)
  const min = Math.min(...finite)
  const span = Math.max(...finite) - min || 1
  const points = finite.map((value, index) => `${finite.length < 2 ? 50 : (index / (finite.length - 1)) * 100},${26 - ((value - min) / span) * 22}`).join(' ')
  return <div className={`sparkline ${positive ? 'sparkline-positive' : 'sparkline-negative'}`} aria-hidden="true"><svg viewBox="0 0 100 30" preserveAspectRatio="none"><polyline points={points || '0,15 100,15'} fill="none" stroke="currentColor" strokeWidth="1.6" vectorEffect="non-scaling-stroke" /></svg></div>
}
export function Change({ value, suffix = '%' }: { value: number; suffix?: string }) {
  const Icon = value > 0 ? ArrowUpRight : value < 0 ? ArrowDownRight : Minus
  return <span className={`change ${value > 0 ? 'positive' : value < 0 ? 'negative' : ''}`}><Icon size={13} />{Math.abs(value).toFixed(2)}{suffix}</span>
}
export function SectionTitle({ eyebrow, title, right }: { eyebrow?: string; title: string; right?: React.ReactNode }) { return <div className="section-title"><div>{eyebrow && <span className="eyebrow">{eyebrow}</span>}<h2>{title}</h2></div>{right && <div className="section-title-right">{right}</div>}</div> }
export function DemoTag({ label = 'SYNTHETIC' }: { label?: string }) { return <span className="tag tag-demo"><span className="status-led amber-led" />{label}</span> }
