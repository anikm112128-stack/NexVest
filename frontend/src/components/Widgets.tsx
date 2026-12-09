import { Area, AreaChart, ResponsiveContainer, Tooltip } from 'recharts'
import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react'

const inrFormats = new Map<number, Intl.NumberFormat>()
const numberFormats = new Map<number, Intl.NumberFormat>()

const formatWith = (cache: Map<number, Intl.NumberFormat>, options: Intl.NumberFormatOptions, digits: number, value: number) => {
  let format = cache.get(digits)
  if (!format) {
    format = new Intl.NumberFormat('en-IN', { ...options, maximumFractionDigits: digits, minimumFractionDigits: digits })
    cache.set(digits, format)
  }
  return format.format(value)
}

export const inr = (n: number, digits = 2) => formatWith(inrFormats, { style: 'currency', currency: 'INR' }, digits, n)
export const number = (n: number, digits = 2) => formatWith(numberFormats, {}, digits, n)
export function Sparkline({ values, positive = true }: { values: number[]; positive?: boolean }) {
  const data = values.map((value, idx) => ({ idx, value }))
  const color = positive ? 'var(--green)' : 'var(--red)'
  return <div className="sparkline"><ResponsiveContainer width="100%" height="100%"><AreaChart data={data}><defs><linearGradient id={`fill-${positive ? 'green' : 'red'}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={color} stopOpacity={.22} /><stop offset="100%" stopColor={color} stopOpacity={0} /></linearGradient></defs><Tooltip content={() => null} /><Area type="monotone" dataKey="value" stroke={color} strokeWidth={1.5} fill={`url(#fill-${positive ? 'green' : 'red'})`} isAnimationActive={false} /></AreaChart></ResponsiveContainer></div>
}
export function Change({ value, suffix = '%' }: { value: number; suffix?: string }) {
  const Icon = value > 0 ? ArrowUpRight : value < 0 ? ArrowDownRight : Minus
  return <span className={`change ${value > 0 ? 'positive' : value < 0 ? 'negative' : ''}`}><Icon size={13} />{Math.abs(value).toFixed(2)}{suffix}</span>
}
export function SectionTitle({ eyebrow, title, right }: { eyebrow?: string; title: string; right?: React.ReactNode }) { return <div className="section-title"><div>{eyebrow && <span className="eyebrow">{eyebrow}</span>}<h2>{title}</h2></div>{right && <div className="section-title-right">{right}</div>}</div> }
export function DemoTag({ label = 'SYNTHETIC' }: { label?: string }) { return <span className="tag tag-demo"><span className="status-led amber-led" />{label}</span> }
