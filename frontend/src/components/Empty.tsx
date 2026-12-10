import { Clock3 } from 'lucide-react'

export function EmptyInline({ text }: { text: string }) { return <div className="empty-inline"><Clock3 size={15} />{text}</div> }

export function EmptyPage({ icon, title, detail }: { icon: React.ReactNode; title: string; detail: string }) { return <div className="empty-page"><span>{icon}</span><h2>{title}</h2><p>{detail}</p></div> }
