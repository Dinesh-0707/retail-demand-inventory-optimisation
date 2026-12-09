// Checks the JS simulator against Python-generated fixtures (public/data/parity.json + series.json).
import { readFileSync } from 'node:fs'
import { simulateSeries } from '../src/lib/sim.js'

const dir = new URL('../public/data/', import.meta.url)
const series = JSON.parse(readFileSync(new URL('series.json', dir)))
const parity = JSON.parse(readFileSync(new URL('parity.json', dir)))
const meta = JSON.parse(readFileSync(new URL('meta.json', dir)))
let bad = 0
for (const p of parity) {
  const s = series.find((x) => x.id === p.series)
  const cr = meta.costs.categories[s.cat]
  const m = s.bt[p.model]
  // JSON values are rounded to 2 dp, so allow a small tolerance
  const r = simulateSeries(s.actual, m.mu, m.sd, { unitCost: s.price * cr.cost_ratio, price: s.price, holdRate: cr.hold_rate, goodwill: meta.costs.goodwill, orderCost: meta.costs.order_cost }, { sl: p.sl, L: p.lt, R: 7, shock: p.shock, ltCv: 0, seed: 0 })
  const rel = Math.abs(r.total - p.total) / Math.max(p.total, 1e-6)
  const ok = rel < 0.03
  if (!ok) bad++
  console.log(`${ok ? 'OK ' : 'BAD'} ${p.series} ${p.model} sl=${p.sl} L=${p.lt}  js=${r.total.toFixed(2)} py=${p.total.toFixed(2)}  rel=${(rel * 100).toFixed(2)}%`)
}
if (bad) { console.error(`${bad} parity failures`); process.exit(1) }
console.log('JS simulator matches Python within tolerance')
