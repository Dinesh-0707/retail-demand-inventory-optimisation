import React, { useState } from 'react'
import { useData } from './lib/data.js'
import Overview from './tabs/Overview.jsx'
import Forecast from './tabs/Forecast.jsx'
import Models from './tabs/Models.jsx'
import Simulator from './tabs/Simulator.jsx'
import Scenarios from './tabs/Scenarios.jsx'
import Risk from './tabs/Risk.jsx'
import About from './tabs/About.jsx'

const TABS = [['Overview', Overview], ['Forecast explorer', Forecast], ['Model comparison', Models], ['Replenishment simulator', Simulator], ['Scenarios', Scenarios], ['Stockout risk', Risk], ['Method & limits', About]]

export default function App() {
  const { d, err } = useData()
  const [tab, setTab] = useState(0)
  const Tab = TABS[tab][1]
  return (
    <>
      <header>
        <h1>Retail Demand, Pricing &amp; Inventory Optimisation Engine</h1>
        <p>Forecast → uncertainty → replenishment policy → simulated cost. M5-format demo data.</p>
      </header>
      <nav>{TABS.map(([n], i) => <button key={n} className={i === tab ? 'on' : ''} onClick={() => setTab(i)}>{n}</button>)}</nav>
      <main>
        {d && <div className="banner"><b>Demo data:</b> {d.meta.data_note} Cost parameters are assumptions, not observed. Results show the method, not real-retailer performance.</div>}
        {err && <p className="bad">Failed to load data: {String(err)}. Run the Python pipeline, then <code>python -m rdie.export_web</code>.</p>}
        {!d && !err && <p>Loading…</p>}
        {d && <Tab d={d} go={setTab} />}
      </main>
    </>
  )
}
