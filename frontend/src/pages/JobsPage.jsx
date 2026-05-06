import { useState, useMemo } from "react";
import { useAuth } from "../context/useAuth";
import { getBadgeUrl } from "../api";
import { EmptyState, Button, Input, Badge } from "../components/AppUI";
import JobModal from "../components/JobModal";
import LiveLog from "../components/LiveLog";
import useJobsResource from "../hooks/useJobsResource";
import { useToast } from "../context/ToastContext";

export default function JobsPage() {
  const { role, user } = useAuth();
  const showToast = useToast();
  const [modal, setModal] = useState(false);
  const [editing, setEditing] = useState(null);
  const [running, setRunning] = useState({});
  const [copied, setCopied] = useState(null);
  const [liveLog, setLiveLog] = useState(null);
  const [selected, setSelected] = useState(new Set());
  const [bulking, setBulking] = useState(false);
  const [activeTag, setActiveTag] = useState("");
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState("name");

  const {
    jobs,
    tags: allTags,
    loading,
    error,
    load,
    deleteEntry,
    toggleEntry,
    runEntry,
    generateHook,
    revokeHook,
    bulk,
  } = useJobsResource(activeTag);

  const filteredJobs = useMemo(() => {
    let res = jobs.filter(
      (j) =>
        j.name.toLowerCase().includes(search.toLowerCase()) ||
        j.command.toLowerCase().includes(search.toLowerCase()) ||
        (j.owner_username && j.owner_username.toLowerCase().includes(search.toLowerCase())),
    );

    res.sort((a, b) => {
      if (sortBy === "name") return a.name.localeCompare(b.name);
      if (sortBy === "status") return (a.last_status || "").localeCompare(b.last_status || "");
      if (sortBy === "type") return a.job_type.localeCompare(b.job_type);
      return 0;
    });

    return res;
  }, [jobs, search, sortBy]);

  const del = async (id) => {
    if (!confirm("Delete job?")) return;
    try {
      await deleteEntry(id);
      showToast("Job deleted");
      load();
    } catch (e) {
      showToast(e.message, "error");
    }
  };

  const toggle = async (id) => {
    try {
      await toggleEntry(id);
      load();
    } catch (e) {
      showToast(e.message, "error");
    }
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
      await runEntry(job.id);
      showToast(`Job "${job.name}" triggered`);
    } catch (e) {
      showToast("Run failed: " + (e.response?.data?.error || e.message), "error");
    }
    setRunning((state) => ({ ...state, [job.id]: false }));
    load();
  };

  const copyBadge = (id) => {
    const markdown = `![cronmanager](${getBadgeUrl(id)})`;
    navigator.clipboard.writeText(markdown);
    setCopied(id);
    showToast("Badge Markdown copied");
    setTimeout(() => setCopied(null), 2000);
  };

  const getWebhookUrl = (secret) => {
    const base = import.meta.env.VITE_API_URL || "";
    return `${base}/api/webhooks/trigger/${secret}`;
  };

  const genWebhook = async (job) => {
    try {
      const secret = await generateHook(job.id);
      const url = getWebhookUrl(secret);
      navigator.clipboard.writeText(url);
      showToast("Webhook URL copied to clipboard");
      load();
    } catch (e) {
      showToast("Failed: " + (e.response?.data?.error || e.message), "error");
    }
  };

  const revokeWH = async (job) => {
    if (!confirm(`Revoke webhook for "${job.name}"?`)) return;
    try {
      await revokeHook(job.id);
      showToast("Webhook revoked");
      load();
    } catch (e) {
      showToast("Failed: " + e.message, "error");
    }
  };

  const toggleSelect = (id) =>
    setSelected((state) => {
      const next = new Set(state);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });

  const selectAll = () => setSelected(new Set(filteredJobs.map((job) => job.id)));
  const clearAll = () => setSelected(new Set());

  const doBulk = async (action) => {
    if (!selected.size) return;
    if (action === "delete" && !confirm(`Delete ${selected.size} jobs?`)) return;
    setBulking(true);
    try {
      await bulk(action, [...selected]);
      showToast(`Bulk ${action} completed`);
      setSelected(new Set());
      load();
    } catch (e) {
      showToast("Bulk action failed: " + (e.response?.data?.error || e.message), "error");
    }
    setBulking(false);
  };

  const activeCount = jobs.filter((job) => job.enabled).length;
  const failedCount = jobs.filter((job) => job.last_status === "failed").length;

  const statusColor = (status) =>
    status === "success" ? "var(--green)" : status === "failed" ? "var(--red)" : "var(--t3)";

  const jobTypeVariant = (type) =>
    type === "http" ? "accent" : type === "ssh" ? "amber" : type === "port" ? "green" : "gray";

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
              {loading ? "" : ` ${jobs.length} jobs loaded and ${activeCount} are active.`}
            </p>
          </div>
          <div className="page-actions">
            <Button
              variant="primary"
              onClick={fresh}
              icon={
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
              }
            >
              New Job
            </Button>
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
            { label: "Active", value: activeCount, meta: "Scheduling", tone: "var(--green)" },
            {
              label: "Paused",
              value: jobs.length - activeCount,
              meta: "Not running",
              tone: "var(--amber)",
            },
            { label: "Failed", value: failedCount, meta: "Last known state", tone: "var(--red)" },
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

      <div
        className="a-up d2"
        style={{ display: "flex", gap: 12, alignItems: "flex-end", flexWrap: "wrap" }}
      >
        <div style={{ flex: 1, minWidth: 200 }}>
          <Input
            placeholder="Search by name, command or owner..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        <div style={{ width: 140 }}>
          <label className="lbl">Sort By</label>
          <select className="inp" value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
            <option value="name">Name</option>
            <option value="status">Status</option>
            <option value="type">Type</option>
          </select>
        </div>

        {allTags.length > 0 && (
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", flex: 1 }}>
            <button
              className={`filter-chip ${!activeTag ? "active" : ""}`}
              onClick={() => setActiveTag("")}
            >
              All
            </button>
            {allTags.map((tag) => (
              <button
                key={tag}
                className={`filter-chip ${activeTag === tag ? "active" : ""}`}
                onClick={() => setActiveTag(activeTag === tag ? "" : tag)}
              >
                #{tag}
              </button>
            ))}
          </div>
        )}
      </div>

      {loading && (
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {[1, 2, 3].map((item) => (
            <div key={item} className="skel" style={{ height: 88, borderRadius: "var(--r-lg)" }} />
          ))}
        </div>
      )}

      {!loading && !filteredJobs.length && !error && (
        <EmptyState
          icon="◌"
          title={search ? "No matches found" : "No jobs yet"}
          description={
            search
              ? `No jobs matching "${search}" found.`
              : "Create your first scheduled job to start running work from CronManager."
          }
          action={
            <Button variant="primary" onClick={fresh}>
              + New Job
            </Button>
          }
        />
      )}

      {!loading && filteredJobs.length > 0 && (
        <div
          className="card a-up d3"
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
            checked={selected.size === filteredJobs.length && filteredJobs.length > 0}
            onChange={(e) => (e.target.checked ? selectAll() : clearAll())}
            style={{ cursor: "pointer", width: 13, height: 13, accentColor: "var(--accent)" }}
          />
          <span style={{ fontSize: 12.5, color: "var(--t2)" }}>
            {selected.size ? `${selected.size} selected` : "Select all visible"}
          </span>
          {selected.size > 0 && (
            <>
              <div className="div" style={{ width: 1, height: 16 }} />
              <Button
                variant="secondary"
                size="sm"
                disabled={bulking}
                onClick={() => doBulk("enable")}
                style={{ color: "var(--green)" }}
              >
                Enable
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={bulking}
                onClick={() => doBulk("disable")}
                style={{ color: "var(--amber)" }}
              >
                Disable
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={bulking}
                onClick={() => doBulk("delete")}
                style={{ color: "var(--red)" }}
              >
                Delete
              </Button>
              <Button variant="secondary" size="sm" onClick={clearAll} style={{ marginLeft: "auto" }}>
                Clear
              </Button>
            </>
          )}
        </div>
      )}

      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        {filteredJobs.map((job, index) => (
          <div
            key={job.id}
            className={`card a-up d${Math.min(index + 4, 8)}`}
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
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 6,
                    flexWrap: "wrap",
                    marginBottom: 6,
                  }}
                >
                  <span style={{ fontWeight: 600, fontSize: 14 }}>{job.name}</span>
                  <Badge variant={jobTypeVariant(job.job_type)}>{job.job_type}</Badge>
                  {job.depends_on && <Badge variant="amber">dep</Badge>}
                  {job.notify_on_fail ? <Badge variant="gray">alert</Badge> : null}
                  {job.webhook_secret ? <Badge variant="green">webhook</Badge> : null}
                  {role !== "user" && job.owner_username && job.owner_username !== user && (
                    <Badge variant="accent">@{job.owner_username}</Badge>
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
                  <Badge variant="accent">{job.cron_expr}</Badge>
                  <Badge variant="gray">{job.last_status || "unknown"}</Badge>
                </div>
              </div>

              <div style={{ display: "flex", gap: 4, flexShrink: 0 }}>
                <Button
                  variant="ghost"
                  onClick={() => runNow(job)}
                  disabled={running[job.id]}
                  title="Run now"
                  style={{ color: running[job.id] ? "var(--accent)" : "var(--t3)" }}
                  icon={
                    running[job.id] ? (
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
                    )
                  }
                />

                <Button
                  variant="ghost"
                  onClick={() => (job.webhook_secret ? revokeWH(job) : genWebhook(job))}
                  title={job.webhook_secret ? "Revoke webhook" : "Generate webhook URL"}
                  style={{ color: job.webhook_secret ? "var(--green)" : "var(--t3)" }}
                  icon={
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
                  }
                />

                <Button
                  variant="ghost"
                  onClick={() => copyBadge(job.id)}
                  title="Copy status badge"
                  style={{ color: copied === job.id ? "var(--green)" : "var(--t3)" }}
                  icon={
                    copied === job.id ? (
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
                    )
                  }
                />

                <Button
                  variant="ghost"
                  onClick={() => edit(job)}
                  title="Edit"
                  icon={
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
                  }
                />

                <Button
                  variant="ghost"
                  onClick={() => del(job.id)}
                  title="Delete"
                  className="btn-danger-hover"
                  icon={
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
                  }
                />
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
