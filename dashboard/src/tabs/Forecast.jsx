import React, { useMemo, useState } from 'react'
import { ComposedChart, Area, Line, XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer, ReferenceLine, Legend } from 'recharts'
import { addDays, fmt } from '../lib/data.js'
import { policyLevels, sigmaFromQ } from '../lib/sim.js'

export default function Forecast({ d }) {
  const [cat, setCat] = useState('ALL'), [store, setStore] = useState('ALL'), [id, setId] = useState(d.series[0].id)
  const [sl, setSl] = useState(0.95), [L, setL] = useState(7), [R, setR] = useState(7)
  const list = d.series.filter((s) => (cat === 'ALL' || s.cat === cat) && (store === 'ALL' || s.store === store))
  const s = d.series.find((x) => x.id === id) || list[0]
  const m = d.meta
  const rows = useMemo(() => {
    const out = []
    s.hist.forEach((v, i) => out.push({ date: addDays(m.hist_start, i), actual: v }))
    s.actual.forEach((v, i) => out.push({ date: addDays(m.bt_start, i), actual: v, band90: [s.bt_q.q05[i], s.bt_q.q95[i]], band80: [s.bt_q.q10[i], s.bt_q.q90[i]], med: s.bt_q.q50[i], mean: s.bt.lgbm.mu[i] }))
    s.fwd.mu.forEach((v, i) => out.push({ date: addDays(m.fwd_start, i), band90: [s.fwd.q05[i], s.fwd.q95[i]], band80: [s.fwd.q10[i], s.fwd.q90[i]], med: s.fwd.q50[i], mean: v, fwd: true }))
    return out
  }, [s, m])
  const sd = sigmaFromQ(s.fwd.q05, s.fwd.q95, s.fwd.mu)
  const pol = policyLevels(s.fwd.mu, sd, sl, L, R)
  const tot = (a) => a.reduce((x, y) => x + y, 0)
  const uniq = (k) => ['ALL', ...new Set(d.series.map((x) => x[k]))]
  return (
    <>
      <div className="controls">
        <label>Category<select value={cat} onChange={(e) => setCat(e.target.value)}>{uniq('cat').map((c) => <option key={c}>{c}</option>)}</select></label>
        <label>Store<select value={store} onChange={(e) => setStore(e.target.value)}>{uniq('store').map((c) => <option key={c}>{c}</option>)}</select></label>
        <label>Item × store<select value={s.id} onChange={(e) => setId(e.target.value)}>{list.map((x) => <option key={x.id} value={x.id}>{x.item} @ {x.store}</option>)}</select></label>
      </div>
      <div className="card">
        <h3>{s.item} @ {s.store} <span className="pill">{s.cat}</span></h3>
        <p className="sub">Daily units. Left of the dashed line: out-of-sample backtest (LightGBM, models never saw these days). Right: production forecast for the next 28 days. Bands: 80% and 90% prediction intervals.</p>
        <ResponsiveContainer width="100%" height={340}>
          <ComposedChart data={rows}>
            <CartesianGrid stroke="#eee" /><XAxis dataKey="date" tick={{ fontSize: 11 }} minTickGap={50} /><YAxis tick={{ fontSize: 11 }} />
            <Tooltip formatter={(v) => (Array.isArray(v) ? `${fmt(v[0], 1)} – ${fmt(v[1], 1)}` : fmt(v, 2))} />
            <Legend />
            <Area dataKey="band90" name="90% interval" stroke="none" fill="#0b6e99" fillOpacity={0.12} isAnimationActive={false} />
            <Area dataKey="band80" name="80% interval" stroke="none" fill="#0b6e99" fillOpacity={0.22} isAnimationActive={false} />
            <Line dataKey="actual" name="Actual" stroke="#222" dot={false} strokeWidth={1.2} isAnimationActive={false} />
            <Line dataKey="mean" name="LightGBM mean" stroke="#0b6e99" dot={false} strokeWidth={2} isAnimationActive={false} />
            <ReferenceLine x={m.fwd_start} stroke="#999" strokeDasharray="4 3" />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <h2>Replenishment policy for the next cycle</h2>
      <div className="controls">
        <label>Service level <b>{(sl * 100).toFixed(1)}%</b><input type="range" min="0.8" max="0.999" step="0.001" value={sl} onChange={(e) => setSl(+e.target.value)} /></label>
        <label>Lead time <b>{L} d</b><input type="range" min="1" max="14" value={L} onChange={(e) => setL(+e.target.value)} /></label>
        <label>Review period <b>{R} d</b><input type="range" min="1" max="14" value={R} onChange={(e) => setR(+e.target.value)} /></label>
      </div>
      <div className="grid g4">
        <div className="card kpi"><div className="l">Expected demand, next {m.horizon} d</div><div className="v">{fmt(tot(s.fwd.mu), 1)}</div></div>
        <div className="card kpi"><div className="l">Lead-time demand</div><div className="v">{fmt(pol.leadTimeDemand, 1)}</div></div>
        <div className="card kpi"><div className="l">Safety stock (z={pol.z.toFixed(2)})</div><div className="v">{fmt(pol.safetyStock, 1)}</div></div>
        <div className="card kpi"><div className="l">Reorder point / order-up-to</div><div className="v">{fmt(pol.reorderPoint, 1)} / {fmt(pol.orderUpTo, 1)}</div></div>
      </div>
    </>
  )
}
