"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Activity, AlertTriangle, CheckCircle2, Clock3, ClipboardCheck, FileText, RefreshCw, RotateCcw, Send, ShieldCheck, XCircle } from "lucide-react";
import { apiRequest } from "@/lib/api";

type Data = Record<string, any>;
type GovernanceRecord = {
  governance_id: string;
  run_id: string;
  owner: string;
  department: string;
  status: "draft" | "submitted" | "approved" | "rejected";
  submitted_by?: string | null;
  reviewer?: string | null;
  review_note?: string;
  created_at: string;
  updated_at: string;
  run_type: string;
  decision_title: string;
};

type AuditEvent = {
  event_id: string;
  action: string;
  actor: string;
  occurred_at: string;
  details: Record<string, any>;
};

const statusLabel: Record<string, string> = {
  draft: "Draft",
  submitted: "Awaiting review",
  approved: "Approved",
  rejected: "Rejected"
};

function dateLabel(value?: string) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString(undefined, {
    day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit"
  });
}

function statusClass(status: string) {
  if (status === "approved") return "green";
  if (status === "submitted") return "blue";
  if (status === "rejected") return "red";
  return "gold";
}

export default function DecisionGovernance() {
  const [records, setRecords] = useState<GovernanceRecord[]>([]);
  const [runs, setRuns] = useState<Data[]>([]);
  const [summary, setSummary] = useState<Data>({});
  const [filter, setFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [owner, setOwner] = useState("");
  const [department, setDepartment] = useState("");
  const [runId, setRunId] = useState("");
  const [actor, setActor] = useState("");
  const [reviewNote, setReviewNote] = useState("");
  const [eventsById, setEventsById] = useState<Record<string, AuditEvent[]>>({});
  const [expandedId, setExpandedId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      const [rows, counts, recentRuns] = await Promise.all([
        apiRequest<GovernanceRecord[]>("governance?status=all&limit=200"),
        apiRequest<Data>("governance/summary"),
        apiRequest<Data[]>("runs?limit=200")
      ]);
      setRecords(rows);
      setSummary(counts);
      setRuns(recentRuns);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to load decision governance.");
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const availableRuns = useMemo(() => {
    const registered = new Set(records.map((record) => record.run_id));
    return runs.filter((run) => !registered.has(run.run_id));
  }, [records, runs]);

  const filteredRecords = useMemo(() => {
    const term = search.trim().toLowerCase();
    if (!term) return records;
    return records.filter((record) => {
      const matchesStatus = filter === "all" || record.status === filter;
      const matchesSearch = [record.decision_title, record.owner, record.department, record.run_type, record.run_id]
        .some((value) => String(value || "").toLowerCase().includes(term));
      return matchesStatus && matchesSearch;
    });
  }, [records, filter, search]);

  async function createRecord() {
    if (!runId || !owner.trim() || !department.trim()) {
      setError("Select a saved decision and enter its owner and department.");
      return;
    }
    setBusy(true); setError(""); setNotice("");
    try {
      await apiRequest("governance", {
        method: "POST",
        body: JSON.stringify({ run_id: runId, owner, department })
      });
      setRunId(""); setOwner(""); setDepartment("");
      setNotice("Decision registered in the governance workflow.");
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to register the decision.");
    } finally { setBusy(false); }
  }

  async function transition(record: GovernanceRecord, target: string) {
    if (!actor.trim()) {
      setError("Enter the actor name to record this workflow action.");
      return;
    }
    if ((target === "approved" || target === "rejected") && !reviewNote.trim()) {
      setError("A review note is required for approval or rejection.");
      return;
    }
    setBusy(true); setError(""); setNotice("");
    try {
      await apiRequest("governance/" + encodeURIComponent(record.governance_id) + "/transition", {
        method: "POST",
        body: JSON.stringify({ status: target, actor, note: reviewNote })
      });
      setReviewNote("");
      setNotice("Decision status updated to " + statusLabel[target] + ".");
      await load();
      if (expandedId === record.governance_id) await loadEvents(record.governance_id);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The workflow transition failed.");
    } finally { setBusy(false); }
  }

  async function loadEvents(governanceId: string) {
    try {
      const events = await apiRequest<AuditEvent[]>(
        "governance/" + encodeURIComponent(governanceId) + "/events?limit=100"
      );
      setEventsById((current) => ({ ...current, [governanceId]: events }));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to load the audit events.");
    }
  }

  async function toggleEvents(governanceId: string) {
    if (expandedId === governanceId) {
      setExpandedId("");
      return;
    }
    setExpandedId(governanceId);
    if (!eventsById[governanceId]) await loadEvents(governanceId);
  }

  return (
    <div>
      <div className="section-head">
        <div>
          <div className="section-kicker">09 / DECISION CONTROL</div>
          <div className="section-title">Decision governance</div>
          <div className="section-copy">Register analytical outputs, assign ownership, submit decisions for review and retain a traceable workflow history.</div>
        </div>
        <button className="ghost-button" onClick={() => void load()} disabled={busy}><RefreshCw size={12}/>{busy ? "Refreshing…" : "Refresh"}</button>
      </div>

      <div className="notice governance-warning" style={{ marginBottom: 13 }}>
        <AlertTriangle size={14} style={{ verticalAlign: "middle", marginRight: 7 }}/>
        Demonstration workflow only. Actor names are self-reported, not authenticated identities. Do not treat these approvals as verified authorisation or use this reference build for regulated production decisions.
      </div>
      {error && <div className="notice error-notice" style={{ marginBottom: 12 }}>{error}</div>}
      {notice && <div className="notice" style={{ marginBottom: 12 }}>{notice}</div>}

      <div className="metric-grid governance-summary-grid">
        <div className="metric-card"><div className="metric-label"><ClipboardCheck size={12}/>Registered decisions</div><div className="metric-value">{summary.total ?? "—"}</div><div className="metric-note">Tracked decision records</div></div>
        <div className="metric-card"><div className="metric-label"><FileText size={12}/>Drafts</div><div className="metric-value">{summary.draft ?? 0}</div><div className="metric-note">Not yet submitted</div></div>
        <div className="metric-card"><div className="metric-label"><Clock3 size={12}/>Awaiting review</div><div className="metric-value">{summary.submitted ?? 0}</div><div className="metric-note">Submitted for review</div></div>
        <div className="metric-card"><div className="metric-label"><CheckCircle2 size={12}/>Approved</div><div className="metric-value">{summary.approved ?? 0}</div><div className="metric-note">Workflow completed</div></div>
        <div className="metric-card"><div className="metric-label"><XCircle size={12}/>Rejected</div><div className="metric-value">{summary.rejected ?? 0}</div><div className="metric-note">Requires reconsideration</div></div>
      </div>

      <section className="panel" style={{ marginTop: 13 }}>
        <div className="panel-head">
          <div><div className="panel-title">Register a saved decision</div><div className="panel-subtitle">Create a governance record for a scenario, model comparison or optimisation run.</div></div>
          <span className="panel-badge">OWNERSHIP</span>
        </div>
        <div className="governance-create-grid">
          <div>
            <label className="form-label">SAVED DECISION</label>
            <select className="select" value={runId} onChange={(event) => setRunId(event.target.value)}>
              <option value="">Choose an unregistered decision</option>
              {availableRuns.map((run) => <option key={run.run_id} value={run.run_id}>{run.title} · {run.run_type}</option>)}
            </select>
          </div>
          <div>
            <label className="form-label">DECISION OWNER</label>
            <input className="input" value={owner} maxLength={120} onChange={(event) => setOwner(event.target.value)} placeholder="Owner or accountable lead"/>
          </div>
          <div>
            <label className="form-label">DEPARTMENT</label>
            <input className="input" value={department} maxLength={120} onChange={(event) => setDepartment(event.target.value)} placeholder="e.g. Finance, Operations"/>
          </div>
          <div className="governance-create-action">
            <button className="action-button" onClick={() => void createRecord()} disabled={busy || !runId || !owner.trim() || !department.trim()}><ShieldCheck size={13}/>Register decision</button>
          </div>
        </div>
        {!availableRuns.length && <div className="panel-subtitle" style={{ marginTop: 10 }}>All recent saved decisions are already registered, or no decision runs are available yet.</div>}
      </section>

      <section className="panel" style={{ marginTop: 13 }}>
        <div className="panel-head">
          <div><div className="panel-title">Governance register</div><div className="panel-subtitle">Review the decision owner, status, submitter and reviewer.</div></div>
          <span className="panel-badge">{filteredRecords.length} RECORDS</span>
        </div>
        <div className="governance-filter-grid">
          <div>
            <label className="form-label">SEARCH</label>
            <input className="input" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search title, owner, department or ID"/>
          </div>
          <div>
            <label className="form-label">WORKFLOW STATUS</label>
            <select className="select" value={filter} onChange={(event) => setFilter(event.target.value)}>
              <option value="all">All statuses</option>
              <option value="draft">Draft</option>
              <option value="submitted">Awaiting review</option>
              <option value="approved">Approved</option>
              <option value="rejected">Rejected</option>
            </select>
          </div>
        </div>

        <div className="governance-actor-grid">
          <div>
            <label className="form-label">ACTION ACTOR (SELF-REPORTED)</label>
            <input className="input" value={actor} maxLength={120} onChange={(event) => setActor(event.target.value)} placeholder="Name to attach to workflow event"/>
          </div>
          <div>
            <label className="form-label">REVIEW NOTE</label>
            <input className="input" value={reviewNote} maxLength={1000} onChange={(event) => setReviewNote(event.target.value)} placeholder="Required when approving or rejecting"/>
          </div>
        </div>

        <div className="governance-record-list">
          {filteredRecords.map((record) => (
            <article className="governance-record" key={record.governance_id}>
              <div className="governance-record-main">
                <div className="governance-record-copy">
                  <div className="governance-record-title">{record.decision_title}</div>
                  <div className="governance-record-meta">{record.run_type} · Owner: {record.owner} · {record.department}</div>
                  <div className="governance-record-meta">Updated {dateLabel(record.updated_at)}{record.submitted_by ? " · Submitted by " + record.submitted_by : ""}{record.reviewer ? " · Reviewer " + record.reviewer : ""}</div>
                  {record.review_note && <div className="governance-review-note">“{record.review_note}”</div>}
                </div>
                <div className="governance-record-status"><span className={"badge " + statusClass(record.status)}>{statusLabel[record.status]}</span></div>
              </div>
              <div className="governance-record-actions">
                {record.status === "draft" && <button className="ghost-button" onClick={() => void transition(record, "submitted")} disabled={busy}><Send size={12}/>Submit for review</button>}
                {record.status === "submitted" && <>
                  <button className="ghost-button governance-approve" onClick={() => void transition(record, "approved")} disabled={busy}><CheckCircle2 size={12}/>Approve</button>
                  <button className="ghost-button governance-reject" onClick={() => void transition(record, "rejected")} disabled={busy}><XCircle size={12}/>Reject</button>
                </>}
                {record.status === "rejected" && <button className="ghost-button" onClick={() => void transition(record, "draft")} disabled={busy}><RotateCcw size={12}/>Return to draft</button>}
                <button className="ghost-button" onClick={() => void toggleEvents(record.governance_id)}><Activity size={12}/>{expandedId === record.governance_id ? "Hide audit trail" : "View audit trail"}</button>
              </div>
              {expandedId === record.governance_id && (
                <div className="governance-events">
                  {(eventsById[record.governance_id] || []).length ? (eventsById[record.governance_id] || []).map((event) => (
                    <div className="governance-event" key={event.event_id}>
                      <span className="audit-marker"><Clock3 size={11}/></span>
                      <div><div className="audit-title">{event.action.replaceAll("_", " ")}</div><div className="audit-copy">{event.actor} · {dateLabel(event.occurred_at)}</div>{event.details?.note && <div className="audit-copy">{event.details.note}</div>}</div>
                    </div>
                  )) : <div className="panel-subtitle">No audit events were returned for this record.</div>}
                </div>
              )}
            </article>
          ))}
          {!filteredRecords.length && <div className="empty-state">{busy ? "Loading governance records…" : "No governance records match the selected filter."}</div>}
        </div>
      </section>
    </div>
  );
}
