import React, { useDeferredValue, useMemo, useState } from 'react'
import { ComposedChart, Bar, Line, XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer, Legend, BarChart } from 'recharts'
import { MODEL_COLORS, addDays, fmt, pct } from '../lib/data.js'
import { simulatePortfolio, simulateSeries } from '../lib/sim.js'

const Slider = ({ label, v, set, min, max, step, show }) => (
  <label>{label} <b>{show ? show(v) : v}</b><input type="range" min={min} max={max} step={step} value={v} onChange={(e) => set(+e.target.value)} /></label>)

export default function Simulator({ d }) {
  const [scope, setScope] = useState('PORTFOLIO'), [model, setModel] = useState('lgbm')
  const [sl, setSl] = useState(0.95), [L, setL] = useState(7), [R, setR] = useState(7)
  const [shock, setShock] = useState(1), [ltCv, setLtCv] = useState(0)
  const [goodwill, setGoodwill] = useState(d.meta.costs.goodwill), [orderCost, setOrderCost] = useState(d.meta.costs.order_cost), [holdMult, setHoldMult] = useState(1)
  const [sid, setSid] = useState(d.series[0].id)
  const cfg = useDeferredValue({ sl, L, R, shock, ltCv, seed: 1 })
  const costParams = useDeferredValue({ goodwill, orderCost, cats: Object.fromEntries(Object.entries(d.meta.costs.categories).map(([k, v]) => [k, { cost_ratio: v.cost_ratio, hold_rate: v.hold_rate * holdMult }])) })
  const list = useMemo(() => (scope === 'PORTFOLIO' ? d.series : scope === 'SINGLE' ? d.series.filter((s) => s.id === sid) : d.series.filter((s) => s.cat === scope)), [scope, sid, d.series])
  const models = [...d.meta.sim_models, 'oracle']
  const results = useMemo(() => Object.fromEntries(models.map((m) => [m, simulatePortfolio(list, m, cfg, costParams)])), [list, cfg, costParams])
  const r = results[model]
  const trace = useMemo(() => {
    if (scope !== 'SINGLE') return null
    const s = list[0], m = model === 'oracle' ? { mu: s.actual, sd: s.actual.map(() => 0) } : s.bt[model], cr = costParams.cats[s.cat]
    const x = simulateSeries(s.actual, m.mu, m.sd, { unitCost: s.price * cr.cost_ratio, price: s.price, holdRate: cr.hold_rate, goodwill: costParams.goodwill, orderCost: costParams.orderCost }, cfg, true)
    return x.inv.map((v, i) => ({ date: addDays(d.meta.bt_start, i), onHand: +v.toFixed(2), demand: +(s.actual[i] * cfg.shock).toFixed(2), lost: +x.lostSeries[i].toFixed(2), order: +x.orders[i].toFixed(1) }))
  }, [scope, list, model, cfg, costParams, d.meta.bt_start])
  const stack = models.map((m) => ({ model: m === 'oracle' ? 'Oracle' : d.meta.models[m], Holding: Math.round(results[m].hold), 'Lost sales': Math.round(results[m].lostC), Orders: Math.round(results[m].ordC) }))
  return (
    <>
      <div className="card" style={{ marginBottom: 14 }}>
        <div className="controls">
          <label>Scope<select value={scope} onChange={(e) => setScope(e.target.value)}><option value="PORTFOLIO">Whole portfolio ({d.meta.n_series})</option>{['FOODS', 'HOBBIES', 'HOUSEHOLD'].map((c) => <option key={c} value={c}>{c}</option>)}<option value="SINGLE">Single item × store</option></select></label>
          {scope === 'SINGLE' && <label>Series<select value={sid} onChange={(e) => setSid(e.target.value)}>{d.series.map((s) => <option key={s.id} value={s.id}>{s.item} @ {s.store}</option>)}</select></label>}
          <label>Driving forecast<select value={model} onChange={(e) => setModel(e.target.value)}>{models.map((m) => <option key={m} value={m}>{m === 'oracle' ? 'Oracle (perfect foresight)' : d.meta.models[m]}</option>)}</select></label>
        </div>
        <div className="controls">
          <Slider label="Service level" v={sl} set={setSl} min={0.5} max={0.999} step={0.001} show={(v) => pct(v)} />
          <Slider label="Lead time" v={L} set={setL} min={1} max={21} step={1} show={(v) => `${v} d`} />
          <Slider label="Review period" v={R} set={setR} min={1} max={14} step={1} show={(v) => `${v} d`} />
          <Slider label="Demand shock" v={shock} set={setShock} min={0.6} max={1.6} step={0.05} show={(v) => `×${v.toFixed(2)}`} />
          <Slider label="Lead-time variability (CV)" v={ltCv} set={setLtCv} min={0} max={0.8} step={0.1} show={(v) => v.toFixed(1)} />
        </div>
        <div className="controls">
          <Slider label="Goodwill penalty (% of price)" v={goodwill} set={setGoodwill} min={0} max={1} step={0.05} show={(v) => `${(v * 100).toFixed(0)}%`} />
          <Slider label="Holding-cost multiplier" v={holdMult} set={setHoldMult} min={0.25} max={4} step={0.25} show={(v) => `×${v}`} />
          <Slider label="Cost per order $" v={orderCost} set={setOrderCost} min={0} max={20} step={0.5} show={(v) => `$${v}`} />
        </div>
        <p className="sub" style={{ margin: 0 }}>Replays the last {d.meta.backtest_days} out-of-sample days in your browser. Policy: every {R} days order up to expected demand over (lead time + review period) plus z × forecast uncertainty; unmet demand is lost. Shock and variability are <i>not</i> known to the forecast.</p>
      </div>
      <div className="grid g4">
        <div className="card kpi"><div className="l">Fill rate</div><div className="v">{pct(r.fillRate)}</div><div className="d">cycle service level {pct(r.cycleSL)}</div></div>
        <div className="card kpi"><div className="l">Stockout-day rate</div><div className="v">{pct(r.stockoutDayRate)}</div><div className="d">{fmt(r.lostUnits)} units lost</div></div>
        <div className="card kpi"><div className="l">Avg units on hand</div><div className="v">{fmt(r.avgInv)}</div><div className="d">holding ${fmt(r.hold)}</div></div>
        <div className="card kpi"><div className="l">Total cost</div><div className="v">${fmt(r.total)}</div><div className="d">lost sales ${fmt(r.lostC)} · orders ${fmt(r.ordC)}</div></div>
      </div>
      {trace && <div className="card" style={{ marginTop: 14 }}><h3>Inventory trace</h3><p className="sub">End-of-day stock (line), demand (bars), lost sales (red) and replenishment orders (green).</p>
        <ResponsiveContainer width="100%" height={300}><ComposedChart data={trace}><CartesianGrid stroke="#eee" /><XAxis dataKey="date" tick={{ fontSize: 11 }} minTickGap={40} /><YAxis tick={{ fontSize: 11 }} /><Tooltip /><Legend />
          <Bar dataKey="demand" name="Demand" fill="#cfd8dc" isAnimationActive={false} /><Bar dataKey="order" name="Order placed" fill="#2a9d8f" isAnimationActive={false} /><Bar dataKey="lost" name="Lost sales" fill="#b3261e" isAnimationActive={false} />
          <Line dataKey="onHand" name="On hand" stroke="#0b6e99" dot={false} strokeWidth={2} isAnimationActive={false} /></ComposedChart></ResponsiveContainer></div>}
      <h2>Same decision settings, different forecasts</h2>
      <div className="grid g2">
        <div className="card"><table><thead><tr><th>Forecast driving the policy</th><th>Fill rate</th><th>Avg on hand</th><th>Holding $</th><th>Lost $</th><th>Total $</th></tr></thead>
          <tbody>{models.map((m) => <tr key={m} className={m === model ? 'hl' : ''}><td>{m === 'oracle' ? 'Oracle (bound)' : d.meta.models[m]}</td><td>{pct(results[m].fillRate)}</td><td>{fmt(results[m].avgInv)}</td><td>{fmt(results[m].hold)}</td><td>{fmt(results[m].lostC)}</td><td>{fmt(results[m].total)}</td></tr>)}</tbody></table></div>
        <div className="card"><ResponsiveContainer width="100%" height={260}><BarChart data={stack}><CartesianGrid stroke="#eee" /><XAxis dataKey="model" tick={{ fontSize: 10 }} interval={0} angle={-15} height={50} /><YAxis tick={{ fontSize: 11 }} /><Tooltip /><Legend />
          <Bar dataKey="Holding" stackId="a" fill="#7c5cbf" isAnimationActive={false} /><Bar dataKey="Lost sales" stackId="a" fill="#b3261e" isAnimationActive={false} /><Bar dataKey="Orders" stackId="a" fill="#9aa5ab" isAnimationActive={false} /></BarChart></ResponsiveContainer></div>
      </div>
    </>
  )
}
