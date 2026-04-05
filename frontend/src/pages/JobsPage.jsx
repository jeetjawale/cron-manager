import { useEffect, useState, useCallback } from "react";
import { useAuth } from "../context/useAuth";
import {
  getJobs,
  deleteJob,
  toggleJob,
  runJobNow,
  getBadgeUrl,
  generateWebhook,
  revokeWebhook,
  bulkAction,
  getAllTags,
} from "../api";
import { EmptyState } from "../components/AppUI";
import JobModal from "../components/JobModal";
import LiveLog from "../components/LiveLog";

export default function JobsPage() {
  const { role, user } = useAuth();
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modal, setModal] = useState(false);
  const [editing, setEditing] = useState(null);
  const [running, setRunning] = useState({});
  const [copied, setCopied] = useState(null);
  const [liveLog, setLiveLog] = useState(null);
  const [selected, setSelected] = useState(new Set());
  const [bulking, setBulking] = useState(false);
  const [activeTag, setActiveTag] = useState("");
  const [allTags, setAllTags] = useState([]);

  const load = useCallback(async () => {
    try {
      setError("");
      const [jobsResponse, tagsResponse] = await Promise.all([
        getJobs(activeTag),
        getAllTags(),
      ]);
      setJobs(jobsResponse.data);
      setAllTags(tagsResponse.data);
    } catch (e) {
      setError(
        "Failed to load jobs: " + (e.response?.data?.error || e.message),
      );
    } finally {
      setLoading(false);
    }
  }, [activeTag]);

  useEffect(() => {
    load();
  }, [load]);

  const del = async (id) => {
    if (!confirm("Delete job?")) return;
    await deleteJob(id);
    load();
  };

  const toggle = async (id) => {
    await toggleJob(id);
    load();
  };

  const edit = (job) => {
    setEditing(job);
    setModal(true);
  };

  const fresh = () => {
    setEditing(null);
    setModal(true);
  };

  const runNow = async (job) => {
    setRunning((state) => ({ ...state, [job.id]: true }));
    setLiveLog(job.id);
    try {
      await runJobNow(job.id);
    } catch (e) {
      alert("Run failed: " + (e.response?.data?.error || e.message));
    }
    setRunning((state) => ({ ...state, [job.id]: false }));
    load();
  };

  const copyBadge = (id) => {
    const markdown = `![cronmanager](${getBadgeUrl(id)})`;
    navigator.clipboard.writeText(markdown);
    setCopied(id);
    setTimeout(() => setCopied(null), 2000);
  };

  const getWebhookUrl = (secret) => {
    const base = import.meta.env.VITE_API_URL || "";
    return `${base}/api/webhooks/trigger/${secret}`;
  };

  const genWebhook = async (job) => {
    try {
      const response = await generateWebhook(job.id);
      const url = getWebhookUrl(response.data.webhook_secret);
      navigator.clipboard.writeText(url);
      alert(
        `Webhook URL copied!\n\n${url}\n\nTrigger with:\ncurl -X POST "${url}"`,
      );
      load();
    } catch (e) {
      alert("Failed: " + (e.response?.data?.error || e.message));
    }
  };

  const revokeWH = async (job) => {
    if (!confirm(`Revoke webhook for "${job.name}"?`)) return;
    try {
      await revokeWebhook(job.id);
      load();
    } catch (e) {
      alert("Failed: " + e.message);
    }
  };

  const toggleSelect = (id) =>
    setSelected((state) => {
      const next = new Set(state);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });

  const selectAll = () => setSelected(new Set(jobs.map((job) => job.id)));
  const clearAll = () => setSelected(new Set());

  const doBulk = async (action) => {
    if (!selected.size) return;
    if (action === "delete" && !confirm(`Delete ${selected.size} jobs?`)) return;
    setBulking(true);
    try {
      await bulkAction(action, [...selected]);
      setSelected(new Set());
      load();
    } catch (e) {
      alert("Bulk action failed: " + (e.response?.data?.error || e.message));
    }
    setBulking(false);
  };

  const active = jobs.filter((job) => job.enabled).length;
  const failed = jobs.filter((job) => job.last_status === "failed").length;

  const statusColor = (status) =>
    status === "success"
      ? "var(--green)"
      : status === "failed"
        ? "var(--red)"
        : "var(--t3)";

  const jobTypeBadge = (type) =>
    type === "http"
      ? "b-accent"
      : type === "ssh"
        ? "b-amber"
        : type === "port"
          ? "b-green"
          : "b-gray";

  const jobTypeSubtitle = (job) => {
    if (job.job_type === "http") return `${job.http_method} ${job.http_url}`;
    if (job.job_type === "ssh") {
      if (job.node_name) return `${job.node_name}`;
      if (job.ssh_user || job.ssh_host) return `${job.ssh_user}@${job.ssh_host}`;
      return "SSH Job";
    }
    if (job.job_type === "port") {
      if (job.node_name) return `${job.node_name}:${job.ssh_port}`;
      return `${job.ssh_host}:${job.ssh_port}`;
    }
    return job.command;
  };

  const readTags = (job) => {
    try {
      return JSON.parse(job.tags || "[]");
    } catch {
      return [];
    }
  };

  return (
    <div className="page-stack">
      <div className="hero-panel a-up">
        <div className="page-header" style={{ marginBottom: 0 }}>
          <div>
            <h1 className="page-title">Jobs</h1>
            <p className="page-subtitle">
              Schedule shell, HTTP, SSH, and port checks from one operational surface.
              {loading ? "" : ` ${jobs.length} jobs loaded and ${active} are active.`}
            </p>
          </div>
          <div className="page-actions">
            <button className="btn btn-p" onClick={fresh}>
              <svg
                width={12}
                height={12}
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.5"
              >
                <path d="M12 5v14M5 12h14" />
              </svg>
              New Job
            </button>
          </div>
        </div>
      </div>

      {error && (
        <div
          style={{
            padding: "9px 12px",
            borderRadius: "var(--r-md)",
            background: "var(--red-dim)",
            color: "var(--red)",
            fontSize: 12.5,
            borderLeft: "3px solid var(--red)",
          }}
        >
          {error}
        </div>
      )}

      {!loading && jobs.length > 0 && (
        <div className="metrics-grid a-up d1">
          {[
            { label: "Total Jobs", value: jobs.length, meta: "Configured" },
            { label: "Active", value: active, meta: "Scheduling", tone: "var(--green)" },
            { label: "Paused", value: jobs.length - active, meta: "Not running", tone: "var(--amber)" },
            { label: "Failed", value: failed, meta: "Last known state", tone: "var(--red)" },
          ].map((item) => (
            <div key={item.label} className="metric-card">
              <div className="metric-kicker">{item.label}</div>
              <div className="metric-value" style={item.tone ? { color: item.tone } : undefined}>
                {item.value}
              </div>
              <div className="metric-meta">{item.meta}</div>
            </div>
          ))}
        </div>
      )}

      {allTags.length > 0 && (
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button
            className="btn btn-g"
            style={!activeTag ? { background: "var(--accent)", color: "#fff", borderColor: "var(--accent)" } : undefined}
            onClick={() => setActiveTag("")}
          >
            All
          </button>
          {allTags.map((tag) => (
            <button
              key={tag}
              className="btn btn-g"
              style={activeTag === tag ? { background: "var(--accent)", color: "#fff", borderColor: "var(--accent)" } : undefined}
              onClick={() => setActiveTag(activeTag === tag ? "" : tag)}
            >
              #{tag}
            </button>
          ))}
        </div>
      )}

      {loading && (
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {[1, 2, 3].map((item) => (
            <div key={item} className="skel" style={{ height: 88, borderRadius: "var(--r-lg)" }} />
          ))}
        </div>
      )}

      {!loading && !jobs.length && !error && (
        <EmptyState
          icon="◌"
          title="No jobs yet"
          description="Create your first scheduled job to start running work from CronManager."
          action={
            <button className="btn btn-p" onClick={fresh}>
              + New Job
            </button>
          }
        />
      )}

      {!loading && jobs.length > 0 && (
        <div
          className="card"
          style={{
            padding: "10px 12px",
            display: "flex",
            alignItems: "center",
            gap: 8,
            background: selected.size ? "var(--accent-dim)" : "var(--surface)",
            borderColor: selected.size ? "var(--border-hi)" : "var(--border)",
          }}
        >
          <input
            type="checkbox"
            checked={selected.size === jobs.length && jobs.length > 0}
            onChange={(e) => (e.target.checked ? selectAll() : clearAll())}
            style={{ cursor: "pointer", width: 13, height: 13, accentColor: "var(--accent)" }}
          />
          <span style={{ fontSize: 12.5, color: "var(--t2)" }}>
            {selected.size ? `${selected.size} selected` : "Select all jobs"}
          </span>
          {selected.size > 0 && (
            <>
              <div className="div" style={{ width: 1, height: 16 }} />
              <button className="btn btn-g" disabled={bulking} onClick={() => doBulk("enable")} style={{ color: "var(--green)" }}>
                Enable
              </button>
              <button className="btn btn-g" disabled={bulking} onClick={() => doBulk("disable")} style={{ color: "var(--amber)" }}>
                Disable
              </button>
              <button className="btn btn-g" disabled={bulking} onClick={() => doBulk("delete")} style={{ color: "var(--red)" }}>
                Delete
              </button>
              <button className="btn btn-g" onClick={clearAll} style={{ marginLeft: "auto" }}>
                Clear
              </button>
            </>
          )}
        </div>
      )}

      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        {jobs.map((job, index) => (
          <div
            key={job.id}
            className={`card a-up d${Math.min(index + 1, 6)}`}
            style={{
              padding: "14px 16px",
              opacity: job.enabled ? 1 : 0.62,
              borderColor: selected.has(job.id) ? "var(--border-hi)" : undefined,
              background: selected.has(job.id) ? "rgba(63,140,255,.06)" : undefined,
            }}
          >
            <div style={{ display: "flex", alignItems: "flex-start", gap: 12 }}>
              <input
                type="checkbox"
                checked={selected.has(job.id)}
                onChange={() => toggleSelect(job.id)}
                onClick={(e) => e.stopPropagation()}
                style={{
                  cursor: "pointer",
                  width: 13,
                  height: 13,
                  marginTop: 4,
                  accentColor: "var(--accent)",
                  flexShrink: 0,
                }}
              />

              <div className={`tog ${job.enabled ? "on" : ""}`} onClick={() => toggle(job.id)} />

              <div
                className="dot"
                style={{
                  marginTop: 6,
                  background: statusColor(job.last_status),
                  animation:
                    job.last_status === "success" && job.enabled
                      ? "blink 2.5s ease infinite"
                      : "none",
                }}
              />

              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap", marginBottom: 6 }}>
                  <span style={{ fontWeight: 600, fontSize: 14 }}>{job.name}</span>
                  <span className={`badge ${jobTypeBadge(job.job_type)}`}>{job.job_type}</span>
                  {job.depends_on && <span className="badge b-amber">dep</span>}
                  {job.notify_on_fail ? <span className="badge b-gray">alert</span> : null}
                  {job.webhook_secret ? <span className="badge b-green">webhook</span> : null}
                  {role !== "user" && job.owner_username && job.owner_username !== user && (
                    <span className="badge b-accent">@{job.owner_username}</span>
                  )}
                  {readTags(job).map((tag) => (
                    <button
                      key={tag}
                      className="badge b-gray"
                      style={{ cursor: "pointer", border: "1px solid var(--border)" }}
                      onClick={() => setActiveTag(tag)}
                    >
                      #{tag}
                    </button>
                  ))}
                </div>

                <div
                  style={{
                    fontFamily: "'JetBrains Mono',monospace",
                    fontSize: 11.5,
                    color: "var(--t3)",
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                    whiteSpace: "nowrap",
                    marginBottom: 10,
                  }}
                >
                  {jobTypeSubtitle(job)}
                </div>

                <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
                  <span className="badge b-accent">{job.cron_expr}</span>
                  <span className="badge b-gray">{job.last_status || "unknown"}</span>
                </div>
              </div>

              <div style={{ display: "flex", gap: 4, flexShrink: 0 }}>
                <button
                  className="btn-ico"
                  onClick={() => runNow(job)}
                  disabled={running[job.id]}
                  title="Run now"
                  style={{ color: running[job.id] ? "var(--accent)" : "var(--t3)" }}
                >
                  {running[job.id] ? (
                    <svg
                      width={13}
                      height={13}
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      style={{ animation: "spin .7s linear infinite" }}
                    >
                      <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83" />
                    </svg>
                  ) : (
                    <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                      <polygon points="5,3 19,12 5,21 5,3" />
                    </svg>
                  )}
                </button>

                <button
                  className="btn-ico"
                  onClick={() => (job.webhook_secret ? revokeWH(job) : genWebhook(job))}
                  title={job.webhook_secret ? "Revoke webhook" : "Generate webhook URL"}
                  style={{ color: job.webhook_secret ? "var(--green)" : "var(--t3)" }}
                >
                  <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                    <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" />
                    <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" />
                  </svg>
                </button>

                <button
                  className="btn-ico"
                  onClick={() => copyBadge(job.id)}
                  title="Copy status badge"
                  style={{ color: copied === job.id ? "var(--green)" : "var(--t3)" }}
                >
                  {copied === job.id ? (
                    <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <polyline points="20,6 9,17 4,12" />
                    </svg>
                  ) : (
                    <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                      <rect x="9" y="9" width="13" height="13" rx="2" />
                      <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                    </svg>
                  )}
                </button>

                <button className="btn-ico" onClick={() => edit(job)} title="Edit">
                  <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                    <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                    <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4z" />
                  </svg>
                </button>

                <button
                  className="btn-ico"
                  onClick={() => del(job.id)}
                  title="Delete"
                  onMouseOver={(e) => (e.currentTarget.style.color = "var(--red)")}
                  onMouseOut={(e) => (e.currentTarget.style.color = "var(--t3)")}
                >
                  <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                    <polyline points="3 6 5 6 21 6" />
                    <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6M9 6V4h6v2" />
                  </svg>
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>

      {liveLog && <LiveLog jobId={liveLog} onClose={() => setLiveLog(null)} />}

      {modal && (
        <JobModal
          job={editing}
          jobs={jobs}
          onClose={() => setModal(false)}
          onSaved={() => {
            setModal(false);
            load();
          }}
        />
      )}
    </div>
  );
}
