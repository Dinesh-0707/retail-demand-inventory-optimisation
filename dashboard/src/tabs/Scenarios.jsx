import React, { useState } from 'react'
import { LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer, Legend, BarChart, Bar } from 'recharts'
import { MODEL_COLORS, fmt, pct } from '../lib/data.js'

export default function Scenarios({ d }) {
  const scenarios = [...new Set(d.grid.map((r) => r.scenario))], lts = [...new Set(d.grid.map((r) => r.lead_time))].sort((a, b) => a - b)
  const [sc, setSc] = useState('base'), [lt, setLt] = useState(7), [scope, setScope] = useState('ALL')
  const rows = d.grid.filter((r) => r.scenario === sc && r.lead_time === lt && r.scope === scope)
  const sls = [...new Set(rows.map((r) => r.service_level))].sort((a, b) => a - b)
  const models = [...d.meta.sim_models, 'oracle']
  const byModel = (key) => sls.map((s) => ({ sl: s, ...Object.fromEntries(models.map((m) => [m, rows.find((r) => r.model === m && r.service_level === s)?.[key]])) }))
  const frontier = models.filter((m) => m !== 'oracle').map((m) => rows.filter((r) => r.model === m).sort((a, b) => a.fill_rate - b.fill_rate).map((r) => ({ fill: +(r.fill_rate * 100).toFixed(2), [m]: r.total_cost })))
  const merged = [...new Set(frontier.flat().map((p) => p.fill))].sort((a, b) => a - b).map((f) => Object.assign({ fill: f }, ...frontier.flat().filter((p) => p.fill === f)))
  const at95 = rows.filter((r) => r.service_level === 0.95)
  return (
    <>
      <div className="controls">
        <label>Scenario<select value={sc} onChange={(e) => setSc(e.target.value)}>{scenarios.map((s) => <option key={s}>{s}</option>)}</select></label>
        <label>Lead time<select value={lt} onChange={(e) => setLt(+e.target.value)}>{lts.map((s) => <option key={s} value={s}>{s} days</option>)}</select></label>
        <label>Scope<select value={scope} onChange={(e) => setScope(e.target.value)}>{['ALL', 'FOODS', 'HOBBIES', 'HOUSEHOLD'].map((s) => <option key={s}>{s}</option>)}</select></label>
      </div>
      <div className="grid g2">
        <div className="card"><h3>Total cost vs service-level target</h3><p className="sub">Precomputed full-grid simulation. Cost falls with target SL because a lost sale costs far more than a week of holding; holding and order costs are small by comparison under these assumed costs.</p>
          <ResponsiveContainer width="100%" height={300}><LineChart data={byModel('total_cost')}><CartesianGrid stroke="#eee" /><XAxis dataKey="sl" tickFormatter={(v) => `${v * 100}%`} tick={{ fontSize: 11 }} /><YAxis tick={{ fontSize: 11 }} /><Tooltip formatter={(v) => fmt(v)} /><Legend />
            {models.map((m) => <Line key={m} dataKey={m} name={m === 'oracle' ? 'Oracle' : d.meta.models[m]} stroke={MODEL_COLORS[m]} dot={{ r: 2 }} strokeDasharray={m === 'oracle' ? '4 3' : undefined} isAnimationActive={false} />)}</LineChart></ResponsiveContainer></div>
        <div className="card"><h3>Cost at equal realised fill rate</h3><p className="sub">Cost vs achieved unit fill rate (%). Comparing at equal outcome removes differences in how each model's buffer is calibrated.</p>
          <ResponsiveContainer width="100%" height={300}><LineChart data={merged}><CartesianGrid stroke="#eee" /><XAxis dataKey="fill" type="number" domain={['dataMin', 'dataMax']} tick={{ fontSize: 11 }} /><YAxis tick={{ fontSize: 11 }} /><Tooltip formatter={(v) => fmt(v)} /><Legend />
            {models.filter((m) => m !== 'oracle').map((m) => <Line key={m} dataKey={m} name={d.meta.models[m]} stroke={MODEL_COLORS[m]} connectNulls dot={{ r: 2 }} isAnimationActive={false} />)}</LineChart></ResponsiveContainer></div>
      </div>
      <h2>Excess vs insufficient stock at a 95% target</h2>
      <div className="card"><table><thead><tr><th>Forecast</th><th>Fill rate</th><th>Stockout-day rate</th><th>Avg units on hand</th><th>Holding $ (excess)</th><th>Lost sales $ (shortage)</th><th>Orders $</th><th>Total $</th></tr></thead>
        <tbody>{models.map((m) => { const r = at95.find((x) => x.model === m); return r && <tr key={m}><td>{m === 'oracle' ? 'Oracle (bound)' : d.meta.models[m]}</td><td>{pct(r.fill_rate)}</td><td>{pct(r.stockout_day_rate)}</td><td>{fmt(r.avg_inventory_units)}</td><td>{fmt(r.hold_cost)}</td><td>{fmt(r.lost_cost)}</td><td>{fmt(r.order_cost)}</td><td>{fmt(r.total_cost)}</td></tr> })}</tbody></table></div>
      <h2>Stress tests (LightGBM, 95% target, same lead time)</h2>
      <div className="card"><ResponsiveContainer width="100%" height={280}><BarChart data={scenarios.map((s) => { const r = d.grid.find((x) => x.scenario === s && x.lead_time === lt && x.scope === scope && x.model === 'lgbm' && x.service_level === 0.95); return { scenario: s, Holding: Math.round(r.hold_cost), 'Lost sales': Math.round(r.lost_cost), Orders: Math.round(r.order_cost) } })}>
        <CartesianGrid stroke="#eee" /><XAxis dataKey="scenario" tick={{ fontSize: 11 }} /><YAxis tick={{ fontSize: 11 }} /><Tooltip /><Legend />
        <Bar dataKey="Holding" stackId="a" fill="#7c5cbf" isAnimationActive={false} /><Bar dataKey="Lost sales" stackId="a" fill="#b3261e" isAnimationActive={false} /><Bar dataKey="Orders" stackId="a" fill="#9aa5ab" isAnimationActive={false} /></BarChart></ResponsiveContainer></div>
    </>
  )
}
