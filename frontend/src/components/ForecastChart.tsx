import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

export type ForecastChartPoint = { name: string; value: number; fill: string }

export function ForecastChart({ data }: { data: ForecastChartPoint[] }) {
  return <ResponsiveContainer width="100%" height="100%"><BarChart data={data} layout="vertical" margin={{ left: 12, right: 36, top: 4, bottom: 4 }}>
    <CartesianGrid stroke="#263247" strokeDasharray="3 3" horizontal={false} />
    <XAxis type="number" domain={[0, 100]} unit="%" stroke="#7c899d" fontSize={10} />
    <YAxis type="category" dataKey="name" width={104} stroke="#a4afc1" fontSize={10} tickLine={false} />
    <Tooltip cursor={{ fill: '#1a2232' }} contentStyle={{ background: '#101521', border: '1px solid #263247', fontSize: 11 }} formatter={(value: number) => [`${value.toFixed(1)}%`, 'Empirical frequency']} />
    <Bar dataKey="value" radius={[0, 2, 2, 0]} barSize={18}>{data.map(entry => <Cell key={entry.name} fill={entry.fill} />)}</Bar>
  </BarChart></ResponsiveContainer>
}
