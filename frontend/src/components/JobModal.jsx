import { useState, useEffect, useRef } from "react";
import { createJob, updateJob, generateCron, checkCommand, getNodes, getSshCredentials } from "../api";
import { ModalShell } from "./AppUI";
import { BLANK, METHODS } from "./jobModalConfig";
import SshCredentialModal from "./SshCredentialModal";
import { useToast } from "../context/ToastContext";
import {
  Field,
  JobTypeTab,
  TagsInput,
  EnvVarsEditor,
  SoftPanel,
  ModalHeaderBadge,
} from "./jobModalShared";

function debounce(fn, ms) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
}

export default function JobModal({ job, jobs, onClose, onSaved }) {
  const showToast = useToast();
  const [form, setForm] = useState(
    job
      ? {
          ...BLANK,
          ...job,
          depends_on: job.depends_on || "",
          ssh_password: typeof job.ssh_password === "string" ? job.ssh_password : "",
        }
      : BLANK,
  );
  const [ai, setAi] = useState({
    text: "",
    loading: false,
    hint: "",
    ok: null,
  });
  const [saving, setSaving] = useState(false);
  const [tab, setTab] = useState(job?.job_type || "shell");
  const [nodes, setNodes] = useState([]);
  const [credentials, setCredentials] = useState([]);
  const [credentialModal, setCredentialModal] = useState(false);

  useEffect(() => {
    getNodes().then(r => setNodes(r.data)).catch(console.error);
    getSshCredentials().then(r => setCredentials(r.data)).catch(console.error);
  }, []);

  // ← MUST be inside the component
  const [cmdStatus, setCmdStatus] = useState({
    blocked: false,
    reason: "",
    warnings: [],
  });
  const checkCmdRef = useRef(null);

  useEffect(() => {
    checkCmdRef.current = debounce(async (cmd) => {
      if (!cmd.trim() || cmd.length < 3) {
        setCmdStatus({ blocked: false, reason: "", warnings: [] });
        return;
      }
      try {
        const r = await checkCommand(cmd);
        setCmdStatus({
          blocked: !r.data.safe,
          reason: r.data.reason,
          warnings: r.data.warnings || [],
        });
      } catch {
        /* ignore */
      }
    }, 500);
  }, []);

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));
  const switchTab = (t) => {
    setTab(t);
    set("job_type", t);
  };

  const runAI = async () => {
    if (!ai.text.trim()) return;
    setAi((a) => ({ ...a, loading: true, hint: "", ok: null }));
    try {
      const r = await generateCron(ai.text);
      set("cron_expr", r.data.cron);
      setAi((a) => ({
        ...a,
        loading: false,
        hint: r.data.explanation,
        ok: true,
      }));
    } catch {
      setAi((a) => ({
        ...a,
        loading: false,
        hint: "AI unavailable — enter manually",
        ok: false,
      }));
    }
  };

  const save = async () => {
    if (!form.name.trim() || !form.cron_expr.trim()) {
      showToast("Name and cron expression are required", "error");
      return;
    }
    if (form.job_type === "shell" && !form.command.trim()) {
      showToast("Command required", "error");
      return;
    }
    if (form.job_type === "http" && !form.http_url.trim()) {
      showToast("URL required", "error");
      return;
    }
    if (form.job_type === "ssh" && !form.node_id && !form.ssh_host.trim()) {
      showToast("Host or Remote Node required", "error");
      return;
    }
    if (form.job_type === "ssh" && !form.node_id && !form.ssh_credential_id && !form.ssh_key_path.trim()) {
      showToast("Select a managed SSH credential or enter an SSH key path", "error");
      return;
    }
    if (form.job_type === "port" && !form.ssh_host.trim()) {
      showToast("Host required", "error");
      return;
    }
    if (cmdStatus.blocked) {
      showToast("Fix the blocked command before saving", "error");
      return;
    }
    setSaving(true);
    try {
      const p = {
        ...form,
        depends_on: form.depends_on || null,
        enabled: form.enabled ? 1 : 0,
      };
      job ? await updateJob(job.id, p) : await createJob(p);
      showToast(job ? "Job updated" : "Job created");
      onSaved();
    } catch (e) {
      showToast(e.response?.data?.error || e.message, "error");
      setSaving(false);
    }
  };

  return (
    <ModalShell
      title={job ? "Edit Job" : "New Job"}
      subtitle={job ? `ID #${job.id}` : "Schedule a command, HTTP request, SSH task, or port check"}
      onClose={onClose}
      maxWidth={560}
      footer={() => (
        <>
          <button className="btn btn-g" onClick={onClose}>
            Cancel
          </button>
          <button
            className="btn btn-p"
            onClick={save}
            disabled={saving}
            style={{ minWidth: 92 }}
          >
            {saving ? "Saving…" : job ? "Save Changes" : "Create Job"}
          </button>
        </>
      )}
    >
        <div style={{ display: "flex", flexDirection: "column", gap: 13 }}>
          <SoftPanel tone="accent" style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <ModalHeaderBadge
              title={job ? "Editing existing job" : "New execution job"}
              subtitle="Define the trigger, execution mode, retries, dependencies, and notifications in one place."
            />
          </SoftPanel>
          <Field label="Job Name">
            <input
              className="inp"
              value={form.name}
              onChange={(e) => set("name", e.target.value)}
              placeholder="Daily Backup"
            />
          </Field>

          {/* Type tabs */}
          <div>
            <label className="lbl">Job Type</label>
            <div
              style={{
                display: "flex",
                background: "var(--bg)",
                border: "1px solid var(--border)",
                borderRadius: "var(--r-md)",
                padding: 3,
                gap: 2,
              }}
            >
              <JobTypeTab active={tab === "shell"} label="🖥 Shell" onClick={() => switchTab("shell")} />
              <JobTypeTab active={tab === "http"} label="🌐 HTTP" onClick={() => switchTab("http")} />
              <JobTypeTab active={tab === "ssh"} label="🔐 SSH" onClick={() => switchTab("ssh")} />
              <JobTypeTab active={tab === "port"} label="🔌 Port" onClick={() => switchTab("port")} />
            </div>
          </div>

          {/* Shell */}
          {tab === "shell" && (
            <>
              <Field label="Command">
                <input
                  className="inp mono"
                  value={form.command}
                  onChange={(e) => {
                    set("command", e.target.value);
                    checkCmdRef.current?.(e.target.value);
                  }}
                  placeholder="/usr/bin/backup.sh"
                />
              </Field>
              <SoftPanel tone="green" style={{ fontSize: 12 }}>
                Shell jobs run in an isolated Docker sandbox with CPU, memory,
                and PID limits. Host mounts and outbound network access are disabled.
              </SoftPanel>
              {cmdStatus.blocked && (
                <SoftPanel className="a-in" tone="red" style={{ fontSize: 12.5 }}>
                  ⛔ {cmdStatus.reason}
                </SoftPanel>
              )}
              {cmdStatus.warnings.length > 0 && !cmdStatus.blocked && (
                <SoftPanel className="a-in" tone="amber" style={{ fontSize: 12.5, display: "flex", flexDirection: "column", gap: 3 }}>
                  {cmdStatus.warnings.map((w, i) => (
                    <div key={i}>⚠️ {w}</div>
                  ))}
                </SoftPanel>
              )}
            </>
          )}

          {/* HTTP */}
          {tab === "http" && (
            <>
              <Field label="URL">
                <input
                  className="inp"
                  value={form.http_url}
                  onChange={(e) => set("http_url", e.target.value)}
                  placeholder="https://api.example.com/ping"
                />
              </Field>
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "120px 1fr",
                  gap: 10,
                }}
              >
                <Field label="Method">
                  <select
                    className="inp"
                    value={form.http_method}
                    onChange={(e) => set("http_method", e.target.value)}
                  >
                    {METHODS.map((m) => (
                      <option key={m}>{m}</option>
                    ))}
                  </select>
                </Field>
                <Field label="Headers (JSON)">
                  <input
                    className="inp mono"
                    value={form.http_headers}
                    onChange={(e) => set("http_headers", e.target.value)}
                    placeholder='{"Authorization":"Bearer ..."}'
                  />
                </Field>
              </div>
              <Field label="Request Body">
                <textarea
                  className="inp mono"
                  value={form.http_body}
                  onChange={(e) => set("http_body", e.target.value)}
                  placeholder='{"key": "value"}'
                  style={{ height: 72, resize: "vertical", lineHeight: 1.5 }}
                />
              </Field>
            </>
          )}

          {/* SSH */}
          {tab === "ssh" && (
            <>
              <Field label="Target Node">
                <select className="inp" value={form.node_id || ""} onChange={e => set("node_id", e.target.value ? Number(e.target.value) : "")}>
                   <option value="">Custom Manual Credentials...</option>
                   {nodes.map(n => <option key={n.id} value={n.id}>{n.name} ({n.username}@{n.host})</option>)}
                </select>
              </Field>

              {!form.node_id && (
                <>
                  <SoftPanel tone="amber" style={{ fontSize: 12 }}>
                    SSH jobs are key-only. Password-based remote SSH is no longer supported. Use a saved Remote Node or provide an SSH key path.
                  </SoftPanel>
                  <div
                    style={{
                      display: "grid",
                      gridTemplateColumns: "1fr 80px",
                      gap: 10,
                    }}
                  >
                    <Field label="Host">
                      <input
                        className="inp mono"
                        value={form.ssh_host}
                        onChange={(e) => set("ssh_host", e.target.value)}
                        placeholder="192.168.1.10"
                      />
                    </Field>
                    <Field label="Port">
                      <input
                        className="inp mono"
                        type="number"
                        value={form.ssh_port}
                        onChange={(e) => set("ssh_port", +e.target.value)}
                      />
                    </Field>
                  </div>
                  <Field label="Username">
                    <input
                      className="inp mono"
                      value={form.ssh_user}
                      onChange={(e) => set("ssh_user", e.target.value)}
                      placeholder="ubuntu"
                    />
                  </Field>
                  <Field label="Managed SSH Credential">
                    <div style={{ display: "flex", gap: 8 }}>
                      <select
                        className="inp"
                        value={form.ssh_credential_id || ""}
                        onChange={(e) => set("ssh_credential_id", e.target.value ? Number(e.target.value) : "")}
                        style={{ flex: 1 }}
                      >
                        <option value="">Select a credential…</option>
                        {credentials.map((credential) => (
                          <option key={credential.id} value={credential.id}>
                            {credential.name} ({credential.fingerprint})
                          </option>
                        ))}
                      </select>
                      <button type="button" className="btn btn-g" onClick={() => setCredentialModal(true)}>
                        New
                      </button>
                    </div>
                  </Field>
                  <Field label="SSH Key Path">
                    <input
                      className="inp mono"
                      value={form.ssh_key_path}
                      onChange={(e) => set("ssh_key_path", e.target.value)}
                      placeholder="/home/jeet/.ssh/id_rsa"
                    />
                  </Field>
                  <SoftPanel tone="green" style={{ fontSize: 12 }}>
                    Managed SSH credentials are preferred. Legacy key-path execution remains available for existing self-hosted setups.
                  </SoftPanel>
                </>
              )}

              <Field label="Command">
                <input
                  className="inp mono"
                  value={form.command}
                  onChange={(e) => set("command", e.target.value)}
                  placeholder="uptime && df -h"
                />
              </Field>
            </>
          )}

          {/* Port */}
          {tab === "port" && (
            <>
              <Field label="Host / IP">
                <input
                  className="inp mono"
                  value={form.ssh_host}
                  onChange={(e) => set("ssh_host", e.target.value)}
                  placeholder="192.168.1.1 or example.com"
                />
              </Field>
              <Field label="Port">
                <input
                  className="inp mono"
                  type="number"
                  value={form.ssh_port}
                  onChange={(e) => set("ssh_port", +e.target.value)}
                  placeholder="80"
                />
              </Field>
              <SoftPanel tone="green" style={{ fontSize: 12 }}>
                Checks if TCP port is open. Succeeds if port responds, fails if
                closed.
              </SoftPanel>
            </>
          )}

          {/* AI Cron */}
          <SoftPanel tone="accent" style={{ padding: 11 }}>
            <p
              style={{
                fontSize: 10.5,
                fontWeight: 600,
                color: "var(--accent-lt)",
                textTransform: "uppercase",
                letterSpacing: ".07em",
                marginBottom: 8,
              }}
            >
              ✦ AI Cron Generator
            </p>
            <div
              style={{ display: "flex", gap: 6, marginBottom: ai.hint ? 8 : 0 }}
            >
              <input
                className="inp"
                value={ai.text}
                onChange={(e) => setAi((a) => ({ ...a, text: e.target.value }))}
                onKeyDown={(e) => e.key === "Enter" && runAI()}
                placeholder='"every day at midnight"'
                style={{ flex: 1 }}
              />
              <button
                className="btn btn-p"
                onClick={runAI}
                disabled={ai.loading}
                style={{ padding: "7px 12px", minWidth: 72 }}
              >
                {ai.loading ? (
                  <svg
                    width={12}
                    height={12}
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="#fff"
                    strokeWidth="2.5"
                    style={{ animation: "spin .7s linear infinite" }}
                  >
                    <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83" />
                  </svg>
                ) : (
                  "Generate"
                )}
              </button>
            </div>
            {ai.hint && (
              <p
                className="a-in"
                style={{
                  fontSize: 11.5,
                  fontFamily: "'JetBrains Mono',monospace",
                  color: ai.ok ? "var(--green)" : "var(--red)",
                  paddingLeft: 2,
                }}
              >
                {ai.ok ? "✓ " : "✗ "}
                {ai.hint}
              </p>
            )}
          </SoftPanel>

          <Field label="Cron Expression">
            <input
              className="inp mono"
              value={form.cron_expr}
              onChange={(e) => set("cron_expr", e.target.value)}
              placeholder="0 9 * * 1-5"
            />
          </Field>

          <Field label="Tags">
            <TagsInput
              value={form.tags || "[]"}
              onChange={(v) => set("tags", v)}
            />
          </Field>

          <div
            style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}
          >
            <Field label="Retry Count">
              <input
                className="inp"
                type="number"
                min="0"
                value={form.retry_count}
                onChange={(e) => set("retry_count", +e.target.value)}
              />
            </Field>
            <Field label="Retry Delay (s)">
              <input
                className="inp"
                type="number"
                min="0"
                value={form.retry_delay}
                onChange={(e) => set("retry_delay", +e.target.value)}
              />
            </Field>
          </div>

          <Field label="Timeout (s, 0 = none)">
            <input
              className="inp"
              type="number"
              min="0"
              value={form.timeout_seconds}
              onChange={(e) => set("timeout_seconds", +e.target.value)}
            />
          </Field>

          <Field label="Depends On">
            <select
              className="inp"
              value={form.depends_on || ""}
              onChange={(e) => set("depends_on", e.target.value)}
            >
              <option value="">None</option>
              {jobs
                .filter((j) => j.id !== job?.id)
                .map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.name}
                  </option>
                ))}
            </select>
          </Field>

          <Field label="Environment Variables">
            <EnvVarsEditor
              value={form.env_vars || "{}"}
              onChange={(v) => set("env_vars", v)}
            />
          </Field>

          {/* Notifications */}
          <div>
            <label className="lbl">Notifications</label>
            <div
              style={{
                background: "var(--elevated)",
                borderRadius: "var(--r-md)",
                overflow: "hidden",
                border: "1px solid var(--border)",
              }}
            >
              {[
                {
                  k: "notify_on_fail",
                  label: "Notify on failure",
                  sub: "Alert when this job fails",
                },
                {
                  k: "notify_on_recover",
                  label: "Notify on recovery",
                  sub: "Alert when job recovers",
                },
              ].map(({ k, label, sub }, i) => (
                <div
                  key={k}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    padding: "10px 12px",
                    borderTop: i > 0 ? "1px solid var(--border)" : "none",
                  }}
                >
                  <div>
                    <p
                      style={{
                        fontSize: 13,
                        fontWeight: 500,
                        color: "var(--t1)",
                        marginBottom: 1,
                      }}
                    >
                      {label}
                    </p>
                    <p style={{ fontSize: 11.5, color: "var(--t3)" }}>{sub}</p>
                  </div>
                  <div
                    className={`tog ${form[k] ? "on" : ""}`}
                    onClick={() => set(k, form[k] ? 0 : 1)}
                  />
                </div>
              ))}
            </div>
          </div>

          {/* Enabled */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              background: "var(--elevated)",
              borderRadius: "var(--r-md)",
              padding: "10px 12px",
              border: "1px solid var(--border)",
            }}
          >
            <div>
              <p
                style={{
                  fontSize: 13,
                  fontWeight: 500,
                  color: "var(--t1)",
                  marginBottom: 1,
                }}
              >
                {form.enabled ? "Enabled" : "Disabled"}
              </p>
              <p style={{ fontSize: 11.5, color: "var(--t3)" }}>
                {form.enabled
                  ? "Will run on schedule"
                  : "Paused — will not run"}
              </p>
            </div>
            <div
              className={`tog ${form.enabled ? "on" : ""}`}
              onClick={() => set("enabled", form.enabled ? 0 : 1)}
            />
          </div>
        </div>
        {credentialModal && (
          <SshCredentialModal
            onClose={() => setCredentialModal(false)}
            onSaved={(credential) => {
              setCredentials((current) => [credential, ...current]);
              set("ssh_credential_id", credential.id);
            }}
          />
        )}
    </ModalShell>
  );
}
