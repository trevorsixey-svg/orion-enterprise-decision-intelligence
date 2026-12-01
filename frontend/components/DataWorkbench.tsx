"use client";

import { useCallback, useEffect, useState } from "react";
import { Activity, AlertCircle, CheckCircle2, Database, Download, FileSpreadsheet, FileText, Play, RefreshCw, ShieldCheck, Trash2, UploadCloud } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiRequest } from "@/lib/api";
import DatasetGovernance from "@/components/DatasetGovernance";

type Data = Record<string, any>;

function downloadCsv(filename: string, rows: Data[]) {
  if (!rows.length) return;
  const columns = Object.keys(rows[0]);
  const quote = (value: unknown) => {
    const text = value == null ? "" : String(value);
    const safeText = /^[\s]*[=+\-@\t\r]/.test(text) ? "'" + text : text;
    return '"' + safeText.replace(/"/g, '""') + '"';
  };
  const csv = [columns.map(quote).join(","), ...rows.map((row) => columns.map((key) => quote(row[key])).join(","))].join("\n");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

export default function DataWorkbench({ onRunsChanged }: { onRunsChanged?: () => void }) {
  const [datasets, setDatasets] = useState<Data[]>([]);
  const [groups, setGroups] = useState<Data[]>([]);
  const [selected, setSelected] = useState("");
  const [uploadGroupId, setUploadGroupId] = useState("");
  const [description, setDescription] = useState("");
  const [historyRefresh, setHistoryRefresh] = useState(0);
  const [preview, setPreview] = useState<Data | null>(null);
  const [overview, setOverview] = useState<Data | null>(null);
  const [comparison, setComparison] = useState<Data | null>(null);
  const [causal, setCausal] = useState<Data | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const loadDatasets = useCallback(async () => {
    try {
      const [result, collectionRows] = await Promise.all([
        apiRequest<Data[]>("datasets?limit=100"),
        apiRequest<Data[]>("datasets/groups?limit=100")
      ]);
      setDatasets(result);
      setGroups(collectionRows);
      setSelected((current) => current && result.some((item) => item.dataset_id === current)
        ? current
        : result[0]?.dataset_id || "");
      if (!result.length) {
        setOverview(null);
        setPreview(null);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to load datasets.");
    }
  }, []);

  const loadSelected = useCallback(async (datasetId: string) => {
    if (!datasetId) return;
    setError(""); setNotice(""); setComparison(null); setCausal(null);
    try {
      const [summary, rows] = await Promise.all([
        apiRequest<Data>("datasets/" + encodeURIComponent(datasetId) + "/overview"),
        apiRequest<Data>("datasets/" + encodeURIComponent(datasetId) + "/preview?limit=12")
      ]);
      setOverview(summary);
      setPreview(rows);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to load the selected dataset.");
    }
  }, []);

  useEffect(() => { void loadDatasets(); }, [loadDatasets]);
  useEffect(() => { if (selected) void loadSelected(selected); }, [selected, loadSelected]);

  async function uploadDataset() {
    if (!file) { setError("Choose a CSV or XLSX file first."); return; }
    setBusy(true); setError(""); setNotice("");
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("description", description.trim());
      if (uploadGroupId) form.append("dataset_group_id", uploadGroupId);
      const response = await fetch("/api/backend/datasets/upload", { method: "POST", body: form });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Dataset upload failed.");
      setFile(null);
      setSelected(payload.dataset_id);
      setUploadGroupId("");
      setDescription("");
      setNotice(payload.version_number > 1
        ? "Version " + payload.version_number + " was added to the existing collection. Earlier versions remain available."
        : "A new dataset collection was created as version 1. No rows were silently imputed or removed.");
      await loadDatasets();
      setHistoryRefresh((current) => current + 1);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Dataset upload failed.");
    } finally { setBusy(false); }
  }

  async function compareModels() {
    if (!selected) return;
    setBusy(true); setError(""); setNotice(""); setComparison(null); setCausal(null);
    try {
      const result = await apiRequest<Data>("datasets/" + encodeURIComponent(selected) + "/model-comparison", { method: "POST" });
      setComparison(result);
      setNotice("Three classifiers were evaluated on the same stratified holdout.");
      onRunsChanged?.();
    } catch (e) { setError(e instanceof Error ? e.message : "Model comparison failed."); }
    finally { setBusy(false); }
  }

  async function runCausal() {
    if (!selected || !overview?.causal_ready) return;
    setBusy(true); setError(""); setNotice(""); setCausal(null);
    try {
      const result = await apiRequest<Data>("datasets/" + encodeURIComponent(selected) + "/causal");
      setCausal(result);
      setNotice("AIPW treatment-effect analysis completed. Review the identification assumptions.");
      onRunsChanged?.();
    } catch (e) { setError(e instanceof Error ? e.message : "Causal analysis failed."); }
    finally { setBusy(false); }
  }

  async function deleteDataset() {
    if (!selected) return;
    if (!window.confirm("Delete this dataset version? The collection activity log will retain a deletion event.")) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await apiRequest<Data>("datasets/" + encodeURIComponent(selected), { method: "DELETE" });
      setOverview(null); setPreview(null); setComparison(null); setCausal(null);
      await loadDatasets();
      setHistoryRefresh((current) => current + 1);
      setNotice("Dataset version deleted. Its event remains in the collection activity log.");
    } catch (e) { setError(e instanceof Error ? e.message : "Dataset deletion failed."); }
    finally { setBusy(false); }
  }

  async function downloadExecutiveReport(format: "xlsx" | "html") {
    if (!selected) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await fetch(
        "/api/backend/reports/datasets/" + encodeURIComponent(selected) + "/executive." + format,
        { cache: "no-store" }
      );
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.detail || payload.error || "The executive report could not be generated.");
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = format === "xlsx" ? "orion_dataset_executive_report.xlsx" : "orion_dataset_executive_report.html";
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      setNotice("Summary-only executive " + format.toUpperCase() + " report generated. Raw customer rows are excluded.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Executive report generation failed.");
    } finally { setBusy(false); }
  }

  const models = comparison?.models || [];
  const predictions = comparison?.predictions || [];
  const activeDataset = datasets.find((item) => item.dataset_id === selected) || null;
  const activeGroupId = activeDataset?.dataset_group_id || "";

  return <div>
    <div className="section-head"><div><div className="section-kicker">09 / DATA & MODEL STUDIO</div><div className="section-title">Customer data workbench</div><div className="section-copy">Import a validated customer cohort, compare churn models, inspect customer-level holdout risk and run causal analysis when the required fields exist.</div></div><span className="panel-badge">CSV · XLSX · SQLITE</span></div>

    <div className="notice" style={{ marginBottom: 13 }}>
      Uploads are disabled by default on public deployments. Enable them only in a trusted, access-controlled environment. Use synthetic or authorised non-sensitive data; the reference database is local SQLite and is not encrypted.
    </div>

    {error && <div className="notice error-notice" style={{ marginBottom: 12 }}><AlertCircle size={13} style={{ verticalAlign: "middle", marginRight: 7 }}/>{error}</div>}
    {notice && <div className="notice" style={{ marginBottom: 12 }}><CheckCircle2 size={13} style={{ verticalAlign: "middle", marginRight: 7 }}/>{notice}</div>}

    <div className="grid-2">
      <section className="panel">
        <div className="panel-head"><div><div className="panel-title">Import customer dataset</div><div className="panel-subtitle">CSV or Excel workbook · maximum 10 MB and 25,000 rows</div></div><UploadCloud size={17} color="#69e1b3"/></div>
        <label className="form-label">SELECT FILE</label>
        <input className="input" type="file" accept=".csv,.xlsx" onChange={(event) => setFile(event.target.files?.[0] || null)}/>
        <label className="form-label" style={{ marginTop: 13 }}>COLLECTION TARGET</label>
        <select className="select" value={uploadGroupId} onChange={(event) => setUploadGroupId(event.target.value)}>
          <option value="">Create a new collection</option>
          {groups.map((group) => <option key={group.dataset_group_id} value={group.dataset_group_id}>{group.filename} · {group.version_count} versions</option>)}
        </select>
        <label className="form-label" style={{ marginTop: 12 }}>VERSION DESCRIPTION</label>
        <input className="input" maxLength={500} value={description} onChange={(event) => setDescription(event.target.value)} placeholder="e.g. Monthly customer refresh — December 2026"/>
        <div className="notice" style={{ marginTop: 12 }}>
          Required columns: age, tenure_months, monthly_spend, support_tickets, engagement_score, discount_exposure, campaign_treatment and churn. A unique customer_id is generated if absent. Causal analysis additionally requires profit_12m.
        </div>
        <button className="action-button" style={{ marginTop: 13 }} onClick={uploadDataset} disabled={busy || !file}><UploadCloud size={13}/>{busy ? "Working..." : "Validate and import dataset"}</button>
      </section>

      <section className="panel">
        <div className="panel-head"><div><div className="panel-title">Dataset library</div><div className="panel-subtitle">Validated datasets saved in SQLite</div></div><button className="ghost-button" onClick={() => void loadDatasets()}><RefreshCw size={12}/>Refresh</button></div>
        <label className="form-label">ACTIVE DATASET</label>
        <select className="select" value={selected} onChange={(event) => setSelected(event.target.value)}>
          <option value="">Select a dataset</option>
          {datasets.map((item) => <option key={item.dataset_id} value={item.dataset_id}>{item.filename} · v{item.version_number || 1} · {Number(item.row_count).toLocaleString()} rows</option>)}
        </select>
        {overview && <div className="metric-grid" style={{ marginTop: 13, gridTemplateColumns: "repeat(2,minmax(0,1fr))" }}>
          <div className="metric-card"><div className="metric-label"><Database size={12}/>Records</div><div className="metric-value">{Number(overview.dataset.row_count).toLocaleString()}</div><div className="metric-note">Validated customer rows</div></div>
          <div className="metric-card"><div className="metric-label"><Activity size={12}/>Churn rate</div><div className="metric-value">{(overview.churn_rate * 100).toFixed(1)}%</div><div className="metric-note">Observed target prevalence</div></div>
        </div>}
        <div style={{ display: "flex", gap: 8, marginTop: 13, flexWrap: "wrap" }}>
          <button className="action-button" onClick={compareModels} disabled={busy || !selected}><Play size={12}/>Compare models</button>
          <button className="ghost-button" onClick={runCausal} disabled={busy || !selected || !overview?.causal_ready}><ShieldCheck size={12}/>Run AIPW</button>
          <button className="ghost-button" onClick={() => void downloadExecutiveReport("html")} disabled={busy || !selected}><FileText size={12}/>Executive HTML</button>
          <button className="ghost-button" onClick={() => void downloadExecutiveReport("xlsx")} disabled={busy || !selected}><FileSpreadsheet size={12}/>Executive Excel</button>
          <button className="ghost-button" onClick={deleteDataset} disabled={busy || !selected}><Trash2 size={12}/>Delete version</button>
        </div>
        {overview && !overview.causal_ready && <div className="panel-subtitle" style={{ marginTop: 9 }}>AIPW is unavailable: add profit_12m to this dataset to enable causal analysis.</div>}
        {overview && <div className="panel-subtitle" style={{ marginTop: 9 }}>Executive reports include summary metrics, quality diagnostics and model benchmarking. Raw customer records are never included.</div>}
      </section>
    </div>

    {preview && <section className="panel" style={{ marginTop: 13 }}>
      <div className="panel-head"><div><div className="panel-title">Dataset preview</div><div className="panel-subtitle">First 12 validated records · {preview.dataset.filename}</div></div><span className="panel-badge">{preview.dataset.columns.length} COLUMNS</span></div>
      <div style={{ overflowX: "auto" }}><table className="data-table"><thead><tr>{preview.dataset.columns.slice(0, 9).map((column: string) => <th key={column}>{column.toUpperCase()}</th>)}</tr></thead><tbody>{preview.preview.map((row: Data, index: number) => <tr key={row.customer_id || index}>{preview.dataset.columns.slice(0, 9).map((column: string) => <td key={column}>{typeof row[column] === "number" ? Number(row[column]).toLocaleString(undefined, { maximumFractionDigits: 2 }) : String(row[column] ?? "")}</td>)}</tr>)}</tbody></table></div>
    </section>}

    {overview?.data_quality && <section className="panel" style={{ marginTop: 13 }}>
      <div className="panel-head"><div><div className="panel-title">Data quality profile</div><div className="panel-subtitle">Structural checks and distribution diagnostics · no automatic cleaning applied</div></div><span className="panel-badge">QUALITY REVIEW</span></div>
      <div className="metric-grid" style={{ gridTemplateColumns: "repeat(4,minmax(0,1fr))" }}>
        <div className="metric-card"><div className="metric-label">Missing values</div><div className="metric-value">{Object.values(overview.data_quality.missing_values_by_column || {}).reduce((sum: number, value: any) => sum + Number(value), 0)}</div><div className="metric-note">Across all uploaded columns</div></div>
        <div className="metric-card"><div className="metric-label">Duplicate customer IDs</div><div className="metric-value">{overview.data_quality.duplicate_customer_ids}</div><div className="metric-note">Expected: zero</div></div>
        <div className="metric-card"><div className="metric-label">Churned customers</div><div className="metric-value">{Number(overview.churned_customers).toLocaleString()}</div><div className="metric-note">{(overview.churn_rate * 100).toFixed(1)}% of the cohort</div></div>
        <div className="metric-card"><div className="metric-label">IQR outlier flags</div><div className="metric-value">{(overview.data_quality.numeric_summary || []).reduce((sum: number, item: Data) => sum + Number(item.iqr_outlier_count), 0)}</div><div className="metric-note">Flags may overlap across fields</div></div>
      </div>
      <div className="grid-2" style={{ marginTop: 13 }}>
        <div><div className="panel-subtitle" style={{ marginBottom: 8 }}>Churn class distribution</div><div style={{ overflowX: "auto" }}><table className="data-table"><thead><tr><th>CLASS</th><th>RECORDS</th><th>SHARE</th></tr></thead><tbody>{overview.data_quality.churn_distribution.map((item: Data) => <tr key={item.class}><td>{item.class}</td><td>{Number(item.count).toLocaleString()}</td><td>{(item.share * 100).toFixed(1)}%</td></tr>)}</tbody></table></div></div>
        <div><div className="panel-subtitle" style={{ marginBottom: 8 }}>Numeric field diagnostics</div><div style={{ overflowX: "auto" }}><table className="data-table"><thead><tr><th>FIELD</th><th>MEDIAN</th><th>MIN</th><th>MAX</th><th>IQR FLAGS</th></tr></thead><tbody>{overview.data_quality.numeric_summary.map((item: Data) => <tr key={item.column}><td>{item.column}</td><td>{Number(item.median).toLocaleString(undefined,{maximumFractionDigits:2})}</td><td>{Number(item.minimum).toLocaleString(undefined,{maximumFractionDigits:2})}</td><td>{Number(item.maximum).toLocaleString(undefined,{maximumFractionDigits:2})}</td><td>{item.iqr_outlier_count}</td></tr>)}</tbody></table></div></div>
      </div>
      {(overview.data_quality.warnings || []).map((warning: string, index: number) => <div className="notice" style={{ marginTop: 9 }} key={index}>{warning}</div>)}
      <div className="panel-subtitle" style={{ marginTop: 9 }}>Missing values imputed: No · Outliers removed: No. Review flagged records before deciding on any transformation.</div>
    </section>}

    {selected && activeGroupId && <DatasetGovernance
      groupId={activeGroupId}
      activeDatasetId={selected}
      refreshToken={historyRefresh}
      onSelectVersion={setSelected}
    />}

    {comparison && <>
      <div className="section-head"><div><div className="section-kicker">MODEL BENCHMARK</div><div className="section-title">Predictive model comparison</div><div className="section-copy">Three classifiers evaluated against the same stratified holdout; the best model is selected by ROC-AUC.</div></div><span className="panel-badge">BEST: {comparison.best_model.toUpperCase()}</span></div>
      <div className="grid-2">
        <section className="panel">
          <div className="panel-head"><div><div className="panel-title">Holdout performance</div><div className="panel-subtitle">Higher ROC-AUC and average precision are better; lower Brier score is better.</div></div><button className="ghost-button" onClick={() => downloadCsv("orion_model_comparison.csv", models)}><Download size={12}/>Export metrics</button></div>
          <div style={{ overflowX: "auto" }}><table className="data-table"><thead><tr><th>MODEL</th><th>ROC-AUC</th><th>PR-AUC</th><th>F1</th><th>BRIER</th></tr></thead><tbody>{models.map((model: Data) => <tr key={model.model}><td>{model.model}{model.model === comparison.best_model && <span className="badge green" style={{ marginLeft: 7 }}>BEST</span>}</td><td>{model.roc_auc.toFixed(3)}</td><td>{model.average_precision.toFixed(3)}</td><td>{model.f1.toFixed(3)}</td><td>{model.brier_score.toFixed(3)}</td></tr>)}</tbody></table></div>
        </section>
        <section className="panel">
          <div className="panel-head"><div><div className="panel-title">Feature reliance</div><div className="panel-subtitle">Permutation importance for the selected model</div></div></div>
          <div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><BarChart data={comparison.feature_importance} layout="vertical" margin={{ left: 15, right: 10 }}><CartesianGrid stroke="rgba(147,171,191,.1)" horizontal={false}/><XAxis type="number" tick={{ fill: "#8197a9", fontSize: 9 }} axisLine={false} tickLine={false}/><YAxis type="category" dataKey="feature" width={115} tick={{ fill: "#9bb0bf", fontSize: 9 }} axisLine={false} tickLine={false}/><Tooltip contentStyle={{ background: "#102235", border: "1px solid #29465a", borderRadius: 10, fontSize: 10 }}/><Bar dataKey="importance_mean" fill="#69e1b3" radius={[0,5,5,0]}/></BarChart></ResponsiveContainer></div>
        </section>
      </div>
      <section className="panel" style={{ marginTop: 13 }}>
        <div className="panel-head"><div><div className="panel-title">Customer-level holdout risk</div><div className="panel-subtitle">Top 250 scored holdout records returned by the API · {comparison.prediction_rows_total} total holdout rows</div></div><button className="ghost-button" onClick={() => downloadCsv("orion_customer_churn_risk.csv", predictions)}><Download size={12}/>Download risk scores</button></div>
        <div style={{ overflowX: "auto" }}><table className="data-table"><thead><tr><th>CUSTOMER ID</th><th>ACTUAL CHURN</th><th>PREDICTED</th><th>CHURN PROBABILITY</th><th>RISK BAND</th></tr></thead><tbody>{predictions.slice(0, 30).map((row: Data) => <tr key={row.customer_id}><td>{row.customer_id}</td><td>{row.actual_churn}</td><td>{row.predicted_churn}</td><td>{(row.churn_probability * 100).toFixed(1)}%</td><td><span className={"badge " + (row.churn_probability >= .7 ? "red" : row.churn_probability >= .4 ? "gold" : "green")}>{row.churn_probability >= .7 ? "HIGH" : row.churn_probability >= .4 ? "MEDIUM" : "LOW"}</span></td></tr>)}</tbody></table></div>
        <div className="panel-subtitle" style={{ marginTop: 9 }}>These are held-out predictions for model evaluation, not future guarantees or a basis for automated adverse decisions.</div>
      </section>
    </>}

    {causal && <section className="panel" style={{ marginTop: 13 }}>
      <div className="panel-head"><div><div className="panel-title">Uploaded-dataset causal analysis</div><div className="panel-subtitle">Cross-fitted augmented inverse-probability weighting</div></div><span className="panel-badge">AIPW</span></div>
      <div className="metric-grid">
        <div className="metric-card"><div className="metric-label">ATE estimate</div><div className="metric-value">{Number(causal.estimate).toFixed(2)}</div><div className="metric-note">Estimated outcome-unit effect</div></div>
        <div className="metric-card"><div className="metric-label">95% interval</div><div className="metric-value" style={{ fontSize: 17 }}>{Number(causal.ci_lower).toFixed(1)} to {Number(causal.ci_upper).toFixed(1)}</div><div className="metric-note">Bootstrap interval</div></div>
        <div className="metric-card"><div className="metric-label">Max SMD after IPW</div><div className="metric-value">{Number(causal.max_abs_smd_after_ipw).toFixed(3)}</div><div className="metric-note">Covariate balance diagnostic</div></div>
        <div className="metric-card"><div className="metric-label">Sample size</div><div className="metric-value">{Number(causal.sample_size).toLocaleString()}</div><div className="metric-note">Complete-case rows</div></div>
      </div>
      <div className="notice" style={{ marginTop: 11 }}>Causal estimates require conditional exchangeability, positivity and consistency. Uploaded observational data cannot establish these assumptions on their own.</div>
    </section>}
  </div>;
}
