import React from 'react'
import { fmt, pct } from '../lib/data.js'

export default function Overview({ d, go }) {
  const ov = d.acc.accuracy.filter((r) => r.scope === 'overall')
  const by = Object.fromEntries(ov.map((r) => [r.model, r]))
  const g = d.grid.filter((r) => r.scope === 'ALL' && r.scenario === 'base' && r.lead_time === 7 && r.service_level === 0.95)
  const gm = Object.fromEntries(g.map((r) => [r.model, r]))
  const sav = 1 - gm.lgbm.total_cost / gm.snaive.total_cost
  const top = d.risk[0]
  return (
    <>
      <div className="grid g4">
        <div className="card kpi"><div className="l">WAPE – LightGBM</div><div className="v">{pct(by.lgbm.wape)}</div><div className="d">vs {pct(by.snaive.wape)} seasonal naive</div></div>
        <div className="card kpi"><div className="l">90% interval coverage</div><div className="v">{pct(by.lgbm.cov90, 0)}</div><div className="d">80% interval: {pct(by.lgbm.cov80, 0)}</div></div>
        <div className="card kpi"><div className="l">Fill rate @ 95% target, L=7d</div><div className="v">{pct(gm.lgbm.fill_rate)}</div><div className="d">seasonal naive: {pct(gm.snaive.fill_rate)}</div></div>
        <div className="card kpi"><div className="l">Simulated total cost vs naive</div><div className="v good">−{(sav * 100).toFixed(0)}%</div><div className="d">${fmt(gm.lgbm.total_cost)} vs ${fmt(gm.snaive.total_cost)} (oracle ${fmt(gm.oracle.total_cost)})</div></div>
      </div>
      <h2>The five questions</h2>
      <div className="grid g2">
        <div className="card"><h3>1. Expected demand per product × store</h3><p className="sub">{d.meta.n_series} series, next {d.meta.horizon} days ({d.meta.fwd_start} → {d.meta.fwd_end})</p><button onClick={() => go(1)}>Open forecast explorer →</button></div>
        <div className="card"><h3>2. How uncertain is it?</h3><p className="sub">8 quantile levels; calibration and pinball loss by model</p><button onClick={() => go(2)}>Open model comparison →</button></div>
        <div className="card"><h3>3. Which products risk stockout?</h3><p className="sub">Highest risk now: <b>{top.item_id}</b> @ {top.store_id} (score {top.risk_score})</p><button onClick={() => go(5)}>Open risk ranking →</button></div>
        <div className="card"><h3>4. Replenishment vs service level</h3><p className="sub">Reorder point, safety stock and order-up-to level; live simulator</p><button onClick={() => go(3)}>Open simulator →</button></div>
        <div className="card"><h3>5. Excess vs insufficient stock ($)</h3><p className="sub">Holding vs lost-sales cost under demand/lead-time scenarios</p><button onClick={() => go(4)}>Open scenarios →</button></div>
      </div>
      <h2>Key finding</h2>
      <p className="note">A model with the lowest forecast error does not automatically give the cheapest replenishment decisions. In the {d.meta.backtest_days}-day out-of-sample replay, ETS beats the seasonal baselines on WAPE but is the most expensive policy at a 95% target; plain seasonal naive ranks higher on cost than on accuracy. Decisions are driven by the upper tail of the demand distribution and by how well each model's safety-stock buffer is calibrated. See <a href="#" onClick={(e) => { e.preventDefault(); go(2) }}>Model comparison</a> and <a href="#" onClick={(e) => { e.preventDefault(); go(4) }}>Scenarios</a>.</p>
    </>
  )
}
