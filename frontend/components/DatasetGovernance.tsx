"use client";

import { useEffect, useState } from "react";
import { ArrowUpRight, CheckCircle2, Clock3, Fingerprint, GitBranch, History, Layers, RefreshCw } from "lucide-react";

type Version = {
  dataset_id: string;
  dataset_group_id: string;
  filename: string;
  version_number: number;
  row_count: number;
  created_at: string;
  columns: string[];
  content_sha256: string;
  schema_sha256: string;
  description?: string;
  source_type?: string;
};

type AuditEvent = {
  event_id: string;
  dataset_id: string;
  action: string;
  occurred_at: string;
  details?: Record<string, any>;
};

function dateLabel(value?: string) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString(undefined, {
    day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit"
  });
}

function shortHash(value?: string) {
  return value ? value.slice(0, 14) + "…" : "Not available";
}

function eventTitle(action: string) {
  const labels: Record<string, string> = {
    dataset_created: "Collection created",
    version_created: "New version saved",
    version_deleted: "Version deleted"
  };
  return labels[action] || action.replaceAll("_", " ");
}

function eventSummary(event: AuditEvent) {
  const details = event.details || {};
  const parts = [
    details.filename,
    details.version_number ? "Version " + details.version_number : "",
    details.row_count ? Number(details.row_count).toLocaleString() + " rows" : "",
    details.column_count ? details.column_count + " columns" : ""
  ].filter(Boolean);
  return parts.join(" · ") || "Dataset governance event recorded";
}

