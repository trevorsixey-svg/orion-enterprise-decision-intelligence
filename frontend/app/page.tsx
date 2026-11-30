"use client";

import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Activity, ArrowUpRight, BarChart3, BrainCircuit, Calculator, ChartNoAxesCombined,
  CircleDollarSign, Database, FlaskConical, Gauge, GitBranch, LayoutDashboard, Menu,
  RefreshCw, Target, TrendingUp, Wallet, X, Zap
} from "lucide-react";
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer,
  Tooltip, XAxis, YAxis
} from "recharts";
import { apiRequest } from "@/lib/api";

type View = "Overview" | "Predictive" | "Causal" | "Forecasting" | "Bayesian Lab" | "Scenario Studio" | "Optimisation" | "Decision Archive";
type RecordData = Record<string, any>;
type Mode = "checking" | "connected" | "demo";

const navigation = [
  { label: "Overview" as View, icon: LayoutDashboard, group: "COMMAND" },
  { label: "Predictive" as View, icon: BrainCircuit, group: "INTELLIGENCE" },
  { label: "Causal" as View, icon: GitBranch, group: "INTELLIGENCE" },
  { label: "Forecasting" as View, icon: TrendingUp, group: "INTELLIGENCE" },
  { label: "Bayesian Lab" as View, icon: FlaskConical, group: "DECISION SCIENCE" },
  { label: "Scenario Studio" as View, icon: Calculator, group: "DECISION SCIENCE" },
  { label: "Optimisation" as View, icon: Target, group: "DECISION SCIENCE" },
  { label: "Decision Archive" as View, icon: Database, group: "GOVERNANCE" }
];

const previewTrend = [
  { month: "Jan", actual: 182, projected: null }, { month: "Feb", actual: 188, projected: null },
  { month: "Mar", actual: 191, projected: null }, { month: "Apr", actual: 198, projected: null },
  { month: "May", actual: 194, projected: null }, { month: "Jun", actual: 205, projected: null },
  { month: "Jul", actual: 211, projected: null }, { month: "Aug", actual: 217, projected: null },
  { month: "Sep", actual: 213, projected: null }, { month: "Oct", actual: 226, projected: null },
  { month: "Nov", actual: 231, projected: null }, { month: "Dec", actual: null, projected: 239 }
];

const money = (value?: number) => typeof value === "number"
  ? "$" + value.toLocaleString("en-US", { maximumFractionDigits: 0 }) : "—";
const pct = (value?: number) => typeof value === "number" ? (value * 100).toFixed(1) + "%" : "—";

function Heading({ kicker, title, copy, action }: { kicker: string; title: string; copy: string; action?: ReactNode }) {
  return <div className="section-head"><div><div className="section-kicker">{kicker}</div><div className="section-title">{title}</div><div className="section-copy">{copy}</div></div>{action}</div>;
}

function Panel({ title, subtitle, badge, children }: { title: string; subtitle: string; badge?: string; children: ReactNode }) {
  return <section className="panel"><div className="panel-head"><div><div className="panel-title">{title}</div><div className="panel-subtitle">{subtitle}</div></div>{badge && <span className="panel-badge">{badge}</span>}</div>{children}</section>;
}

function Metric({ label, value, note, icon: Icon, gold = false }: { label: string; value: string; note: string; icon: any; gold?: boolean }) {
  return <motion.div className="metric-card" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .25 }}>
    <div className="metric-label"><Icon size={13} color={gold ? "#e7bd75" : "#69e1b3"}/>{label}</div>
    <div className="metric-value">{value}</div><div className="metric-note">{note}</div>
  </motion.div>;
}

