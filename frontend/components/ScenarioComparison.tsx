"use client";

import { useMemo, useState } from "react";
import { Download, GitCompareArrows, Play } from "lucide-react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiRequest } from "@/lib/api";

type Data = Record<string, any>;
const initial = [
  { name: "Downside", base_monthly_revenue: 250000, gross_margin: .32, fixed_monthly_cost: 125000, monthly_growth_rate: -.005, marketing_lift: 0, months: 12, simulations: 5000 },
  { name: "Base case", base_monthly_revenue: 250000, gross_margin: .34, fixed_monthly_cost: 120000, monthly_growth_rate: .012, marketing_lift: .003, months: 12, simulations: 5000 },
  { name: "Upside", base_monthly_revenue: 250000, gross_margin: .37, fixed_monthly_cost: 118000, monthly_growth_rate: .025, marketing_lift: .008, months: 12, simulations: 5000 }
];
const money = (value?: number) => typeof value === "number" ? "$" + value.toLocaleString("en-US", { maximumFractionDigits: 0 }) : "—";

export default function ScenarioComparison() {
  const [scenarios, setScenarios] = useState(initial);
  const [result, setResult] = useState<Data | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  function update(index: number, key: string, value: string | number) {
    setScenarios((current) => current.map((item, i) => i === index ? { ...item, [key]: value } : item));
  }

  async function run() {
    setBusy(true); setError("");
    try { setResult(await apiRequest<Data>("scenario/compare", { method: "POST", body: JSON.stringify({ scenarios }) })); }
    catch (e) { setError(e instanceof Error ? e.message : "Scenario comparison failed."); }
    finally { setBusy(false); }
  }

  const chartData = useMemo(() => {
    if (!result) return [];
    return result.scenarios[0].summary.map((row: Data, index: number) => {
      const point: Data = { month: "M" + row.month };
      result.scenarios.forEach((item: Data) => { point[item.name] = item.summary[index]?.revenue_median; });
      return point;
    });
  }, [result]);

  function download() {
    if (!result) return;
    const rows = result.scenarios.map((item: Data) => ({ name: item.name, ...item.assumptions, ...item.totals }));
    const columns = Object.keys(rows[0]);
    const csv = [columns.join(","), ...rows.map((row: Data) => columns.map((key) => JSON.stringify(row[key] ?? "")).join(","))].join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    const anchor = document.createElement("a"); anchor.href = url; anchor.download = "orion_scenario_comparison.csv"; anchor.click(); URL.revokeObjectURL(url);
  }

  return <div>
    <div className="section-head"><div><div className="section-kicker">06 / SCENARIO INTELLIGENCE</div><div className="section-title">Scenario comparison studio</div><div className="section-copy">Compare downside, base and upside operating assumptions using a consistent Monte Carlo simulation configuration.</div></div><span className="panel-badge">3 CASES · MONTE CARLO</span></div>
    {error && <div className="notice error-notice" style={{ marginBottom: 12 }}>{error}</div>}
    <div className="grid-3">
      {scenarios.map((item, index) => <section className="panel" key={item.name}>
        <div className="panel-head"><div><div className="panel-title">{item.name}</div><div className="panel-subtitle">Scenario assumptions</div></div><span className="panel-badge">0{index + 1}</span></div>
        <label className="form-label">MONTHLY REVENUE ($)</label><input className="input" type="number" min="10000" value={item.base_monthly_revenue} onChange={(event) => update(index, "base_monthly_revenue", Number(event.target.value))}/>
        <label className="form-label" style={{ marginTop: 10 }}>GROSS MARGIN</label><input className="input" type="number" min=".05" max=".85" step=".01" value={item.gross_margin} onChange={(event) => update(index, "gross_margin", Number(event.target.value))}/>
        <label className="form-label" style={{ marginTop: 10 }}>FIXED MONTHLY COST ($)</label><input className="input" type="number" min="0" value={item.fixed_monthly_cost} onChange={(event) => update(index, "fixed_monthly_cost", Number(event.target.value))}/>
        <label className="form-label" style={{ marginTop: 10 }}>MONTHLY GROWTH</label><input className="input" type="number" min="-.15" max=".15" step=".001" value={item.monthly_growth_rate} onChange={(event) => update(index, "monthly_growth_rate", Number(event.target.value))}/>
        <label className="form-label" style={{ marginTop: 10 }}>MARKETING LIFT</label><input className="input" type="number" min="-.1" max=".1" step=".001" value={item.marketing_lift} onChange={(event) => update(index, "marketing_lift", Number(event.target.value))}/>
      </section>)}
    </div>
    <div className="panel" style={{ marginTop: 13 }}>
      <div className="form-grid">
        <div><label className="form-label">SIMULATION HORIZON</label><select className="select" value={scenarios[0].months} onChange={(event) => setScenarios((current) => current.map((item) => ({ ...item, months: Number(event.target.value) })))}>{[6,9,12,18,24,36].map((n) => <option key={n} value={n}>{n} months</option>)}</select></div>
        <div style={{ display: "flex", alignItems: "end", gap: 8, flexWrap: "wrap" }}><button className="action-button" onClick={run} disabled={busy}><Play size={12}/>{busy ? "Simulating..." : "Run scenario comparison"}</button>{result && <button className="ghost-button" onClick={download}><Download size={12}/>Export comparison</button>}</div>
      </div>
    </div>
    {result && <>
      <div className="section-head"><div><div className="section-kicker">COMPARATIVE RESULTS</div><div className="section-title">Operating outcomes by scenario</div><div className="section-copy">All cases use the same simulation count and random seed for reproducibility.</div></div><span className="panel-badge">SAVED TO ARCHIVE</span></div>
      <div className="grid-3">{result.scenarios.map((item: Data) => <div className="metric-card" key={item.name}><div className="metric-label">{item.name} · median profit</div><div className="metric-value" style={{ fontSize: 21 }}>{money(item.totals.profit_median)}</div><div className="metric-note">Positive profit probability: {(item.totals.probability_positive_profit * 100).toFixed(1)}%</div></div>)}</div>
      <section className="panel" style={{ marginTop: 13 }}>
        <div className="panel-head"><div><div className="panel-title">Median revenue paths</div><div className="panel-subtitle">Monthly median revenue across the three scenarios</div></div><span className="panel-badge">COMPARISON</span></div>
        <div className="chart-wrap" style={{ height: 320 }}><ResponsiveContainer width="100%" height="100%"><AreaChart data={chartData}><CartesianGrid stroke="rgba(147,171,191,.1)" vertical={false}/><XAxis dataKey="month" tick={{ fill: "#8197a9", fontSize: 9 }} axisLine={false} tickLine={false}/><YAxis tick={{ fill: "#8197a9", fontSize: 9 }} axisLine={false} tickLine={false}/><Tooltip formatter={(value: number) => money(value)} contentStyle={{ background: "#102235", border: "1px solid #29465a", borderRadius: 10, fontSize: 10 }}/><Area dataKey="Downside" stroke="#dcae71" fill="#dcae71" fillOpacity={.05}/><Area dataKey="Base case" stroke="#69e1b3" fill="#69e1b3" fillOpacity={.08}/><Area dataKey="Upside" stroke="#7ba8ec" fill="#7ba8ec" fillOpacity={.05}/></AreaChart></ResponsiveContainer></div>
      </section>
      <section className="panel" style={{ marginTop: 13 }}><div className="panel-head"><div><div className="panel-title">Outcome comparison</div><div className="panel-subtitle">Cumulative distribution summaries</div></div></div><div style={{ overflowX: "auto" }}><table className="data-table"><thead><tr><th>SCENARIO</th><th>REVENUE P10</th><th>REVENUE MEDIAN</th><th>REVENUE P90</th><th>PROFIT MEDIAN</th><th>POSITIVE PROFIT</th></tr></thead><tbody>{result.scenarios.map((item: Data) => <tr key={item.name}><td>{item.name}</td><td>{money(item.totals.revenue_p10)}</td><td>{money(item.totals.revenue_median)}</td><td>{money(item.totals.revenue_p90)}</td><td>{money(item.totals.profit_median)}</td><td>{(item.totals.probability_positive_profit * 100).toFixed(1)}%</td></tr>)}</tbody></table></div></section>
    </>}
  </div>;
}
