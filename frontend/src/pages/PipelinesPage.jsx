import { useEffect, useState } from "react";
import {
  getPipelines,
  createPipeline,
  updatePipeline,
  deletePipeline,
  runPipeline,
  getPipelineRuns,
  getJobs,
  cancelPipelineRun,
} from "../api";
import {
  EmptyState,
  EntityRow,
  EntityRowCard,
  MetaPill,
  ModalShell,
  Button,
  Badge,
} from "../components/AppUI";
import { formatLocalDateTime } from "../lib/time";
import { useToast } from "../context/ToastContext";

export default function PipelinesPage() {
  const showToast = useToast();
  const [pipelines, setPipelines] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modal, setModal] = useState(false);
  const [editing, setEditing] = useState(null);
  const [runs, setRuns] = useState({});
  const [running, setRunning] = useState({});

  const load = async () => {
    try {
      const [p, j] = await Promise.all([getPipelines(), getJobs()]);
      setPipelines(p.data);
      setJobs(j.data);
      setError("");
    } catch (e) {
      setError("Failed to load: " + (e.response?.data?.error || e.message));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    Promise.resolve().then(load);
  }, []);

  const del = async (id) => {
    if (!confirm("Delete pipeline?")) return;
    try {
      await deletePipeline(id);
      showToast("Pipeline deleted");
      load();
    } catch (e) {
      showToast("Delete failed: " + (e.response?.data?.error || e.message), "error");
    }
  };

  const run = async (id) => {
    setRunning((r) => ({ ...r, [id]: true }));
    try {
      await runPipeline(id);
      showToast("Pipeline execution started");
      for (const delay of [800, 2500, 5000]) {
        setTimeout(async () => {
          try {
            const r = await getPipelineRuns(id);
            setRuns((prev) => ({ ...prev, [id]: r.data }));
          } catch (error) {
            console.error("Failed to refresh pipeline runs", error);
          }
        }, delay);
      }
    } catch (e) {
      showToast("Run failed: " + (e.response?.data?.error || e.message), "error");
    }
    setRunning((r) => ({ ...r, [id]: false }));
  };

  const toggleRuns = async (id) => {
    if (runs[id]) {
      setRuns((r) => ({ ...r, [id]: null }));
      return;
    }
    try {
      const r = await getPipelineRuns(id);
      setRuns((prev) => ({ ...prev, [id]: r.data }));
    } catch (e) {
      showToast("Failed to load runs: " + e.message, "error");
    }
  };

  const statusVariant = (s) =>
    s === "success"
      ? "green"
      : s === "failed"
        ? "red"
        : s === "running"
          ? "amber"
          : s === "cancelled"
            ? "red"
            : s === "pending"
              ? "accent"
              : "gray";

  return (
    <div className="page-stack">
      <div className="hero-panel a-up">
        <div className="page-header" style={{ marginBottom: 0 }}>
          <div>
            <h1 className="page-title">Pipelines</h1>
            <p className="page-subtitle">
              Chain existing jobs into ordered flows, stop on failure, and inspect step-by-step
              outcomes after each run.
            </p>
          </div>
          <div className="page-actions">
            <Button
              variant="primary"
              onClick={() => {
                setEditing(null);
                setModal(true);
              }}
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
              New Pipeline
            </Button>
          </div>
        </div>
      </div>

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

      {loading && (
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          {[1, 2].map((i) => (
            <div key={i} className="skel" style={{ height: 72 }} />
          ))}
        </div>
      )}

      {!loading && !error && !pipelines.length && (
        <EmptyState
          icon="→"
          title="No pipelines yet"
          description="Chain multiple jobs to run in sequence."
          action={
            <Button
              variant="primary"
              onClick={() => {
                setEditing(null);
                setModal(true);
              }}
            >
              + New Pipeline
            </Button>
          }
        />
      )}

      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        {pipelines.map((p, i) => {
          const steps = JSON.parse(p.steps || "[]");
          const jobNames = steps.map(
            (s) => jobs.find((j) => j.id === s.job_id)?.name || `#${s.job_id}`,
          );

          return (
            <EntityRowCard key={p.id} delay={i + 1}>
              <EntityRow
                title={p.name}
                meta={
                  <div style={{ display: "flex", alignItems: "center", gap: 4, flexWrap: "wrap" }}>
                    {jobNames.map((name, idx) => (
                      <span key={idx} style={{ display: "flex", alignItems: "center", gap: 4 }}>
                        <MetaPill mono>{name}</MetaPill>
                        {idx < jobNames.length - 1 && (
                          <svg
                            width={10}
                            height={10}
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="var(--t3)"
                            strokeWidth="2"
                          >
                            <path d="M5 12h14M12 5l7 7-7 7" />
                          </svg>
                        )}
                      </span>
                    ))}
                    {steps.length === 0 && (
                      <span style={{ fontSize: 11, color: "var(--t3)" }}>No steps yet</span>
                    )}
                  </div>
                }
                actions={
                  <>
                    <Button
                      variant="ghost"
                      onClick={() => run(p.id)}
                      disabled={running[p.id]}
                      title="Run pipeline"
                      style={{ color: running[p.id] ? "var(--accent)" : "var(--t3)" }}
                      icon={
                        running[p.id] ? (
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
                      onClick={() => toggleRuns(p.id)}
                      title="View run history"
                      style={{ color: "var(--t3)" }}
                      icon={
                        <svg
                          width={13}
                          height={13}
                          viewBox="0 0 24 24"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="1.8"
                        >
                          <circle cx="12" cy="12" r="10" />
                          <polyline points="12,6 12,12 16,14" />
                        </svg>
                      }
                    />

                    <Button
                      variant="ghost"
                      onClick={() => {
                        setEditing(p);
                        setModal(true);
                      }}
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
                      onClick={() => del(p.id)}
                      title="Delete"
                      onMouseOver={(e) => (e.currentTarget.style.color = "var(--red)")}
                      onMouseOut={(e) => (e.currentTarget.style.color = "var(--t3)")}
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
                  </>
                }
              />

              {runs[p.id] && runs[p.id].length > 0 && (
                <div
                  className="a-in"
                  style={{
                    borderTop: "1px solid var(--border)",
                    padding: "10px 14px",
                    display: "flex",
                    flexDirection: "column",
                    gap: 6,
                  }}
                >
                  <p
                    style={{
                      fontSize: 11,
                      fontWeight: 600,
                      color: "var(--t2)",
                      textTransform: "uppercase",
                      letterSpacing: ".06em",
                      marginBottom: 2,
                    }}
                  >
                    Recent Runs
                  </p>
                  {runs[p.id].slice(0, 5).map((run) => {
                    const results = JSON.parse(run.step_results || "[]");
                    return (
                      <div
                        key={run.id}
                        style={{
                          display: "flex",
                          alignItems: "center",
                          gap: 10,
                          padding: "7px 10px",
                          background: "var(--elevated)",
                          borderRadius: "var(--r-md)",
                        }}
                      >
                        <div
                          className="dot"
                          style={{
                            background:
                              run.status === "success"
                                ? "var(--green)"
                                : run.status === "failed" || run.status === "cancelled"
                                  ? "var(--red)"
                                  : "var(--amber)",
                            flexShrink: 0,
                          }}
                        />
                        <span
                          style={{
                            fontFamily: "'JetBrains Mono',monospace",
                            fontSize: 11,
                            color: "var(--t3)",
                          }}
                        >
                          {formatLocalDateTime(run.started_at, {
                            month: "short",
                            day: "numeric",
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </span>
                        <Badge variant={statusVariant(run.status)}>{run.status}</Badge>
                        {(run.status === "pending" || run.status === "running") && (
                          <Button
                            variant="ghost"
                            onClick={async () => {
                              try {
                                await cancelPipelineRun(run.id);
                                showToast("Pipeline cancel requested");
                                const next = await getPipelineRuns(p.id);
                                setRuns((prev) => ({ ...prev, [p.id]: next.data }));
                              } catch (e) {
                                showToast(
                                  "Cancel failed: " + (e.response?.data?.error || e.message),
                                  "error",
                                );
                              }
                            }}
                            title="Cancel run"
                            icon={<span>✕</span>}
                          />
                        )}
                        <div style={{ display: "flex", gap: 4, marginLeft: 4 }}>
                          {results.map((r, idx) => (
                            <div
                              key={idx}
                              style={{
                                width: 16,
                                height: 16,
                                borderRadius: 3,
                                background: r.exit_code === 0 ? "var(--green)" : "var(--red)",
                              }}
                              title={`${r.job_name}: exit ${r.exit_code}`}
                            />
                          ))}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}

              {runs[p.id] && runs[p.id].length === 0 && (
                <div style={{ borderTop: "1px solid var(--border)", padding: "10px 14px" }}>
                  <p style={{ fontSize: 12, color: "var(--t3)" }}>No runs yet</p>
                </div>
              )}
            </EntityRowCard>
          );
        })}
      </div>

      {modal && (
        <PipelineModal
          pipeline={editing}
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

function PipelineModal({ pipeline, jobs, onClose, onSaved }) {
  const showToast = useToast();
  const [name, setName] = useState(pipeline?.name || "");
  const [steps, setSteps] = useState(pipeline ? JSON.parse(pipeline.steps || "[]") : []);
  const [saving, setSaving] = useState(false);

  const addStep = () => setSteps((s) => [...s, { job_id: "", stop_on_fail: true }]);
  const removeStep = (i) => setSteps((s) => s.filter((_, j) => j !== i));
  const setStep = (i, k, v) => setSteps((s) => s.map((st, j) => (j === i ? { ...st, [k]: v } : st)));
  const moveUp = (i) => {
    if (i === 0) return;
    setSteps((s) => {
      const n = [...s];
      [n[i - 1], n[i]] = [n[i], n[i - 1]];
      return n;
    });
  };
  const moveDown = (i) => {
    if (i === steps.length - 1) return;
    setSteps((s) => {
      const n = [...s];
      [n[i], n[i + 1]] = [n[i + 1], n[i]];
      return n;
    });
  };

  const save = async () => {
    if (!name.trim()) {
      showToast("Pipeline name required", "error");
      return;
    }
    if (steps.some((s) => !s.job_id)) {
      showToast("All steps must have a job selected", "error");
      return;
    }
    setSaving(true);
    try {
      const data = { name, steps, enabled: 1 };
      pipeline ? await updatePipeline(pipeline.id, data) : await createPipeline(data);
      showToast(pipeline ? "Pipeline updated" : "Pipeline created");
      onSaved();
    } catch (e) {
      showToast(e.response?.data?.error || e.message, "error");
      setSaving(false);
    }
  };

  return (
    <ModalShell
      title={pipeline ? "Edit Pipeline" : "New Pipeline"}
      subtitle="Jobs run in order and can stop on first failure"
      onClose={onClose}
      maxWidth={480}
      footer={(close) => (
        <>
          <Button variant="secondary" onClick={close}>
            Cancel
          </Button>
          <Button variant="primary" onClick={save} disabled={saving} style={{ minWidth: 100 }}>
            {saving ? "Saving…" : pipeline ? "Save Changes" : "Create Pipeline"}
          </Button>
        </>
      )}
    >
      <div>
        <label className="lbl">Pipeline Name</label>
        <input
          className="inp"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Deploy Production"
        />
      </div>

      <div>
        <label className="lbl">Steps ({steps.length})</label>
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          {steps.map((step, i) => (
            <div
              key={i}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 8,
                padding: "8px 10px",
                background: "var(--elevated)",
                borderRadius: "var(--r-md)",
                border: "1px solid var(--border)",
              }}
            >
              <div
                style={{
                  width: 20,
                  height: 20,
                  borderRadius: "50%",
                  background: "var(--accent-dim)",
                  color: "var(--accent-lt)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: 10,
                  fontWeight: 700,
                  flexShrink: 0,
                }}
              >
                {i + 1}
              </div>

              <select
                className="inp"
                value={step.job_id}
                onChange={(e) => setStep(i, "job_id", +e.target.value)}
                style={{ flex: 1 }}
              >
                <option value="">Select a job…</option>
                {jobs.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.name}
                  </option>
                ))}
              </select>

              <label
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 4,
                  fontSize: 11,
                  color: "var(--t3)",
                  cursor: "pointer",
                  flexShrink: 0,
                }}
              >
                <input
                  type="checkbox"
                  checked={step.stop_on_fail !== false}
                  onChange={(e) => setStep(i, "stop_on_fail", e.target.checked)}
                  style={{ accentColor: "var(--accent)" }}
                />
                stop on fail
              </label>

              <div style={{ display: "flex", flexDirection: "column", gap: 1 }}>
                <Button
                  variant="ghost"
                  onClick={() => moveUp(i)}
                  style={{ padding: 2, opacity: i === 0 ? 0.3 : 1 }}
                  icon={
                    <svg
                      width={10}
                      height={10}
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2.5"
                    >
                      <polyline points="18,15 12,9 6,15" />
                    </svg>
                  }
                />
                <Button
                  variant="ghost"
                  onClick={() => moveDown(i)}
                  style={{ padding: 2, opacity: i === steps.length - 1 ? 0.3 : 1 }}
                  icon={
                    <svg
                      width={10}
                      height={10}
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2.5"
                    >
                      <polyline points="6,9 12,15 18,9" />
                    </svg>
                  }
                />
              </div>

              <Button
                variant="ghost"
                onClick={() => removeStep(i)}
                className="btn-danger-hover"
                icon={
                  <svg
                    width={12}
                    height={12}
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                  >
                    <path d="M18 6 6 18M6 6l12 12" />
                  </svg>
                }
              />
            </div>
          ))}

          <Button
            variant="secondary"
            onClick={addStep}
            style={{ alignSelf: "flex-start", padding: "6px 14px", fontSize: 12 }}
          >
            + Add Step
          </Button>
        </div>
      </div>
    </ModalShell>
  );
}
