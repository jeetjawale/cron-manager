import { useEffect, useState, useCallback } from "react";
import { useAuth } from "../context/AuthContext";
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
      const [r, t] = await Promise.all([getJobs(activeTag), getAllTags()]);
      setJobs(r.data);
      setAllTags(t.data);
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
    if (confirm("Delete job?")) {
      await deleteJob(id);
      load();
    }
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
    setRunning((r) => ({ ...r, [job.id]: true }));
    setLiveLog(job.id);
    try {
      await runJobNow(job.id);
    } catch (e) {
      alert("Run failed: " + (e.response?.data?.error || e.message));
    }
    setRunning((r) => ({ ...r, [job.id]: false }));
    load();
  };

  const copyBadge = (id) => {
    const md = `![cronmanager](${getBadgeUrl(id)})`;
    navigator.clipboard.writeText(md);
    setCopied(id);
    setTimeout(() => setCopied(null), 2000);
  };

  // BUG FIX: hardcoded localhost:5000 — now uses relative URL via Vite proxy
  const getWebhookUrl = (secret) => {
    const base = import.meta.env.VITE_API_URL || "";
    return `${base}/api/webhooks/trigger/${secret}`;
  };

  const genWebhook = async (job) => {
    try {
      const r = await generateWebhook(job.id);
      const url = getWebhookUrl(r.data.webhook_secret);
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
    setSelected((s) => {
      const n = new Set(s);
      n.has(id) ? n.delete(id) : n.add(id);
      return n;
    });
  const selectAll = () => setSelected(new Set(jobs.map((j) => j.id)));
  const clearAll = () => setSelected(new Set());

  const doBulk = async (action) => {
    if (!selected.size) return;
    if (action === "delete" && !confirm(`Delete ${selected.size} jobs?`))
      return;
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

  const active = jobs.filter((j) => j.enabled).length;
  const statusColor = (s) =>
    s === "success"
      ? "var(--green)"
      : s === "failed"
        ? "var(--red)"
        : "var(--t3)";

  const jobTypeBadge = (t) =>
    t === "http"
      ? "b-accent"
      : t === "ssh"
        ? "b-amber"
        : t === "port"
          ? "b-green"
          : "b-gray";

  const jobTypeSubtitle = (job) => {
    if (job.job_type === "http") return `${job.http_method} ${job.http_url}`;
    if (job.job_type === "ssh") {
      // Job created via node picker: ssh_host/ssh_user are blank, use node_name instead
      if (job.node_name) return `🖥 ${job.node_name}`;
      if (job.ssh_user || job.ssh_host) return `${job.ssh_user}@${job.ssh_host}`;
      return "SSH Job";
    }
    if (job.job_type === "port") {
      if (job.node_name) return `🖥 ${job.node_name}:${job.ssh_port}`;
      return `${job.ssh_host}:${job.ssh_port}`;
    }
    return job.command;
  };

  return (
    <div>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          marginBottom: 22,
        }}
      >
        <div>
          <h1
            style={{
              fontSize: 19,
              fontWeight: 600,
              letterSpacing: "-.4px",
              marginBottom: 2,
            }}
          >
            Jobs
          </h1>
          <p style={{ fontSize: 12.5, color: "var(--t3)" }}>
            {loading ? "—" : `${jobs.length} total · ${active} active`}
          </p>
        </div>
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

      {/* BUG FIX: error banner */}
      {error && (
        <div
          style={{
            padding: "9px 12px",
            borderRadius: "var(--r-md)",
            marginBottom: 14,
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
        <div
          className="a-up d1"
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(4,1fr)",
            gap: 8,
            marginBottom: 16,
          }}
        >
          {[
            { n: "Total", v: jobs.length, c: "var(--t1)" },
            { n: "Active", v: active, c: "var(--green)" },
            { n: "Paused", v: jobs.length - active, c: "var(--amber)" },
            {
              n: "Failed",
              v: jobs.filter((j) => j.last_status === "failed").length,
              c: "var(--red)",
            },
          ].map(({ n, v, c }) => (
            <div key={n} className="stat">
              <div
                style={{
                  fontSize: 22,
                  fontWeight: 600,
                  color: c,
                  lineHeight: 1,
                }}
              >
                {v}
              </div>
              <div style={{ fontSize: 11.5, color: "var(--t3)", marginTop: 4 }}>
                {n}
              </div>
            </div>
          ))}
        </div>
      )}

      {allTags.length > 0 && (
        <div
          style={{
            display: "flex",
            gap: 6,
            flexWrap: "wrap",
            marginBottom: 12,
          }}
        >
          <button
            onClick={() => setActiveTag("")}
            style={{
              padding: "3px 10px",
              borderRadius: 20,
              fontSize: 12,
              cursor: "pointer",
              fontFamily: "inherit",
              transition: "all .14s",
              border: "none",
              background: !activeTag ? "var(--accent)" : "var(--elevated)",
              color: !activeTag ? "#fff" : "var(--t2)",
            }}
          >
            All
          </button>
          {allTags.map((tag) => (
            <button
              key={tag}
              onClick={() => setActiveTag(activeTag === tag ? "" : tag)}
              style={{
                padding: "3px 10px",
                borderRadius: 20,
                fontSize: 12,
                cursor: "pointer",
                fontFamily: "inherit",
                transition: "all .14s",
                border: "none",
                background:
                  activeTag === tag ? "var(--accent)" : "var(--elevated)",
                color: activeTag === tag ? "#fff" : "var(--t2)",
              }}
            >
              #{tag}
            </button>
          ))}
        </div>
      )}

      {loading && (
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          {[1, 2, 3].map((i) => (
            <div key={i} className="skel" style={{ height: 56 }} />
          ))}
        </div>
      )}

      {!loading && !jobs.length && !error && (
        <div
          className="a-up d2"
          style={{
            textAlign: "center",
            padding: "52px 20px",
            border: "1px dashed var(--border)",
            borderRadius: "var(--r-lg)",
          }}
        >
          <p style={{ fontWeight: 500, marginBottom: 4 }}>No jobs yet</p>
          <p style={{ fontSize: 12.5, color: "var(--t3)", marginBottom: 18 }}>
            Create your first scheduled job
          </p>
          <button className="btn btn-p" onClick={fresh}>
            + New Job
          </button>
        </div>
      )}

      {!loading && jobs.length > 0 && (
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 8,
            marginBottom: 10,
            padding: "7px 12px",
            background:
              selected.size > 0 ? "rgba(91,95,199,.08)" : "var(--surface)",
            border: `1px solid ${selected.size > 0 ? "rgba(91,95,199,.25)" : "var(--border)"}`,
            borderRadius: "var(--r-md)",
            transition: "all .2s",
          }}
        >
          <input
            type="checkbox"
            checked={selected.size === jobs.length && jobs.length > 0}
            onChange={(e) => (e.target.checked ? selectAll() : clearAll())}
            style={{
              cursor: "pointer",
              width: 13,
              height: 13,
              accentColor: "var(--accent)",
            }}
          />
          <span style={{ fontSize: 12, color: "var(--t2)" }}>
            {selected.size > 0 ? `${selected.size} selected` : "Select all"}
          </span>
          {selected.size > 0 && (
            <>
              <div
                style={{
                  width: 1,
                  height: 14,
                  background: "var(--border)",
                  margin: "0 4px",
                }}
              />
              {[
                { label: "Enable", action: "enable", color: "var(--green)" },
                { label: "Disable", action: "disable", color: "var(--amber)" },
                { label: "Delete", action: "delete", color: "var(--red)" },
              ].map(({ label, action, color }) => (
                <button
                  key={action}
                  onClick={() => doBulk(action)}
                  disabled={bulking}
                  style={{
                    color,
                    fontSize: 12,
                    padding: "3px 10px",
                    cursor: "pointer",
                    border: `1px solid ${color}35`,
                    borderRadius: "var(--r-sm)",
                    background: "transparent",
                    fontFamily: "inherit",
                    fontWeight: 500,
                  }}
                >
                  {label}
                </button>
              ))}
              <button
                onClick={clearAll}
                style={{
                  marginLeft: "auto",
                  fontSize: 11.5,
                  color: "var(--t3)",
                  background: "none",
                  border: "none",
                  cursor: "pointer",
                  fontFamily: "inherit",
                }}
              >
                Clear
              </button>
            </>
          )}
        </div>
      )}

      <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
        {jobs.map((job, i) => (
          <div
            key={job.id}
            className={`card a-up d${Math.min(i + 1, 6)}`}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 11,
              padding: "10px 13px",
              opacity: job.enabled ? 1 : 0.55,
              transition: "opacity .2s, border-color .15s",
              borderColor: selected.has(job.id)
                ? "rgba(91,95,199,.4)"
                : undefined,
              background: selected.has(job.id)
                ? "rgba(91,95,199,.05)"
                : undefined,
            }}
          >
            <input
              type="checkbox"
              checked={selected.has(job.id)}
              onChange={() => toggleSelect(job.id)}
              onClick={(e) => e.stopPropagation()}
              style={{
                cursor: "pointer",
                width: 13,
                height: 13,
                accentColor: "var(--accent)",
                flexShrink: 0,
              }}
            />

            <div
              className={`tog ${job.enabled ? "on" : ""}`}
              onClick={() => toggle(job.id)}
            />

            <div
              style={{
                width: 7,
                height: 7,
                borderRadius: "50%",
                flexShrink: 0,
                background: statusColor(job.last_status),
                animation:
                  job.last_status === "success" && job.enabled
                    ? "blink 2.5s ease infinite"
                    : "none",
              }}
            />

            <div style={{ flex: 1, minWidth: 0 }}>
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 6,
                  marginBottom: 2,
                }}
              >
                <span style={{ fontWeight: 500, fontSize: 13.5 }}>
                  {job.name}
                </span>
                <span className={`badge ${jobTypeBadge(job.job_type)}`}>
                  {job.job_type}
                </span>
                {job.depends_on && <span className="badge b-amber">dep</span>}
                {job.notify_on_fail ? (
                  <span className="badge b-gray">🔔</span>
                ) : null}
                {job.webhook_secret && (
                  <span className="badge b-green">webhook</span>
                )}
                {/* Owner badge — shown to admin/manager for jobs they don't own */}
                {role !== "user" &&
                  job.owner_username &&
                  job.owner_username !== user && (
                    <span
                      style={{
                        fontSize: 10,
                        padding: "2px 7px",
                        borderRadius: 10,
                        background: "rgba(91,95,199,.12)",
                        color: "var(--accent)",
                        border: "1px solid rgba(91,95,199,.25)",
                      }}
                    >
                      @{job.owner_username}
                    </span>
                  )}
                {(() => {
                  try {
                    return JSON.parse(job.tags || "[]").map((tag) => (
                      <span
                        key={tag}
                        onClick={() => setActiveTag(tag)}
                        style={{
                          fontSize: 10,
                          padding: "2px 7px",
                          borderRadius: 10,
                          background: "var(--elevated)",
                          color: "var(--t3)",
                          cursor: "pointer",
                          border: "1px solid var(--border)",
                        }}
                      >
                        #{tag}
                      </span>
                    ));
                  } catch {
                    return null;
                  }
                })()}
              </div>
              <div
                style={{
                  fontFamily: "'JetBrains Mono',monospace",
                  fontSize: 11.5,
                  color: "var(--t3)",
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                  whiteSpace: "nowrap",
                }}
              >
                {jobTypeSubtitle(job)}
              </div>
            </div>

            <span className="badge b-accent" style={{ flexShrink: 0 }}>
              {job.cron_expr}
            </span>

            <div style={{ display: "flex", gap: 2, flexShrink: 0 }}>
              {/* Run now */}
              <button
                className="btn-ico"
                onClick={() => runNow(job)}
                disabled={running[job.id]}
                title="Run now"
                style={{
                  color: running[job.id] ? "var(--accent)" : "var(--t3)",
                }}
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
                  <svg
                    width={13}
                    height={13}
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.8"
                  >
                    <polygon points="5,3 19,12 5,21 5,3" />
                  </svg>
                )}
              </button>

              {/* Webhook — generate or revoke */}
              <button
                className="btn-ico"
                onClick={() =>
                  job.webhook_secret ? revokeWH(job) : genWebhook(job)
                }
                title={
                  job.webhook_secret ? "Revoke webhook" : "Generate webhook URL"
                }
                style={{
                  color: job.webhook_secret ? "var(--green)" : "var(--t3)",
                }}
              >
                <svg
                  width={13}
                  height={13}
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                >
                  <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" />
                  <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" />
                </svg>
              </button>

              {/* Copy badge */}
              <button
                className="btn-ico"
                onClick={() => copyBadge(job.id)}
                title="Copy status badge"
                style={{
                  color: copied === job.id ? "var(--green)" : "var(--t3)",
                }}
              >
                {copied === job.id ? (
                  <svg
                    width={13}
                    height={13}
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                  >
                    <polyline points="20,6 9,17 4,12" />
                  </svg>
                ) : (
                  <svg
                    width={13}
                    height={13}
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.8"
                  >
                    <rect x="9" y="9" width="13" height="13" rx="2" />
                    <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                  </svg>
                )}
              </button>

              {/* Edit */}
              <button
                className="btn-ico"
                onClick={() => edit(job)}
                title="Edit"
              >
                <svg
                  width={13}
                  height={13}
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                >
                  <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                  <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4z" />
                </svg>
              </button>

              {/* Delete */}
              <button
                className="btn-ico"
                onClick={() => del(job.id)}
                title="Delete"
                onMouseOver={(e) =>
                  (e.currentTarget.style.color = "var(--red)")
                }
                onMouseOut={(e) => (e.currentTarget.style.color = "var(--t3)")}
              >
                <svg
                  width={13}
                  height={13}
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                >
                  <polyline points="3 6 5 6 21 6" />
                  <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6M9 6V4h6v2" />
                </svg>
              </button>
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