export default function OrionWorkspace() {
  const [view, setView] = useState<View>("Overview");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [mode, setMode] = useState<Mode>("checking");
  const [overview, setOverview] = useState<RecordData | null>(null);
  const [predictive, setPredictive] = useState<RecordData | null>(null);
  const [causal, setCausal] = useState<RecordData | null>(null);
  const [forecast, setForecast] = useState<RecordData | null>(null);
  const [bayesian, setBayesian] = useState<RecordData | null>(null);
  const [scenarioResult, setScenarioResult] = useState<RecordData | null>(null);
  const [optimisation, setOptimisation] = useState<RecordData | null>(null);
  const [runs, setRuns] = useState<RecordData[]>([]);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [scenario, setScenario] = useState({
    base_monthly_revenue: 250000, gross_margin: .34, fixed_monthly_cost: 120000,
    monthly_growth_rate: .012, marketing_lift: .003, months: 12, simulations: 5000
  });
  const [budget, setBudget] = useState(500000);
  const [experiment, setExperiment] = useState({
    conversions_a: 510, trials_a: 5000, conversions_b: 565, trials_b: 5000
  });

  const loadOverview = useCallback(async () => {
    try {
      const health = await apiRequest<RecordData>("health");
      if (health.status === "ok") {
        setMode("connected");
        setOverview(await apiRequest<RecordData>("overview"));
        void apiRequest<RecordData>("forecast?horizon=12").then(setForecast).catch(() => undefined);
      }
    } catch {
      setMode("demo");
    }
  }, []);

  const loadRuns = useCallback(async () => {
    try { setRuns(await apiRequest<RecordData[]>("runs?limit=40")); }
    catch { setRuns([]); }
  }, []);

  useEffect(() => { void loadOverview(); }, [loadOverview]);

  useEffect(() => {
    if (mode !== "connected") return;
    if (view === "Predictive" && !predictive) {
      void apiRequest<RecordData>("predictive").then(setPredictive).catch((e) => setError(e.message));
    }
    if (view === "Causal" && !causal) {
      void apiRequest<RecordData>("causal").then(setCausal).catch((e) => setError(e.message));
    }
    if (view === "Forecasting" && !forecast) {
      void apiRequest<RecordData>("forecast?horizon=12").then(setForecast).catch((e) => setError(e.message));
    }
    if (view === "Decision Archive") void loadRuns();
  }, [mode, view, predictive, causal, forecast, loadRuns]);

  const chartData = useMemo(() => {
    if (!forecast?.validation || !forecast?.forecast) return previewTrend;
    const validation = forecast.validation.map((row: RecordData) => ({
      month: new Date(row.date).toLocaleDateString("en-US", { month: "short" }),
      actual: row.actual / 1000,
      projected: null
    }));
    const projected = forecast.forecast.map((row: RecordData) => ({
      month: new Date(row.date).toLocaleDateString("en-US", { month: "short" }),
      actual: null,
      projected: row.forecast / 1000
    }));
    return [...validation, ...projected];
  }, [forecast]);

  async function execute<T>(task: () => Promise<T>, success: string, done: (value: T) => void) {
    setBusy(true); setError(""); setNotice("");
    try { done(await task()); setNotice(success); }
    catch (e) { setError(e instanceof Error ? e.message : "The request could not be completed."); }
    finally { setBusy(false); }
  }

  const refresh = async () => {
    setPredictive(null); setCausal(null); setForecast(null);
    await loadOverview(); await loadRuns();
    setNotice("Workspace refreshed."); setError("");
  };

  const apiLabel = mode === "connected" ? "API CONNECTED" : mode === "checking" ? "CHECKING SERVICE" : "DEMO PREVIEW";
  const groups = ["COMMAND", "INTELLIGENCE", "DECISION SCIENCE", "GOVERNANCE"];

  return <div className="app-shell">
    <aside className={"sidebar " + (mobileOpen ? "open" : "")}>
      <div className="brand"><div className="brand-mark">◇</div><div><div className="brand-name">ORION AI</div><div className="brand-sub">DECISION INTELLIGENCE</div></div></div>
      {groups.map((group) => <div key={group}><div className="nav-label">{group}</div><div className="nav-list">
        {navigation.filter((item) => item.group === group).map((item) => {
          const Icon = item.icon;
          return <button key={item.label} className={"nav-item " + (view === item.label ? "active" : "")} onClick={() => { setView(item.label); setMobileOpen(false); setError(""); setNotice(""); }}>
            <Icon size={16} strokeWidth={1.8}/>{item.label}
          </button>;
        })}
      </div></div>)}
      <div className="sidebar-bottom"><div className="environment-card"><div className="environment-title">ENVIRONMENT</div><div className="environment-value"><span className="status-dot" style={{ background: mode === "connected" ? "#69e1b3" : "#e7bd75" }}/>{mode === "connected" ? "Live API connection" : "Synthetic preview mode"}</div></div>
        <div className="sidebar-foot">ORION AI · v1.0<br/>Predictive · Causal · Probabilistic<br/>Human-led decision support</div>
      </div>
    </aside>

    <main className="main-area">
      <header className="topbar">
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <button className="ghost-button mobile-menu" onClick={() => setMobileOpen(!mobileOpen)} aria-label="Toggle navigation">{mobileOpen ? <X size={15}/> : <Menu size={15}/>}</button>
          <div className="breadcrumb">Workspace <span style={{ color: "#435a6c", margin: "0 7px" }}>/</span><strong>{view}</strong></div>
        </div>
        <div className="top-actions"><span className="connection-pill"><span className="status-dot" style={{ background: mode === "connected" ? "#69e1b3" : mode === "checking" ? "#7ca7d2" : "#e7bd75" }}/>{apiLabel}</span>
          <button className="ghost-button" onClick={refresh} disabled={busy}><RefreshCw size={13}/>{busy ? "Working" : "Refresh"}</button><div className="avatar">OR</div>
        </div>
      </header>

      <div className="content">
        <section className="hero"><div className="hero-orb"/><div className="hero-content">
          <div className="eyebrow">ENTERPRISE DECISION SYSTEM · CAUSAL & PREDICTIVE INTELLIGENCE</div>
          <h1>Decisions, backed by evidence.</h1>
          <p>One operating environment for predictive risk, causal impact, probabilistic forecasts and constrained resource decisions. Move from a signal to a defensible action with uncertainty visible at every step.</p>
          <div className="hero-chips"><span className="hero-chip">Predictive intelligence</span><span className="hero-chip">Causal inference</span><span className="hero-chip">Bayesian experimentation</span><span className="hero-chip">Scenario optimisation</span></div>
        </div></section>

        {error && <div className="notice error-notice" style={{ marginBottom: 12 }}>{error}</div>}
        {notice && <div className="notice" style={{ marginBottom: 12 }}>{notice}</div>}

        <AnimatePresence mode="wait">
          <motion.div key={view} initial={{ opacity: 0, y: 7 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -5 }} transition={{ duration: .18 }}>
            {view === "Overview" && <>
              <Heading kicker="01 / EXECUTIVE INTELLIGENCE" title="Enterprise performance" copy="A consolidated view of customer economics, churn exposure and revenue trajectory." action={<span className="panel-badge">{mode === "connected" ? "LIVE SYNTHETIC DATA" : "ILLUSTRATIVE PREVIEW"}</span>}/>
              <div className="metric-grid">
                <Metric label="Customer records" value={overview ? Number(overview.customer_records).toLocaleString() : "—"} note="Generated enterprise cohort" icon={Database}/>
                <Metric label="Average monthly spend" value={overview ? money(overview.average_monthly_spend) : "—"} note="Customer-level average" icon={Wallet}/>
                <Metric label="Observed churn rate" value={overview ? pct(overview.churn_rate) : "—"} note="Synthetic outcome distribution" icon={Activity} gold/>
                <Metric label="Latest monthly revenue" value={overview ? money(overview.latest_monthly_revenue) : "—"} note="Latest generated observation" icon={CircleDollarSign}/>
              </div>
              <div className="grid-2" style={{ marginTop: 13 }}>
                <Panel title="Revenue trajectory" subtitle={forecast ? "Chronological holdout and forward projection · $000s" : "Illustrative visual preview · $000s"} badge={forecast ? "API DATA" : "PREVIEW"}>
                  <div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><AreaChart data={chartData} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                    <defs><linearGradient id="orionRevenue" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#69e1b3" stopOpacity={.28}/><stop offset="100%" stopColor="#69e1b3" stopOpacity={0}/></linearGradient></defs>
                    <CartesianGrid stroke="rgba(147,171,191,.1)" vertical={false}/><XAxis dataKey="month" tick={{ fill: "#71879a", fontSize: 9 }} axisLine={false} tickLine={false}/><YAxis tick={{ fill: "#71879a", fontSize: 9 }} axisLine={false} tickLine={false}/>
                    <Tooltip contentStyle={{ background: "#102235", border: "1px solid #29465a", borderRadius: 10, color: "#eaf3f7", fontSize: 10 }}/>
                    <Area type="monotone" dataKey="actual" name="Observed" stroke="#69e1b3" strokeWidth={2.5} fill="url(#orionRevenue)" connectNulls={false}/>
                    <Area type="monotone" dataKey="projected" name="Projected" stroke="#e7bd75" strokeWidth={2} strokeDasharray="5 4" fill="transparent" connectNulls={false}/>
                  </AreaChart></ResponsiveContainer></div>
                  <div className="legend-row"><span><i className="legend-dot" style={{ background: "#69e1b3" }}/>Observed</span><span><i className="legend-dot" style={{ background: "#e7bd75" }}/>Projection</span></div>
                </Panel>
                <Panel title="Decision signals" subtitle="Patterns that deserve analytical attention" badge="INSIGHT">
                  <div className="signal-row"><div className="signal-icon"><Activity size={14}/></div><div><div className="signal-title">Customer retention</div><div className="signal-copy">Use predictive modelling to identify elevated churn risk and inspect holdout performance.</div></div></div>
                  <div className="signal-row"><div className="signal-icon"><GitBranch size={14}/></div><div><div className="signal-title">Campaign impact</div><div className="signal-copy">Separate observed differences from adjusted treatment-effect estimates.</div></div></div>
                  <div className="signal-row"><div className="signal-icon"><ChartNoAxesCombined size={14}/></div><div><div className="signal-title">Forward planning</div><div className="signal-copy">Stress-test revenue, margin and cost assumptions before allocating resources.</div></div></div>
                </Panel>
              </div>
              <Heading kicker="WORKSPACES" title="Move from analysis to action" copy="Open a decision module to run its analytical workflow."/>
              <div className="grid-3">
                {[{label:"Predictive intelligence",desc:"Churn classification and feature diagnostics",icon:BrainCircuit,target:"Predictive" as View},{label:"Causal intelligence",desc:"Adjusted treatment effects and balance",icon:GitBranch,target:"Causal" as View},{label:"Scenario studio",desc:"Monte Carlo financial stress testing",icon:FlaskConical,target:"Scenario Studio" as View}].map((item) => <button key={item.label} className="panel" style={{ textAlign: "left", cursor: "pointer" }} onClick={() => setView(item.target)}><item.icon size={19} color="#69e1b3"/><div className="panel-title" style={{ marginTop: 12 }}>{item.label}</div><div className="panel-subtitle">{item.desc}</div><div style={{ color: "#69e1b3", fontSize: 10, marginTop: 15 }}>Open workspace →</div></button>)}
              </div>
            </>}

            {view === "Predictive" && <>
              <Heading kicker="02 / PREDICTIVE INTELLIGENCE" title="Customer churn modelling" copy="Random Forest classification, holdout evaluation and permutation-based feature importance." action={<button className="action-button" onClick={() => { setPredictive(null); void apiRequest<RecordData>("predictive").then(setPredictive).catch((e) => setError(e.message)); }}><RefreshCw size={13}/>Run evaluation</button>}/>
              {!predictive ? <div className="empty-state">Connect the ORION FastAPI service to execute the churn model and load holdout diagnostics. The model is not run in this browser preview.</div> : <>
                <div className="metric-grid"><Metric label="ROC-AUC" value={predictive.metrics?.roc_auc?.toFixed(3) || "—"} note="Discrimination · holdout" icon={Gauge}/><Metric label="Average precision" value={predictive.metrics?.average_precision?.toFixed(3) || "—"} note="Precision-recall performance" icon={Target}/><Metric label="F1 score" value={predictive.metrics?.f1?.toFixed(3) || "—"} note="Threshold 0.50" icon={Activity}/><Metric label="Brier score" value={predictive.metrics?.brier_score?.toFixed(3) || "—"} note="Probability error · lower is better" icon={ChartNoAxesCombined}/></div>
                <div className="grid-2" style={{ marginTop: 13 }}>
                  <Panel title="Permutation importance" subtitle="Change in holdout ROC-AUC when a feature is shuffled"><div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><BarChart data={predictive.feature_importance || []} layout="vertical" margin={{ left: 20, right: 14 }}><CartesianGrid stroke="rgba(147,171,191,.1)" horizontal={false}/><XAxis type="number" tick={{ fill: "#71879a", fontSize: 9 }} axisLine={false} tickLine={false}/><YAxis type="category" dataKey="feature" width={115} tick={{ fill: "#9bb0bf", fontSize: 9 }} axisLine={false} tickLine={false}/><Tooltip contentStyle={{ background: "#102235", border: "1px solid #29465a", borderRadius: 10, fontSize: 10 }}/><Bar dataKey="importance_mean" fill="#69e1b3" radius={[0,5,5,0]}/></BarChart></ResponsiveContainer></div></Panel>
                  <Panel title="Confusion matrix" subtitle="Actual versus predicted churn class"><table className="data-table"><thead><tr><th></th><th>PREDICTED 0</th><th>PREDICTED 1</th></tr></thead><tbody><tr><td>ACTUAL 0</td><td>{predictive.confusion_matrix?.[0]?.[0]}</td><td>{predictive.confusion_matrix?.[0]?.[1]}</td></tr><tr><td>ACTUAL 1</td><td>{predictive.confusion_matrix?.[1]?.[0]}</td><td>{predictive.confusion_matrix?.[1]?.[1]}</td></tr></tbody></table><div className="notice" style={{ marginTop: 16 }}>Predictive importance measures model reliance. It does not establish that changing a feature will change churn.</div></Panel>
                </div>
              </>}
            </>}

            {view === "Causal" && <>
              <Heading kicker="03 / CAUSAL INTELLIGENCE" title="Campaign treatment effects" copy="Cross-fitted augmented inverse-probability weighting with propensity diagnostics and covariate balance." action={<button className="action-button" onClick={() => { setCausal(null); void apiRequest<RecordData>("causal").then(setCausal).catch((e) => setError(e.message)); }}><GitBranch size={13}/>Estimate ATE</button>}/>
              {!causal ? <div className="empty-state">Run the AIPW estimator against the synthetic observational cohort to load the adjusted treatment effect and diagnostics.</div> : <>
                <div className="metric-grid"><Metric label="AIPW estimate" value={money(causal.estimate)} note="Estimated average treatment effect" icon={GitBranch}/><Metric label="95% interval" value={money(causal.ci_lower) + " – " + money(causal.ci_upper)} note="Bootstrap percentile interval" icon={Activity}/><Metric label="Naive difference" value={money(causal.naive_difference)} note="Unadjusted observed comparison" icon={ChartNoAxesCombined}/><Metric label="Max SMD after IPW" value={causal.max_abs_smd_after_ipw?.toFixed(3) || "—"} note="Covariate balance diagnostic" icon={Gauge}/></div>
                <div className="panel" style={{ marginTop: 13 }}><div className="panel-head"><div><div className="panel-title">Covariate balance diagnostics</div><div className="panel-subtitle">Absolute standardised mean differences before and after weighting</div></div><span className="panel-badge">AIPW</span></div><div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><BarChart data={Object.keys(causal.smd_before || {}).map((key) => ({ name: key, before: causal.smd_before[key], after: causal.smd_after_ipw?.[key] }))} margin={{ left: 10, right: 14 }}><CartesianGrid stroke="rgba(147,171,191,.1)" vertical={false}/><XAxis dataKey="name" tick={{ fill: "#8197a9", fontSize: 9 }} axisLine={false} tickLine={false}/><YAxis tick={{ fill: "#8197a9", fontSize: 9 }} axisLine={false} tickLine={false}/><Tooltip contentStyle={{ background: "#102235", border: "1px solid #29465a", borderRadius: 10, fontSize: 10 }}/><Bar dataKey="before" name="Before weighting" fill="#d9a85e" radius={[4,4,0,0]}/><Bar dataKey="after" name="After IPW" fill="#69e1b3" radius={[4,4,0,0]}/></BarChart></ResponsiveContainer></div></div>
                <div className="notice" style={{ marginTop: 13 }}>Causal interpretation requires consistency, positivity and conditional exchangeability given measured pre-treatment covariates. This synthetic demonstration cannot establish those assumptions for real data.</div>
              </>}
            </>}

            {view === "Forecasting" && <>
              <Heading kicker="04 / FORECASTING" title="Revenue outlook" copy="Chronological holdout evaluation and recursive revenue projections." action={<button className="action-button" onClick={() => void execute(() => apiRequest<RecordData>("forecast?horizon=12"), "Forecast generated.", setForecast)} disabled={busy}><TrendingUp size={13}/>Generate forecast</button>}/>
              {!forecast ? <div className="empty-state">Connect the ORION API and generate a forecast to view holdout diagnostics, the seasonal-naive benchmark and forward projections.</div> : <>
                <div className="metric-grid"><Metric label="Holdout MAE" value={money(forecast.metrics?.holdout_mae)} note="Mean absolute error" icon={Gauge}/><Metric label="Holdout RMSE" value={money(forecast.metrics?.holdout_rmse)} note="Root mean squared error" icon={Activity}/><Metric label="Holdout MAPE" value={typeof forecast.metrics?.holdout_mape_percent === "number" ? forecast.metrics.holdout_mape_percent.toFixed(1) + "%" : "—"} note="Mean absolute percentage error" icon={Target}/><Metric label="Seasonal naive MAE" value={money(forecast.metrics?.seasonal_naive_mae)} note="Baseline comparison" icon={ChartNoAxesCombined}/></div>
                <div className="panel" style={{ marginTop: 13 }}><div className="panel-head"><div><div className="panel-title">Observed and projected revenue</div><div className="panel-subtitle">Forward bands are approximate, not calibrated guarantees</div></div><span className="panel-badge">12 MONTHS</span></div><div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><AreaChart data={chartData}><CartesianGrid stroke="rgba(147,171,191,.1)" vertical={false}/><XAxis dataKey="month" tick={{ fill: "#8197a9", fontSize: 9 }} axisLine={false} tickLine={false}/><YAxis tick={{ fill: "#8197a9", fontSize: 9 }} axisLine={false} tickLine={false}/><Tooltip contentStyle={{ background: "#102235", border: "1px solid #29465a", borderRadius: 10, fontSize: 10 }}/><Area dataKey="actual" name="Observed" stroke="#69e1b3" strokeWidth={2.5} fill="#69e1b3" fillOpacity={.1}/><Area dataKey="projected" name="Forecast" stroke="#e7bd75" strokeDasharray="5 4" strokeWidth={2} fill="#e7bd75" fillOpacity={.06}/></AreaChart></ResponsiveContainer></div><table className="data-table"><thead><tr><th>PERIOD</th><th>FORECAST</th><th>LOWER BAND</th><th>UPPER BAND</th></tr></thead><tbody>{(forecast.forecast || []).slice(0, 8).map((row: RecordData) => <tr key={row.date}><td>{new Date(row.date).toLocaleDateString("en-US", { month: "short", year: "numeric" })}</td><td>{money(row.forecast)}</td><td>{money(row.lower)}</td><td>{money(row.upper)}</td></tr>)}</tbody></table></div>
              </>}
            </>}

            {view === "Bayesian Lab" && <>
              <Heading kicker="05 / BAYESIAN EXPERIMENTATION" title="Conversion experiment lab" copy="Compare two conversion rates with independent Beta-Binomial posterior distributions."/>
              <div className="grid-2">
                <Panel title="Experiment inputs" subtitle="Enter observed conversions and trial counts">
                  <div className="form-grid">
                    <div><label className="form-label">CONTROL CONVERSIONS</label><input className="input" type="number" min="0" value={experiment.conversions_a} onChange={(e) => setExperiment({ ...experiment, conversions_a: Number(e.target.value) })}/></div>
                    <div><label className="form-label">CONTROL TRIALS</label><input className="input" type="number" min="1" value={experiment.trials_a} onChange={(e) => setExperiment({ ...experiment, trials_a: Number(e.target.value) })}/></div>
                    <div><label className="form-label">VARIANT B CONVERSIONS</label><input className="input" type="number" min="0" value={experiment.conversions_b} onChange={(e) => setExperiment({ ...experiment, conversions_b: Number(e.target.value) })}/></div>
                    <div><label className="form-label">VARIANT B TRIALS</label><input className="input" type="number" min="1" value={experiment.trials_b} onChange={(e) => setExperiment({ ...experiment, trials_b: Number(e.target.value) })}/></div>
                  </div>
                  <button className="action-button" style={{ marginTop: 16 }} onClick={() => void execute(() => apiRequest<RecordData>("bayesian", { method: "POST", body: JSON.stringify(experiment) }), "Posterior comparison completed.", setBayesian)} disabled={busy || experiment.conversions_a > experiment.trials_a || experiment.conversions_b > experiment.trials_b}><FlaskConical size={13}/>Compare posteriors</button>
                </Panel>
                <Panel title="Posterior decision" subtitle="Beta(1, 1) prior · Monte Carlo posterior draws">
                  {bayesian ? <><div className="metric-value">{pct(bayesian.probability_b_better)}</div><div className="metric-note">Posterior probability variant B is better</div><div className="signal-row"><div className="signal-icon"><ArrowUpRight size={14}/></div><div><div className="signal-title">Posterior relative lift</div><div className="signal-copy">{bayesian.relative_lift_percent?.toFixed(2)}% · B minus A posterior mean</div></div></div><div className="signal-row"><div className="signal-icon"><Activity size={14}/></div><div><div className="signal-title">Difference credible interval</div><div className="signal-copy">{(bayesian.difference_ci_lower * 100).toFixed(3)}% to {(bayesian.difference_ci_upper * 100).toFixed(3)}%</div></div></div></> : <div className="empty-state">Run the comparison to calculate posterior means, credible interval and probability of improvement.</div>}
                </Panel>
              </div>
            </>}

            {view === "Scenario Studio" && <>
              <Heading kicker="06 / MONTE CARLO SIMULATION" title="Scenario studio" copy="Stress-test operating assumptions and inspect the distribution of possible financial outcomes."/>
              <div className="grid-2">
                <Panel title="Scenario assumptions" subtitle="Adjust inputs before running the simulation">
                  <div className="form-grid">
                    <div><label className="form-label">BASE MONTHLY REVENUE ($)</label><input className="input" type="number" value={scenario.base_monthly_revenue} onChange={(e) => setScenario({ ...scenario, base_monthly_revenue: Number(e.target.value) })}/></div>
                    <div><label className="form-label">FIXED MONTHLY COST ($)</label><input className="input" type="number" value={scenario.fixed_monthly_cost} onChange={(e) => setScenario({ ...scenario, fixed_monthly_cost: Number(e.target.value) })}/></div>
                    <div><label className="form-label">GROSS MARGIN</label><input className="input" type="number" step=".01" min=".05" max=".85" value={scenario.gross_margin} onChange={(e) => setScenario({ ...scenario, gross_margin: Number(e.target.value) })}/></div>
                    <div><label className="form-label">MONTHLY GROWTH RATE</label><input className="input" type="number" step=".001" value={scenario.monthly_growth_rate} onChange={(e) => setScenario({ ...scenario, monthly_growth_rate: Number(e.target.value) })}/></div>
                    <div><label className="form-label">MARKETING LIFT</label><input className="input" type="number" step=".001" value={scenario.marketing_lift} onChange={(e) => setScenario({ ...scenario, marketing_lift: Number(e.target.value) })}/></div>
                    <div><label className="form-label">HORIZON (MONTHS)</label><input className="input" type="number" min="1" max="36" value={scenario.months} onChange={(e) => setScenario({ ...scenario, months: Number(e.target.value) })}/></div>
                  </div>
                  <button className="action-button" style={{ marginTop: 16 }} onClick={() => void execute(() => apiRequest<RecordData>("scenario", { method: "POST", body: JSON.stringify(scenario) }), "Scenario completed and saved to the decision archive.", (result) => { setScenarioResult(result); void loadRuns(); })} disabled={busy}><Zap size={13}/>{busy ? "Simulating..." : "Run 5,000 simulations"}</button>
                </Panel>
                <Panel title="Simulation outcomes" subtitle="Cumulative revenue and operating profit · percentile distribution">
                  {scenarioResult ? <><div className="metric-value">{money(scenarioResult.totals?.profit_median)}</div><div className="metric-note">Median cumulative operating profit</div><div className="signal-row"><div className="signal-icon"><TrendingUp size={14}/></div><div><div className="signal-title">Positive cumulative profit</div><div className="signal-copy">{pct(scenarioResult.totals?.probability_positive_profit)} of simulation draws</div></div></div><div className="signal-row"><div className="signal-icon"><CircleDollarSign size={14}/></div><div><div className="signal-title">Median cumulative revenue</div><div className="signal-copy">{money(scenarioResult.totals?.revenue_median)}</div></div></div></> : <div className="empty-state">Simulation results appear here after the backend completes the run.</div>}
                </Panel>
              </div>
              {scenarioResult && <div className="panel" style={{ marginTop: 13 }}><div className="panel-head"><div><div className="panel-title">Monthly revenue distribution</div><div className="panel-subtitle">10th, 50th and 90th percentile paths</div></div><span className="panel-badge">MONTE CARLO</span></div><div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><AreaChart data={scenarioResult.summary}><CartesianGrid stroke="rgba(147,171,191,.1)" vertical={false}/><XAxis dataKey="month" tick={{ fill: "#8197a9", fontSize: 9 }} axisLine={false} tickLine={false}/><YAxis tick={{ fill: "#8197a9", fontSize: 9 }} axisLine={false} tickLine={false}/><Tooltip contentStyle={{ background: "#102235", border: "1px solid #29465a", borderRadius: 10, fontSize: 10 }}/><Area dataKey="revenue_p90" name="90th percentile" stroke="#e7bd75" fill="#e7bd75" fillOpacity={.08}/><Area dataKey="revenue_median" name="Median" stroke="#69e1b3" fill="#69e1b3" fillOpacity={.1}/><Area dataKey="revenue_p10" name="10th percentile" stroke="#6b9ab3" fill="#6b9ab3" fillOpacity={.06}/></AreaChart></ResponsiveContainer></div></div>}
            </>}

            {view === "Optimisation" && <>
              <Heading kicker="07 / CONSTRAINED OPTIMISATION" title="Resource allocation engine" copy="Allocate a budget across channels using a transparent linear objective and explicit share constraints."/>
              <div className="grid-2">
                <Panel title="Allocation controls" subtitle="Set the available investment budget">
                  <label className="form-label">TOTAL BUDGET ($)</label><input className="input" type="number" min="10000" value={budget} onChange={(e) => setBudget(Number(e.target.value))}/>
                  <div className="notice" style={{ marginTop: 13 }}>The reference channel returns and allocation bounds are illustrative assumptions. The optimiser solves the declared mathematical problem, not a causal marketing-effect model.</div>
                  <button className="action-button" style={{ marginTop: 15 }} onClick={() => void execute(() => apiRequest<RecordData>("optimise", { method: "POST", body: JSON.stringify({ budget }) }), "Allocation optimised and saved to the decision archive.", (result) => { setOptimisation(result); void loadRuns(); })} disabled={busy}><Target size={13}/>Optimise allocation</button>
                </Panel>
                <Panel title="Optimisation result" subtitle="Expected contribution under the configured objective">
                  {optimisation ? <><div className="metric-value">{money(optimisation.expected_net_contribution)}</div><div className="metric-note">Expected net contribution</div><div className="signal-row"><div className="signal-icon"><Wallet size={14}/></div><div><div className="signal-title">Allocated budget</div><div className="signal-copy">{money(optimisation.allocated)} of {money(optimisation.budget)}</div></div></div></> : <div className="empty-state">Run the optimiser to calculate a feasible allocation.</div>}
                </Panel>
              </div>
              {optimisation && <div className="panel" style={{ marginTop: 13 }}><div className="panel-head"><div><div className="panel-title">Recommended channel allocation</div><div className="panel-subtitle">Expected contribution uses configured marginal-return coefficients</div></div><span className="panel-badge">HIGHS SOLVER</span></div><div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><BarChart data={optimisation.allocation} margin={{ left: 8, right: 12 }}><CartesianGrid stroke="rgba(147,171,191,.1)" vertical={false}/><XAxis dataKey="channel" tick={{ fill: "#8197a9", fontSize: 9 }} axisLine={false} tickLine={false}/><YAxis tick={{ fill: "#8197a9", fontSize: 9 }} axisLine={false} tickLine={false}/><Tooltip contentStyle={{ background: "#102235", border: "1px solid #29465a", borderRadius: 10, fontSize: 10 }}/><Bar dataKey="allocation" name="Budget allocation" fill="#69e1b3" radius={[5,5,0,0]}>{optimisation.allocation.map((_: RecordData, index: number) => <Cell key={index} fill={["#69e1b3", "#69b7c5", "#d9b878", "#8d8fe0"][index % 4]}/>)}</Bar></BarChart></ResponsiveContainer></div><table className="data-table"><thead><tr><th>CHANNEL</th><th>ALLOCATION</th><th>SHARE</th><th>EXPECTED CONTRIBUTION</th></tr></thead><tbody>{optimisation.allocation.map((row: RecordData) => <tr key={row.channel}><td>{row.channel}</td><td>{money(row.allocation)}</td><td>{pct(row.budget_share)}</td><td>{money(row.expected_contribution)}</td></tr>)}</tbody></table></div>}
            </>}

            {view === "Decision Archive" && <>
              <Heading kicker="08 / GOVERNANCE & AUDIT" title="Decision archive" copy="A durable record of scenario simulations and optimisation runs executed through the ORION API." action={<button className="ghost-button" onClick={() => void loadRuns()}><RefreshCw size={12}/>Refresh archive</button>}/>
              <div className="panel"><div className="panel-head"><div><div className="panel-title">Saved decision runs</div><div className="panel-subtitle">Most recent 40 records · SQLite persistence</div></div><span className="panel-badge">{runs.length} RECORDS</span></div>
                {runs.length ? <table className="data-table"><thead><tr><th>RUN ID</th><th>TYPE</th><th>TITLE</th><th>CREATED</th></tr></thead><tbody>{runs.map((run) => <tr key={run.run_id}><td style={{ fontFamily: "monospace", fontSize: 9 }}>{String(run.run_id).slice(0, 13)}…</td><td><span className="badge green">{run.run_type}</span></td><td>{run.title}</td><td>{new Date(run.created_at).toLocaleString()}</td></tr>)}</tbody></table> : <div className="empty-state">No saved runs are available. Run a scenario or optimisation to create an archive record. The API must be connected.</div>}
              </div>
            </>}
          </motion.div>
        </AnimatePresence>
        <div className="footer"><span>ORION AI · ENTERPRISE DECISION INTELLIGENCE</span><span>Reproducible analytics · Explicit uncertainty · Human-led decisions</span></div>
      </div>
    </main>
  </div>;
}
