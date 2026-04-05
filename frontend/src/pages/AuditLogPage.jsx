import { useEffect, useState } from "react";

import { getAuditLogs } from "../api";
import { useAuth } from "../context/useAuth";

const actionLabel = (action) =>
  (action || "unknown")
    .split(".")
    .map((part) => part.replace(/_/g, " "))
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" / ");

const summarizeDetails = (details) => {
  if (!details || typeof details !== "object" || !Object.keys(details).length) {
    return "No extra details";
  }

  if (typeof details.count === "number") {
    return `${details.count} items affected`;
  }
  if (details.to && details.from) {
    return `${details.from} -> ${details.to}`;
  }
  if (typeof details.enabled === "boolean") {
    return details.enabled ? "Enabled" : "Disabled";
  }
  if (details.status) {
    return `Status: ${details.status}`;
  }
  if (details.after) {
    return "Configuration updated";
  }

  return Object.entries(details)
    .filter(([, value]) => ["string", "number", "boolean"].includes(typeof value))
    .slice(0, 3)
    .map(([key, value]) => `${key}: ${String(value)}`)
    .join(" · ");
};

const formatTimestamp = (value) => {
  if (!value) return "Unknown time";
  const normalized = value.includes("T") ? value : value.replace(" ", "T");
  const withZone = /([zZ]|[+-]\d{2}:\d{2})$/.test(normalized)
    ? normalized
    : `${normalized}Z`;
  const parsed = new Date(withZone);
  return Number.isNaN(parsed.getTime())
    ? value
    : parsed.toLocaleString([], {
        year: "numeric",
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      });
};

export default function AuditLogPage() {
  const { can } = useAuth();
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    try {
      const response = await getAuditLogs(150);
      setLogs(response.data);
      setError("");
    } catch (err) {
      setError(err.response?.data?.error || "Failed to load audit log");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (!can("view_audit_log")) {
    return (
      <div
        style={{
          textAlign: "center",
          padding: "60px 20px",
          color: "var(--t3)",
        }}
      >
        <p style={{ fontWeight: 500, marginBottom: 4 }}>Access Denied</p>
        <p style={{ fontSize: 12.5 }}>Only managers and admins can view the audit log</p>
      </div>
    );
  }

  return (
    <div className="page-stack">
      <div className="hero-panel a-up">
        <div className="page-header" style={{ marginBottom: 0 }}>
          <div>
            <h1 className="page-title">Audit Log</h1>
            <p className="page-subtitle">
              Team activity feed showing who changed what, when it happened,
              and the target each action touched.
            </p>
          </div>
          <div className="page-actions">
            <button className="btn btn-g" onClick={load} disabled={loading}>
              {loading ? "Refreshing..." : "Refresh"}
            </button>
          </div>
        </div>
      </div>

      {error && (
        <div
          style={{
            padding: "9px 12px",
            borderRadius: "var(--r-md)",
            marginBottom: 16,
            background: "var(--red-dim)",
            color: "var(--red)",
            fontSize: 12.5,
            borderLeft: "3px solid var(--red)",
          }}
        >
          {error}
        </div>
      )}

      <div className="card section-card a-up d1" style={{ padding: 0, overflow: "hidden" }}>
        {loading && !logs.length ? (
          <div style={{ padding: 18, fontSize: 13, color: "var(--t3)" }}>
            Loading audit log...
          </div>
        ) : !logs.length ? (
          <div style={{ padding: 18, fontSize: 13, color: "var(--t3)" }}>
            No audit entries yet
          </div>
        ) : (
          logs.map((entry, index) => (
            <div
              key={entry.id}
              style={{
                display: "flex",
                flexWrap: "wrap",
                gap: 12,
                padding: "14px 18px",
                borderTop: index ? "1px solid var(--border)" : "none",
                alignItems: "start",
              }}
            >
              <div style={{ flex: "1 1 160px" }}>
                <div
                  style={{
                    fontSize: 12,
                    fontWeight: 600,
                    color: "var(--t2)",
                    marginBottom: 3,
                  }}
                >
                  {entry.actor_username || "system"}
                </div>
                <div style={{ fontSize: 11.5, color: "var(--t3)" }}>
                  {formatTimestamp(entry.occurred_at)}
                </div>
              </div>

              <div style={{ flex: "2 1 280px" }}>
                <div
                  style={{
                    fontSize: 12.5,
                    fontWeight: 600,
                    color: "var(--t1)",
                    marginBottom: 4,
                  }}
                >
                  {actionLabel(entry.action)}
                </div>
                <div style={{ fontSize: 12.5, color: "var(--t2)" }}>
                  {entry.target_name || entry.target_type}
                </div>
                <div style={{ fontSize: 11.5, color: "var(--t3)", marginTop: 4 }}>
                  {summarizeDetails(entry.details)}
                </div>
              </div>

              <div style={{ flex: "1 1 140px", textAlign: "right" }}>
                <div
                  style={{
                    display: "inline-flex",
                    padding: "3px 8px",
                    borderRadius: 999,
                    background: "var(--elevated)",
                    fontSize: 11,
                    color: "var(--t2)",
                    marginBottom: 5,
                  }}
                >
                  {entry.target_type}
                </div>
                <div style={{ fontSize: 11.5, color: "var(--t3)" }}>
                  {entry.ip_address || "unknown IP"}
                </div>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
