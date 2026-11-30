"use client";

import { useState } from "react";
import { Download, Plus, Target, Trash2 } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiRequest } from "@/lib/api";

type Data = Record<string, any>;
const initial = [
  { channel: "Paid Search", marginal_return: 2.55, min_share: .05, max_share: .35 },
  { channel: "Lifecycle CRM", marginal_return: 2.25, min_share: .05, max_share: .30 },
  { channel: "Partnerships", marginal_return: 1.95, min_share: .03, max_share: .25 },
  { channel: "Content & SEO", marginal_return: 1.62, min_share: .02, max_share: .20 }
];
const money = (value?: number) => typeof value === "number" ? "$" + value.toLocaleString("en-US", { maximumFractionDigits: 0 }) : "—";

export default function OptimisationStudio() {
  const [budget, setBudget] = useState(500000);
  const [channels, setChannels] = useState(initial);
  const [result, setResult] = useState<Data | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  function update(index: number, key: string, value: string | number) {
    setChannels((current) => current.map((item, i) => i === index ? { ...item, [key]: value } : item));
  }
  function addChannel() {
    if (channels.length >= 12) return;
    setChannels((current) => [...current, { channel: "New channel " + (current.length + 1), marginal_return: 1.5, min_share: 0, max_share: .25 }]);
  }
  function removeChannel(index: number) {
    setChannels((current) => current.filter((_, i) => i !== index));
  }

  const minimumTotal = channels.reduce((sum, item) => sum + item.min_share, 0);
  const maximumTotal = channels.reduce((sum, item) => sum + item.max_share, 0);
  const boundsValid = minimumTotal <= 1.000001 && maximumTotal >= .999999 &&
    channels.every((item) => item.channel.trim().length >= 2 && item.min_share <= item.max_share);

  async function optimise() {
    setBusy(true); setError("");
    try {
      setResult(await apiRequest<Data>("optimise", {
        method: "POST",
        body: JSON.stringify({ budget, channels })
      }));
    } catch (e) { setError(e instanceof Error ? e.message : "Optimisation failed."); }
    finally { setBusy(false); }
  }

  function download() {
    if (!result?.allocation?.length) return;
    const columns = Object.keys(result.allocation[0]);
    const csv = [columns.join(","), ...result.allocation.map((row: Data) => columns.map((key) => JSON.stringify(row[key] ?? "")).join(","))].join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    const anchor = document.createElement("a"); anchor.href = url; anchor.download = "orion_optimised_budget.csv"; anchor.click(); URL.revokeObjectURL(url);
  }

  return <div>
    <div className="section-head"><div><div className="section-kicker">07 / CONSTRAINED OPTIMISATION</div><div className="section-title">Resource allocation engine</div><div className="section-copy">Edit channel returns and allocation bounds. The HiGHS solver finds the optimum for the assumptions you supply.</div></div><span className="panel-badge">SCIPY · HIGHS</span></div>
    <div className="panel">
      <div className="form-grid">
        <div><label className="form-label">AVAILABLE BUDGET ($)</label><input className="input" type="number" min="10000" max="100000000" value={budget} onChange={(event) => setBudget(Number(event.target.value))}/></div>
        <div style={{ display: "flex", alignItems: "end" }}><button className="ghost-button" onClick={addChannel} disabled={channels.length >= 12}><Plus size={12}/>Add channel</button></div>
      </div>
      <div style={{ overflowX: "auto", marginTop: 14 }}><table className="data-table"><thead><tr><th>CHANNEL</th><th>MARGINAL RETURN</th><th>MIN SHARE</th><th>MAX SHARE</th><th></th></tr></thead><tbody>{channels.map((item, index) => <tr key={index}><td><input className="input" value={item.channel} onChange={(event) => update(index, "channel", event.target.value)} style={{ minWidth: 130 }}/></td><td><input className="input" type="number" min=".01" max="20" step=".05" value={item.marginal_return} onChange={(event) => update(index, "marginal_return", Number(event.target.value))} style={{ width: 105 }}/></td><td><input className="input" type="number" min="0" max="1" step=".01" value={item.min_share} onChange={(event) => update(index, "min_share", Number(event.target.value))} style={{ width: 85 }}/></td><td><input className="input" type="number" min="0" max="1" step=".01" value={item.max_share} onChange={(event) => update(index, "max_share", Number(event.target.value))} style={{ width: 85 }}/></td><td><button className="ghost-button" onClick={() => removeChannel(index)} disabled={channels.length <= 1} aria-label={"Remove " + item.channel}><Trash2 size={12}/></button></td></tr>)}</tbody></table></div>
      <div className="notice" style={{ marginTop: 12 }}>Minimum shares: {(minimumTotal * 100).toFixed(1)}% · Maximum shares: {(maximumTotal * 100).toFixed(1)}%. The feasible allocation must fit between these totals. Marginal returns are user-supplied assumptions, not causal estimates.</div>
      {error && <div className="notice error-notice" style={{ marginTop: 10 }}>{error}</div>}
      <button className="action-button" style={{ marginTop: 13 }} onClick={optimise} disabled={busy || !boundsValid || budget < 10000}><Target size={13}/>{busy ? "Solving..." : "Optimise allocation"}</button>
    </div>
    {result && <>
      <div className="metric-grid" style={{ marginTop: 13 }}>
        <div className="metric-card"><div className="metric-label">Allocated budget</div><div className="metric-value">{money(result.allocated)}</div><div className="metric-note">Out of {money(result.budget)}</div></div>
        <div className="metric-card"><div className="metric-label">Expected contribution</div><div className="metric-value">{money(result.expected_contribution)}</div><div className="metric-note">Before budget cost</div></div>
        <div className="metric-card"><div className="metric-label">Expected net contribution</div><div className="metric-value">{money(result.expected_net_contribution)}</div><div className="metric-note">After budget cost</div></div>
        <div className="metric-card"><div className="metric-label">Unallocated budget</div><div className="metric-value">{money(result.unallocated)}</div><div className="metric-note">Remaining within constraints</div></div>
      </div>
      <section className="panel" style={{ marginTop: 13 }}>
        <div className="panel-head"><div><div className="panel-title">Optimised channel allocation</div><div className="panel-subtitle">Optimal only for the supplied linear returns and constraints</div></div><button className="ghost-button" onClick={download}><Download size={12}/>Export CSV</button></div>
        <div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><BarChart data={result.allocation} margin={{ left: 8, right: 10 }}><CartesianGrid stroke="rgba(147,171,191,.1)" vertical={false}/><XAxis dataKey="channel" tick={{ fill: "#8197a9", fontSize: 9 }} axisLine={false} tickLine={false}/><YAxis tick={{ fill: "#8197a9", fontSize: 9 }} axisLine={false} tickLine={false}/><Tooltip formatter={(value: number) => money(value)} contentStyle={{ background: "#102235", border: "1px solid #29465a", borderRadius: 10, fontSize: 10 }}/><Bar dataKey="allocation" fill="#69e1b3" radius={[5,5,0,0]}/></BarChart></ResponsiveContainer></div>
        <div style={{ overflowX: "auto" }}><table className="data-table"><thead><tr><th>CHANNEL</th><th>ALLOCATION</th><th>SHARE</th><th>MARGINAL RETURN</th><th>EXPECTED CONTRIBUTION</th></tr></thead><tbody>{result.allocation.map((row: Data) => <tr key={row.channel}><td>{row.channel}</td><td>{money(row.allocation)}</td><td>{(row.budget_share * 100).toFixed(1)}%</td><td>{Number(row.marginal_return).toFixed(2)}×</td><td>{money(row.expected_contribution)}</td></tr>)}</tbody></table></div>
      </section>
    </>}
  </div>;
}
