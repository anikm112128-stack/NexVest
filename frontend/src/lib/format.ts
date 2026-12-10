export const time = (value?: string) => value ? new Date(value).toLocaleString('en-IN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: 'short' }) : '—'
export const shortStatus = (status: string) => status.replaceAll('_', ' ').toUpperCase()
