// JavaScript port of rdie.inventory.simulator (periodic-review order-up-to, lost sales).
// Parity with the Python implementation is checked by `npm test` (scripts/parity.mjs) for lt_cv = 0.

// Acklam's inverse normal CDF approximation (rel. error ~1e-9)
export function normInv(p) {
  const a = [-3.969683028665376e1, 2.209460984245205e2, -2.759285104469687e2, 1.38357751867269e2, -3.066479806614716e1, 2.506628277459239]
  const b = [-5.447609879822406e1, 1.615858368580409e2, -1.556989798598866e2, 6.680131188771972e1, -1.328068155288572e1]
  const c = [-7.784894002430293e-3, -3.223964580411365e-1, -2.400758277161838, -2.549732539343734, 4.374664141464968, 2.938163982698783]
  const d = [7.784695709041462e-3, 3.224671290700398e-1, 2.445134137142996, 3.754408661907416]
  const pl = 0.02425
  let q, r
  if (p < pl) { q = Math.sqrt(-2 * Math.log(p)); return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1) }
  if (p > 1 - pl) { q = Math.sqrt(-2 * Math.log(1 - p)); return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1) }
  q = p - 0.5; r = q * q
  return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)
}

function rng(seed) { // mulberry32 + Box-Muller
  let s = seed >>> 0
  const u = () => { s = (s + 0x6d2b79f5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296 }
  return () => Math.sqrt(-2 * Math.log(u() + 1e-12)) * Math.cos(2 * Math.PI * u())
}

const extend = (a, extra) => { const T = a.length; const out = a.slice(); for (let i = 0; i < extra; i++) out.push(a[T - 7 + (i % 7)]); return out }
const cumsum = (a) => { const o = [0]; for (const v of a) o.push(o[o.length - 1] + v); return o }

/** One series. cfg: {sl, L, R, shock, ltCv, seed}; cost: {unitCost, price, holdRate, goodwill, orderCost} */
export function simulateSeries(actual, mu, sd, cost, cfg, trace = false) {
  const T = actual.length, { L, R } = cfg, P = L + R
  const cmu = cumsum(extend(mu, P + 1)), cvar = cumsum(extend(sd, P + 1).map((x) => x * x))
  const z = normInv(Math.min(Math.max(cfg.sl, 1e-6), 1 - 1e-6))
  const orderUpTo = (t) => cmu[t + P] - cmu[t] + z * Math.sqrt(cvar[t + P] - cvar[t])
  const randn = rng(cfg.seed ?? 0)
  const arr = new Float64Array(T + 4 * Math.max(L, 1) + 8)
  let onHand = orderUpTo(0), onOrder = 0
  let sold = 0, lost = 0, demandTot = 0, stockDays = 0, invSum = 0, nOrders = 0, cycFlag = false, cycOut = 0, nCyc = 0
  const inv = [], orders = [], lostSeries = []
  for (let t = 0; t < T; t++) {
    onHand += arr[t]; onOrder -= arr[t]
    let placed = 0
    if (t % R === 0) {
      if (t > 0) { cycOut += cycFlag ? 1 : 0; nCyc++; cycFlag = false }
      const q = Math.max(orderUpTo(t) - (onHand + onOrder), 0)
      if (q > 1e-9) {
        const lt = cfg.ltCv > 0 ? Math.min(Math.max(Math.round(L * (1 + cfg.ltCv * randn())), 1), 3 * L) : L
        arr[t + lt] += q; onOrder += q; nOrders++; placed = q
      }
    }
    const d = actual[t] * cfg.shock
    const s = Math.min(onHand, d), l = d - s
    onHand -= s; sold += s; lost += l; demandTot += d
    if (l > 1e-9) { stockDays++; cycFlag = true }
    invSum += onHand
    if (trace) { inv.push(onHand); orders.push(placed); lostSeries.push(l) }
  }
  cycOut += cycFlag ? 1 : 0; nCyc++
  const hold = invSum * cost.unitCost * cost.holdRate / 365
  const lostC = lost * ((cost.price - cost.unitCost) + cost.goodwill * cost.price)
  const ordC = nOrders * cost.orderCost
  return { sold, lost, demand: demandTot, stockDays, avgInv: invSum / T, hold, lostC, ordC, total: hold + lostC + ordC, cycOut: cycOut / nCyc, T, inv, orders, lostSeries }
}

/** Aggregate many series -> KPIs */
export function simulatePortfolio(list, modelKey, cfg, costParams) {
  let sold = 0, demand = 0, stockDays = 0, avgInv = 0, hold = 0, lostC = 0, ordC = 0, lost = 0, cyc = 0, T = 0
  for (const s of list) {
    const m = modelKey === 'oracle' ? { mu: s.actual, sd: s.actual.map(() => 0) } : s.bt[modelKey]
    const cr = costParams.cats[s.cat]
    const r = simulateSeries(s.actual, m.mu, m.sd, { unitCost: s.price * cr.cost_ratio, price: s.price, holdRate: cr.hold_rate, goodwill: costParams.goodwill, orderCost: costParams.orderCost }, cfg)
    sold += r.sold; demand += r.demand; stockDays += r.stockDays; avgInv += r.avgInv; hold += r.hold; lostC += r.lostC; ordC += r.ordC; lost += r.lost; cyc += r.cycOut; T = r.T
  }
  const n = list.length
  return { fillRate: sold / Math.max(demand, 1e-9), stockoutDayRate: stockDays / (n * T), cycleSL: 1 - cyc / n, avgInv, hold, lostC, ordC, total: hold + lostC + ordC, lostUnits: lost }
}

/** Closed-form policy levels from a forecast window (per series). */
export function policyLevels(mu, sd, sl, L, R) {
  const z = normInv(sl), sum = (a, n) => a.slice(0, n).reduce((x, y) => x + y, 0), sumSq = (a, n) => a.slice(0, n).reduce((x, y) => x + y * y, 0)
  const ss = z * Math.sqrt(sumSq(sd, L))
  return { z, leadTimeDemand: sum(mu, L), safetyStock: ss, reorderPoint: sum(mu, L) + ss, orderUpTo: sum(mu, L + R) + z * Math.sqrt(sumSq(sd, L + R)) }
}

/** daily sigma from a 5-95% quantile forecast, same floor as Python */
export const sigmaFromQ = (q05, q95, mu) => mu.map((m, i) => Math.max((q95[i] - q05[i]) / (2 * 1.6449), 0.5 * Math.sqrt(Math.max(m, 0.05))))
