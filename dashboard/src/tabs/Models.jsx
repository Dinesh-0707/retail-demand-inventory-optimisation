import React from 'react'
import { BarChart, Bar, LineChart, Line, ScatterChart, Scatter, XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer, Legend, ZAxis, LabelList } from 'recharts'
import { MODEL_COLORS, fmt } from '../lib/data.js'

export default function Models({ d }) {
  const A = d.acc.accuracy, ov = A.filter((r) => r.scope === 'overall')
  const best = (k) => Math.min(...ov.map((r) => r[k]))
  const cats = ['FOODS', 'HOBBIES', 'HOUSEHOLD']
  const catData = cats.map((c) => ({ cat: c, ...Object.fromEntries(A.filter((r) => r.scope === c).map((r) => [r.model, +r.wape.toFixed(3)])) }))
  const foldData = [1, 2, 3].map((k) => ({ fold: `Fold ${k}`, ...Object.fromEntries(A.filter((r) => r.scope === `fold${k}`).map((r) => [r.model, +r.wape.toFixed(3)])) }))
  const calib = d.acc.calibration
  const models = Object.keys(d.meta.models)
  const costPt = d.grid.filter((r) => r.scope === 'ALL' && r.scenario === 'base' && r.lead_time === 7 && r.service_level === 0.95 && r.model !== 'oracle')
  const sc = costPt.map((r) => ({ model: d.meta.models[r.model], key: r.model, wape: ov.find((o) => o.model === r.model).wape, cost: r.total_cost }))
  const H = d.acc.hierarchy
  const cols = ['total', 'state', 'store', 'category', 'department', 'store_cat', 'store_dept', 'item_store']
  return (
    <>
      <div className="card"><h3>Accuracy and uncertainty (rolling origin, 3 × 28 days, 400 series)</h3>
        <p className="sub">Lower is better except coverage (targets 80% / 90%). RMSSE scaled by in-sample naive error; WRMSSE revenue-weighted; SPL = scaled pinball loss.</p>
        <table><thead><tr><th>Model</th><th>WAPE</th><th>MAE</th><th>Bias</th><th>RMSSE</th><th>WRMSSE</th><th>Pinball</th><th>SPL</th><th>Cov 80</th><th>Cov 90</th></tr></thead>
          <tbody>{ov.map((r) => <tr key={r.model} className={r.wape === best('wape') ? 'hl' : ''}><td>{r.label}</td><td>{fmt(r.wape, 3)}</td><td>{fmt(r.mae, 3)}</td><td>{fmt(r.bias, 3)}</td><td>{fmt(r.rmsse, 3)}</td><td>{fmt(r.wrmsse, 3)}</td><td>{fmt(r.pinball, 3)}</td><td>{fmt(r.spl, 3)}</td><td>{fmt(r.cov80, 3)}</td><td>{fmt(r.cov90, 3)}</td></tr>)}</tbody></table>
      </div>
      <h2>Robustness</h2>
      <div className="grid g2">
        {[['WAPE by category', catData, 'cat'], ['WAPE by rolling-origin fold', foldData, 'fold']].map(([t, data, k]) => (
          <div className="card" key={t}><h3>{t}</h3>
            <ResponsiveContainer width="100%" height={260}><BarChart data={data}><CartesianGrid stroke="#eee" /><XAxis dataKey={k} tick={{ fontSize: 12 }} /><YAxis tick={{ fontSize: 11 }} /><Tooltip /><Legend />
              {models.map((m) => <Bar key={m} dataKey={m} name={d.meta.models[m]} fill={MODEL_COLORS[m]} isAnimationActive={false} />)}</BarChart></ResponsiveContainer></div>))}
      </div>
      <h2>Is the uncertainty trustworthy?</h2>
      <div className="grid g2">
        <div className="card"><h3>Quantile calibration</h3><p className="sub">Observed share of actuals ≤ predicted quantile. Perfect = diagonal. Low quantiles of count data sit above the diagonal because many days have zero sales.</p>
          <ResponsiveContainer width="100%" height={280}><LineChart data={calib}><CartesianGrid stroke="#eee" /><XAxis dataKey="nominal" tick={{ fontSize: 11 }} /><YAxis domain={[0, 1]} tick={{ fontSize: 11 }} /><Tooltip /><Legend />
            <Line dataKey="nominal" name="Ideal" stroke="#bbb" strokeDasharray="4 3" dot={false} isAnimationActive={false} />
            {models.map((m) => <Line key={m} dataKey={m} name={d.meta.models[m]} stroke={MODEL_COLORS[m]} dot={{ r: 2 }} isAnimationActive={false} />)}</LineChart></ResponsiveContainer></div>
        <div className="card"><h3>Forecast error vs decision cost</h3><p className="sub">Each model driving a 95%-target, 7-day-lead-time policy. Lower-left is better on both; rank on the x and y axes does not always agree.</p>
          <ResponsiveContainer width="100%" height={280}><ScatterChart><CartesianGrid stroke="#eee" /><XAxis type="number" dataKey="wape" name="WAPE" domain={['auto', 'auto']} tick={{ fontSize: 11 }} /><YAxis type="number" dataKey="cost" name="Total cost $" domain={['auto', 'auto']} tick={{ fontSize: 11 }} /><ZAxis range={[90, 90]} /><Tooltip cursor={{ strokeDasharray: '3 3' }} />
            <Scatter data={sc} fill="#0b6e99" isAnimationActive={false}><LabelList dataKey="model" position="top" style={{ fontSize: 10 }} /></Scatter></ScatterChart></ResponsiveContainer></div>
      </div>
      <h2>Hierarchical forecasting: WAPE by aggregation level</h2>
      <div className="card"><p className="sub">Item-store forecasts aggregated bottom-up, plus ETS fitted directly on aggregates and WLS reconciliation of ETS (upper levels) with LightGBM (bottom). Reconciliation did not beat plain LightGBM bottom-up here; shown for transparency.</p>
        <table><thead><tr><th>Method</th>{cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
          <tbody>{H.map((r) => <tr key={r.method}><td>{r.method}</td>{cols.map((c) => <td key={c}>{r[c] == null ? '–' : fmt(r[c], 3)}</td>)}</tr>)}</tbody></table></div>
    </>
  )
}