export default function DatasetGovernance({
  groupId,
  activeDatasetId,
  refreshToken,
  onSelectVersion
}: {
  groupId: string;
  activeDatasetId: string;
  refreshToken: number;
  onSelectVersion: (datasetId: string) => void;
}) {
  const [versions, setVersions] = useState<Version[]>([]);
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    if (!groupId) {
      setVersions([]);
      setEvents([]);
      setError("");
      return () => { active = false; };
    }

    setBusy(true);
    setError("");
    Promise.all([
      fetch("/api/backend/datasets/groups/" + encodeURIComponent(groupId) + "/versions", { cache: "no-store" })
        .then(async (response) => {
          const payload = await response.json().catch(() => []);
          if (!response.ok) throw new Error(payload.detail || "Unable to load dataset versions.");
          return payload as Version[];
        }),
      fetch("/api/backend/datasets/groups/" + encodeURIComponent(groupId) + "/audit?limit=100", { cache: "no-store" })
        .then(async (response) => {
          const payload = await response.json().catch(() => []);
          if (!response.ok) throw new Error(payload.detail || "Unable to load the dataset activity log.");
          return payload as AuditEvent[];
        })
    ]).then(([versionRows, auditRows]) => {
      if (!active) return;
      setVersions(versionRows);
      setEvents(auditRows);
    }).catch((reason: unknown) => {
      if (!active) return;
      setError(reason instanceof Error ? reason.message : "Dataset history could not be loaded.");
    }).finally(() => {
      if (active) setBusy(false);
    });

    return () => { active = false; };
  }, [groupId, refreshToken]);

  if (!groupId) return null;

  const latest = versions[0];
  const activeVersion = versions.find((version) => version.dataset_id === activeDatasetId);

  return (
    <section className="panel dataset-governance">
      <div className="panel-head governance-heading">
        <div>
          <div className="section-kicker">DATA GOVERNANCE</div>
          <div className="panel-title" style={{ marginTop: 5 }}>Dataset lineage & audit trail</div>
          <div className="panel-subtitle">Immutable version history, schema comparison and recorded collection activity.</div>
        </div>
        <span className="panel-badge"><Layers size={11} style={{ verticalAlign: "middle", marginRight: 5 }}/>VERSIONED COLLECTION</span>
      </div>

      {error && <div className="notice error-notice" style={{ marginBottom: 12 }}>{error}</div>}

      <div className="metric-grid governance-metrics">
        <div className="metric-card">
          <div className="metric-label"><History size={12}/>Versions retained</div>
          <div className="metric-value">{busy ? "…" : versions.length.toLocaleString()}</div>
          <div className="metric-note">Immutable collection history</div>
        </div>
        <div className="metric-card">
          <div className="metric-label"><GitBranch size={12}/>Latest version</div>
          <div className="metric-value">{latest ? "v" + latest.version_number : "—"}</div>
          <div className="metric-note">{latest ? Number(latest.row_count).toLocaleString() + " records" : "No version metadata"}</div>
        </div>
        <div className="metric-card">
          <div className="metric-label"><CheckCircle2 size={12}/>Active view</div>
          <div className="metric-value">{activeVersion ? "v" + activeVersion.version_number : "—"}</div>
          <div className="metric-note">{activeVersion ? activeVersion.source_type || "Saved dataset" : "Select a saved version"}</div>
        </div>
      </div>

      <div className="dataset-governance-grid">
        <div className="governance-subpanel">
          <div className="panel-head">
            <div>
              <div className="panel-title">Version history</div>
              <div className="panel-subtitle">Select any retained version to inspect its data and quality profile.</div>
            </div>
            <button className="ghost-button" onClick={() => {
              window.dispatchEvent(new CustomEvent("orion-dataset-history-refresh"));
            }} disabled={busy} aria-label="Refresh dataset history"><RefreshCw size={12}/></button>
          </div>
          {versions.length ? (
            <div className="history-table-wrap">
              <table className="data-table history-table">
                <thead><tr><th>VERSION</th><th>ROWS</th><th>SCHEMA</th><th>CONTENT FINGERPRINT</th><th>CREATED</th><th></th></tr></thead>
                <tbody>
                  {versions.map((version) => {
                    const isLatest = version.dataset_id === latest?.dataset_id;
                    const isActive = version.dataset_id === activeDatasetId;
                    const schemaMatches = Boolean(version.schema_sha256 && latest?.schema_sha256 && version.schema_sha256 === latest.schema_sha256);
                    const rowDelta = latest ? Number(version.row_count) - Number(latest.row_count) : 0;
                    return (
                      <tr key={version.dataset_id} className={isActive ? "version-row-active" : ""}>
                        <td>
                          <div className="version-label">v{version.version_number}</div>
                          {isLatest && <span className="badge green">LATEST</span>}
                          {isActive && <span className="badge blue">ACTIVE</span>}
                        </td>
                        <td>
                          <strong>{Number(version.row_count).toLocaleString()}</strong>
                          <div className="table-subtext">{rowDelta === 0 ? "Same as latest" : (rowDelta > 0 ? "+" : "") + rowDelta.toLocaleString() + " vs latest"}</div>
                        </td>
                        <td><span className={"badge " + (schemaMatches ? "green" : "gold")}>{schemaMatches ? "Matches" : "Different"}</span></td>
                        <td><span className="hash-value" title={version.content_sha256}>{shortHash(version.content_sha256)}</span></td>
                        <td><span className="table-subtext">{dateLabel(version.created_at)}</span></td>
                        <td>
                          <button className="ghost-button version-load-button" onClick={() => onSelectVersion(version.dataset_id)} disabled={isActive}>
                            {isActive ? "Viewing" : "Load version"}{!isActive && <ArrowUpRight size={11}/>}
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : <div className="empty-state">{busy ? "Loading immutable version history…" : "No version history is available for this collection."}</div>}
          {activeVersion && (
            <div className="fingerprint-card">
              <div className="fingerprint-heading"><Fingerprint size={13}/> ACTIVE VERSION FINGERPRINTS</div>
              <div className="fingerprint-row"><span>Content SHA-256</span><code title={activeVersion.content_sha256}>{activeVersion.content_sha256 || "Unavailable"}</code></div>
              <div className="fingerprint-row"><span>Schema SHA-256</span><code title={activeVersion.schema_sha256}>{activeVersion.schema_sha256 || "Unavailable"}</code></div>
              <div className="fingerprint-row"><span>Columns</span><strong>{activeVersion.columns?.length ?? "—"}</strong></div>
              {activeVersion.description && <div className="fingerprint-description">{activeVersion.description}</div>}
            </div>
          )}
        </div>

        <div className="governance-subpanel">
          <div className="panel-head">
            <div>
              <div className="panel-title">Collection activity</div>
              <div className="panel-subtitle">Recorded creation, version and deletion events.</div>
            </div>
            <span className="panel-badge">{events.length} EVENTS</span>
          </div>
          {events.length ? (
            <div className="audit-list">
              {events.map((event) => (
                <div className="audit-item" key={event.event_id}>
                  <div className="audit-marker"><Clock3 size={12}/></div>
                  <div className="audit-content">
                    <div className="audit-title">{eventTitle(event.action)}</div>
                    <div className="audit-copy">{eventSummary(event)}</div>
                    <div className="audit-date">{dateLabel(event.occurred_at)}</div>
                  </div>
                </div>
              ))}
            </div>
          ) : <div className="empty-state">{busy ? "Loading activity…" : "No activity events have been recorded."}</div>}
        </div>
      </div>

      <div className="governance-footnote">
        SHA-256 fingerprints help identify stored content and schema changes. They are integrity references, not access controls or proof that data is accurate.
      </div>
    </section>
  );
}
