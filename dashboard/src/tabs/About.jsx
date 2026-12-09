import React from 'react'

export default function About({ d }) {
  return (
    <div style={{ maxWidth: 860 }}>
      <h2>What is in this system</h2>
      <ul className="q">
        <li><b>Data:</b> M5 (Walmart) schema: daily item-store sales, calendar/events/SNAP, weekly prices. This demo uses a synthetic generator with the exact M5 columns; real M5 CSVs drop in unchanged. {d.meta.n_series} item-store series, {d.meta.n_items} items, {d.meta.n_stores} stores.</li>
        <li><b>Features (SQL/DuckDB):</b> lags 28–364, same-weekday means, rolling mean/std/zero-share windows ending at lag 28, price ratios, calendar and events. Every sales-derived feature is ≥ 28 days old, so a 28-day window cannot see its own actuals.</li>
        <li><b>Models:</b> seasonal naive, 4-week seasonal average, ETS (Holt-Winters), global LightGBM (Tweedie point + 8 quantile models), and a WLS hierarchical reconciliation of ETS aggregates with LightGBM bottom forecasts.</li>
        <li><b>Validation:</b> rolling-origin, 3 × 28-day windows, all models refit per origin. Metrics: WAPE, MAE, RMSSE/WRMSSE, pinball loss, interval coverage.</li>
        <li><b>Inventory simulator:</b> periodic-review order-up-to policy; safety stock from the model's own uncertainty and a service-level z; lost sales; holding, lost-sales and order costs; demand-shock and lead-time-variability stress tests. The in-browser simulator is a JavaScript port of the Python one, checked for parity (<code>npm test</code>).</li>
      </ul>
      <h2>Limitations (read before trusting numbers)</h2>
      <ul className="q">
        <li>Synthetic data, so accuracy figures do not describe a real retailer. Re-run on real M5 data for real conclusions.</li>
        <li>Sales are used as demand. In real retail, stockouts censor sales and understate demand.</li>
        <li>Cost parameters (unit cost ratio, holding rate, goodwill penalty, order cost) are assumptions; policy ranking is more robust than absolute dollars.</li>
        <li>Daily σ is derived from the 5–95% quantile spread and aggregated assuming independence across days, which understates risk when errors are autocorrelated.</li>
        <li>Prices are used as known-in-advance features only. <b>No causal price elasticity is claimed</b>; that needs a credible causal design or a controlled price experiment.</li>
        <li>Risk scores rest on a simulated inventory position, not real on-hand data.</li>
      </ul>
      <p className="note">Generated {d.meta.generated}. Full documentation, model card and reproducible training instructions are in the repository's <code>docs/</code> folder.</p>
    </div>
  )
}
