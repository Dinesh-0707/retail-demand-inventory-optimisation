import React, { useState } from 'react'
import { fmt, pct } from '../lib/data.js'

export default function Risk({ d }) {
  const [cat, setCat] = useState('ALL'), [n, setN] = useState(25)
  const rows = d.risk.filter((r) => cat === 'ALL' || r.cat_id === cat).slice(0, n)
  return (
    <>
      <div className="controls">
        <label>Category<select value={cat} onChange={(e) => setCat(e.target.value)}>{['ALL', 'FOODS', 'HOBBIES', 'HOUSEHOLD'].map((c) => <option key={c}>{c}</option>)}</select></label>
        <label>Rows<select value={n} onChange={(e) => setN(+e.target.value)}>{[10, 25, 50, 100].map((c) => <option key={c}>{c}</option>)}</select></label>
      </div>
      <div className="card"><h3>Which products are most at risk of stockout?</h3>
        <p className="sub">Status-quo policy: seasonal-naive forecast, 90% service target, 7-day lead time. <b>risk score</b> (0–100) = 40% forward 14-day stockout probability given end-of-backtest inventory position + 30% simulated lost-sales $ + 30% stockout-day rate (all percentile-ranked). Position is simulated, not observed.</p>
        <table><thead><tr><th>Item @ store</th><th>Category</th><th>Risk</th><th>P(stockout, 14 d)</th><th>Days of cover</th><th>Stockout-day rate</th><th>Lost sales $</th><th>Avg daily demand</th><th>Demand CV</th><th>Zero-sales share</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.series_id}><td>{r.item_id} @ {r.store_id}</td><td>{r.cat_id}</td><td><b>{fmt(r.risk_score, 1)}</b></td><td>{pct(r.p_stockout_next_14d, 0)}</td><td>{fmt(r.days_of_cover, 1)}</td><td>{pct(r.stockout_day_rate)}</td><td>{fmt(r.lost_sales_cost)}</td><td>{fmt(r.avg_daily_demand, 2)}</td><td>{fmt(r.demand_cv, 2)}</td><td>{pct(r.zero_share, 0)}</td></tr>)}</tbody></table></div>
    </>
  )
}
