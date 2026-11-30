"use client";

import { useState } from "react";
import { Download, TrendingUp } from "lucide-react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiRequest } from "@/lib/api";

type Data = Record<string, any>;

function money(value?: number) {
  return typeof value === "number" ? "$" + value.toLocaleString("en-US", { maximumFractionDigits: 0 }) : "—";
}

export default function ForecastingStudio() {
  const [horizon, setHorizon] = useState(12);
  const [result, setResult] = useState<Data | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function generate() {
    setBusy(true); setError("");
    try { setResult(await apiRequest<Data>("forecast?horizon=" + horizon)); }
    catch (e) { setError(e instanceof Error ? e.message : "Forecast failed."); }
    finally { setBusy(false); }
  }

  function download() {
    if (!result?.forecast?.length) return;
    const columns = ["date", "forecast", "lower", "upper"];
    const csv = [columns.join(","), ...result.forecast.map((row: Data) => columns.map((key) => row[key]).join(","))].join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    const anchor = document.createElement("a"); anchor.href = url; anchor.download = "orion_revenue_forecast.csv"; anchor.click(); URL.revokeObjectURL(url);
  }

  const chart = result ? [
    ...result.validation.map((row: Data) => ({ month: new Date(row.date).toLocaleDateString("en-US", { month: "short", year: "2-digit" }), observed: row.actual, forecast: null })),
    ...result.forecast.map((row: Data) => ({ month: new Date(row.date).toLocaleDateString("en-US", { month: "short", year: "2-digit" }), observed: null, forecast: row.forecast }))
  ] : [];

  return <div>
    <div className="section-head"><div><div className="section-kicker">04 / FORECASTING</div><div className="section-title">Revenue outlook</div><div className="section-copy">Choose a forecast horizon, inspect chronological holdout diagnostics and export the projection with approximate uncertainty bands.</div></div><span className="panel-badge">RIDGE · RECURSIVE</span></div>
    <div className="panel">
      <div className="form-grid">
        <div><label className="form-label">FORECAST HORIZON</label><select className="select" value={horizon} onChange={(event) => setHorizon(Number(event.target.value))}>{[3,6,9,12,18,24].map((n) => <option key={n} value={n}>{n} months</option>)}</select></div>
        <div style={{ display: "flex", alignItems: "end" }}><button className="action-button" onClick={generate} disabled={busy}><TrendingUp size={13}/>{busy ? "Generating..." : "Generate forecast"}</button></div>
      </div>
      {error && <div className="notice error-notice" style={{ marginTop: 12 }}>{error}</div>}
    </div>
    {result && <>
      <div className="metric-grid" style={{ marginTop: 13 }}>
        <div className="metric-card"><div className="metric-label">Holdout MAE</div><div className="metric-value">{money(result.metrics.holdout_mae)}</div><div className="metric-note">Mean absolute error</div></div>
        <div className="metric-card"><div className="metric-label">Holdout RMSE</div><div className="metric-value">{money(result.metrics.holdout_rmse)}</div><div className="metric-note">Root mean squared error</div></div>
        <div className="metric-card"><div className="metric-label">Holdout MAPE</div><div className="metric-value">{Number(result.metrics.holdout_mape_percent).toFixed(1)}%</div><div className="metric-note">Mean absolute percentage error</div></div>
        <div className="metric-card"><div className="metric-label">Seasonal naive MAE</div><div className="metric-value">{money(result.metrics.seasonal_naive_mae)}</div><div className="metric-note">Baseline benchmark</div></div>
      </div>
      <section className="panel" style={{ marginTop: 13 }}>
        <div className="panel-head"><div><div className="panel-title">Observed and projected revenue</div><div className="panel-subtitle">{horizon}-month forecast · prediction bands are approximate, not calibrated guarantees</div></div><button className="ghost-button" onClick={download}><Download size={12}/>Export CSV</button></div>
        <div className="chart-wrap" style={{ height: 330 }}><ResponsiveContainer width="100%" height="100%"><AreaChart data={chart}><CartesianGrid stroke="rgba(147,171,191,.1)" vertical={false}/><XAxis dataKey="month" tick={{ fill: "#8197a9", fontSize: 9 }} axisLine={false} tickLine={false}/><YAxis tick={{ fill: "#8197a9", fontSize: 9 }} axisLine={false} tickLine={false}/><Tooltip formatter={(value: number) => money(value)} contentStyle={{ background: "#102235", border: "1px solid #29465a", borderRadius: 10, fontSize: 10 }}/><Area dataKey="observed" name="Observed" stroke="#69e1b3" fill="#69e1b3" fillOpacity={.1} connectNulls={false}/><Area dataKey="forecast" name="Forecast" stroke="#e7bd75" strokeDasharray="5 4" fill="#e7bd75" fillOpacity={.08} connectNulls={false}/></AreaChart></ResponsiveContainer></div>
        <div style={{ overflowX: "auto" }}><table className="data-table"><thead><tr><th>PERIOD</th><th>FORECAST</th><th>LOWER BAND</th><th>UPPER BAND</th></tr></thead><tbody>{result.forecast.map((row: Data) => <tr key={row.date}><td>{new Date(row.date).toLocaleDateString("en-US", { month: "short", year: "numeric" })}</td><td>{money(row.forecast)}</td><td>{money(row.lower)}</td><td>{money(row.upper)}</td></tr>)}</tbody></table></div>
      </section>
    </>}
  </div>;
}
