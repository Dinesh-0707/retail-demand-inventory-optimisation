import { useEffect, useState } from 'react'

const base = import.meta.env.BASE_URL
const get = (f) => fetch(`${base}data/${f}`).then((r) => { if (!r.ok) throw new Error(`${f}: ${r.status}`); return r.json() })

export function useData() {
  const [d, setD] = useState(null), [err, setErr] = useState(null)
  useEffect(() => {
    Promise.all([get('meta.json'), get('accuracy.json'), get('sim_grid.json'), get('risk.json'), get('series.json')])
      .then(([meta, acc, grid, risk, series]) => setD({ meta, acc, grid, risk, series }))
      .catch(setErr)
  }, [])
  return { d, err }
}

export const MODEL_COLORS = { snaive: '#9a9a9a', savg4: '#c28b00', ets: '#7c5cbf', lgbm: '#0b6e99', lgbm_recon: '#2a9d8f', oracle: '#222' }
export const fmt = (v, n = 0) => (v == null || Number.isNaN(v) ? '–' : Number(v).toLocaleString(undefined, { maximumFractionDigits: n, minimumFractionDigits: n }))
export const pct = (v, n = 1) => (v == null ? '–' : `${(v * 100).toFixed(n)}%`)
export const addDays = (iso, k) => { const d = new Date(iso + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + k); return d.toISOString().slice(0, 10) }
