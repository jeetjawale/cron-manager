import { useState, useEffect, useCallback } from "react";
import { createJob, updateJob, generateCron, checkCommand } from "../api";

function debounce(fn, ms) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
}

const BLANK = {
  name: "",
  command: "",
  job_type: "shell",
  http_url: "",
  http_method: "GET",
  http_headers: "{}",
  http_body: "",
  ssh_host: "",
  ssh_port: 22,
  ssh_user: "",
  ssh_password: "",
  ssh_key_path: "",
  cron_expr: "",
  enabled: 1,
  depends_on: "",
  retry_count: 0,
  retry_delay: 60,
  timeout_seconds: 0,
  env_vars: "{}",
  notify_on_fail: 0,
  notify_on_recover: 0,
  tags: "[]",
};

const Field = ({ label, children }) => (
  <div>
    <label className="lbl">{label}</label>
    {children}
  </div>
);

const METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"];

function TagsInput({ value, onChange }) {
  const [input, setInput] = useState("");
  const tags = (() => {
    try {
      return JSON.parse(value || "[]");
    } catch {
      return [];
    }
  })();
  const add = () => {
    const t = input.trim().toLowerCase().replace(/\s+/g, "-");
    if (!t || tags.includes(t)) {
      setInput("");
      return;
    }
    onChange(JSON.stringify([...tags, t]));
    setInput("");
  };
  const remove = (t) => onChange(JSON.stringify(tags.filter((x) => x !== t)));
  return (
    <div>
      <div
        style={{ display: "flex", flexWrap: "wrap", gap: 5, marginBottom: 6 }}
      >
        {tags.map((t) => (
          <span
            key={t}
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 4,
              padding: "2px 8px",
              borderRadius: 10,
              fontSize: 12,
              background: "var(--elevated)",
              color: "var(--t2)",
              border: "1px solid var(--border)",
            }}
          >
            #{t}
            <button
              onClick={() => remove(t)}
              style={{
                background: "none",
                border: "none",
                cursor: "pointer",
                color: "var(--t3)",
                padding: 0,
                lineHeight: 1,
                fontSize: 12,
              }}
            >
              ✕
            </button>
          </span>
        ))}
      </div>
      <div style={{ display: "flex", gap: 6 }}>
        <input
          className="inp"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && add()}
          placeholder="add tag, press Enter"
          style={{ flex: 1 }}
        />
        <button
          className="btn btn-g"
          onClick={add}
          style={{ padding: "7px 12px", fontSize: 12 }}
        >
          Add
        </button>
      </div>
    </div>
  );
}

function EnvVarsEditor({ value, onChange }) {
  const [pairs, setPairs] = useState(() => {
    try {
      const obj = JSON.parse(value || "{}");
      return Object.entries(obj).map(([k, v]) => ({ k, v }));
    } catch {
      return [];
    }
  });
  const update = (newPairs) => {
    setPairs(newPairs);
    const obj = {};
    newPairs.forEach(({ k, v }) => {
      if (k.trim()) obj[k.trim()] = v;
    });
    onChange(JSON.stringify(obj));
  };
  const add = () => update([...pairs, { k: "", v: "" }]);
  const remove = (i) => update(pairs.filter((_, j) => j !== i));
  const change = (i, f, v) =>
    update(pairs.map((p, j) => (j === i ? { ...p, [f]: v } : p)));
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
      {pairs.map(({ k, v }, i) => (
        <div key={i} style={{ display: "flex", gap: 5, alignItems: "center" }}>
          <input
            className="inp mono"
            value={k}
            placeholder="KEY"
            onChange={(e) => change(i, "k", e.target.value)}
            style={{ flex: 1 }}
          />
          <input
            className="inp mono"
            value={v}
            placeholder="value"
            onChange={(e) => change(i, "v", e.target.value)}
            style={{ flex: 2 }}
          />
          <button
            className="btn-ico"
            onClick={() => remove(i)}
            style={{ flexShrink: 0 }}
            onMouseOver={(e) => (e.currentTarget.style.color = "var(--red)")}
            onMouseOut={(e) => (e.currentTarget.style.color = "var(--t3)")}
          >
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
          </button>
        </div>
      ))}
      <button
        className="btn btn-g"
        onClick={add}
        style={{
          alignSelf: "flex-start",
          padding: "5px 12px",
          fontSize: 12,
          marginTop: 2,
        }}
      >
        + Add Variable
      </button>
    </div>
  );
}

export default function JobModal({ job, jobs, onClose, onSaved }) {
  const [form, setForm] = useState(
    job ? { ...BLANK, ...job, depends_on: job.depends_on || "" } : BLANK,
  );
  const [ai, setAi] = useState({
    text: "",
    loading: false,
    hint: "",
    ok: null,
  });
  const [saving, setSaving] = useState(false);
  const [ready, setReady] = useState(false);
  const [tab, setTab] = useState(job?.job_type || "shell");

  // ← MUST be inside the component
  const [cmdStatus, setCmdStatus] = useState({
    blocked: false,
    reason: "",
    warnings: [],
  });

  const checkCmd = useCallback(
    debounce(async (cmd) => {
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
    }, 500),
    [],
  );

  useEffect(() => {
    requestAnimationFrame(() => setReady(true));
  }, []);

  const close = () => {
    setReady(false);
    setTimeout(onClose, 180);
  };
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
      alert("Name and cron expression are required");
      return;
    }
    if (form.job_type === "shell" && !form.command.trim()) {
      alert("Command required");
      return;
    }
    if (form.job_type === "http" && !form.http_url.trim()) {
      alert("URL required");
      return;
    }
    if (form.job_type === "ssh" && !form.ssh_host.trim()) {
      alert("Host required");
      return;
    }
    if (form.job_type === "docker" && !form.ssh_host.trim()) {
      alert("Container name required");
      return;
    }
    if (form.job_type === "port" && !form.ssh_host.trim()) {
      alert("Host required");
      return;
    }
    if (cmdStatus.blocked) {
      alert("Fix the blocked command before saving");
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
      onSaved();
    } catch (e) {
      alert(e.response?.data?.error || e.message);
      setSaving(false);
    }
  };

  const T = ({ k, label }) => (
    <button
      onClick={() => switchTab(k)}
      style={{
        flex: 1,
        padding: "7px 0",
        borderRadius: "var(--r-sm)",
        fontSize: 12.5,
        fontWeight: 500,
        cursor: "pointer",
        fontFamily: "inherit",
        border: "none",
        transition: "all .14s",
        background: tab === k ? "var(--elevated)" : "transparent",
        color: tab === k ? "var(--t1)" : "var(--t2)",
      }}
    >
      {label}
    </button>
  );

  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 100,
        background: ready ? "rgba(0,0,0,.65)" : "transparent",
        backdropFilter: ready ? "blur(4px)" : "none",
        transition: "all .18s",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 16,
      }}
      onClick={close}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className={ready ? "a-pop" : ""}
        style={{
          width: "100%",
          maxWidth: 460,
          background: "var(--surface)",
          border: "1px solid var(--border-hi)",
          borderRadius: "var(--r-xl)",
          overflow: "hidden",
          boxShadow: "0 24px 60px rgba(0,0,0,.6)",
          opacity: ready ? 1 : 0,
        }}
      >
        {/* Header */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            padding: "13px 16px 12px",
            borderBottom: "1px solid var(--border)",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 9 }}>
            <div
              style={{
                width: 27,
                height: 27,
                borderRadius: "var(--r-sm)",
                background: "var(--accent-dim)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <svg
                width={13}
                height={13}
                viewBox="0 0 24 24"
                fill="none"
                stroke="var(--accent-lt)"
                strokeWidth="2"
              >
                <circle cx="12" cy="12" r="10" />
                <polyline points="12,6 12,12 16,14" />
              </svg>
            </div>
            <div>
              <p
                style={{
                  fontWeight: 600,
                  fontSize: 13.5,
                  color: "var(--t1)",
                  lineHeight: 1.2,
                }}
              >
                {job ? "Edit Job" : "New Job"}
              </p>
              <p style={{ fontSize: 11, color: "var(--t3)" }}>
                {job
                  ? `ID #${job.id}`
                  : "Schedule a command, HTTP request or SSH job"}
              </p>
            </div>
          </div>
          <button className="btn-ico" onClick={close}>
            <svg
              width={13}
              height={13}
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d="M18 6 6 18M6 6l12 12" />
            </svg>
          </button>
        </div>

        {/* Body */}
        <div
          style={{
            padding: "14px 16px",
            display: "flex",
            flexDirection: "column",
            gap: 13,
            maxHeight: "calc(92vh - 120px)",
            overflowY: "auto",
          }}
        >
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
              <T k="shell" label="🖥 Shell" />
              <T k="http" label="🌐 HTTP" />
              <T k="ssh" label="🔐 SSH" />
              <T k="docker" label="🐳 Docker" />
              <T k="port" label="🔌 Port" />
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
                    checkCmd(e.target.value);
                  }}
                  placeholder="/usr/bin/backup.sh"
                />
              </Field>
              {cmdStatus.blocked && (
                <div
                  className="a-in"
                  style={{
                    padding: "9px 12px",
                    borderRadius: "var(--r-md)",
                    background: "var(--red-dim)",
                    borderLeft: "3px solid var(--red)",
                    fontSize: 12.5,
                    color: "var(--red)",
                  }}
                >
                  ⛔ {cmdStatus.reason}
                </div>
              )}
              {cmdStatus.warnings.length > 0 && !cmdStatus.blocked && (
                <div
                  className="a-in"
                  style={{
                    padding: "9px 12px",
                    borderRadius: "var(--r-md)",
                    background: "var(--amber-dim)",
                    borderLeft: "3px solid var(--amber)",
                    fontSize: 12.5,
                    color: "var(--amber)",
                    display: "flex",
                    flexDirection: "column",
                    gap: 3,
                  }}
                >
                  {cmdStatus.warnings.map((w, i) => (
                    <div key={i}>⚠️ {w}</div>
                  ))}
                </div>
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
              <Field label="Command">
                <input
                  className="inp mono"
                  value={form.command}
                  onChange={(e) => set("command", e.target.value)}
                  placeholder="uptime && df -h"
                />
              </Field>
              <Field label="SSH Key Path">
                <input
                  className="inp mono"
                  value={form.ssh_key_path}
                  onChange={(e) => set("ssh_key_path", e.target.value)}
                  placeholder="/home/jeet/.ssh/id_rsa"
                />
              </Field>
              <Field label="Password (if no key)">
                <input
                  className="inp"
                  type="password"
                  value={form.ssh_password}
                  onChange={(e) => set("ssh_password", e.target.value)}
                  placeholder="••••••••"
                />
              </Field>
            </>
          )}

          {/* Docker */}
          {tab === "docker" && (
            <>
              <Field label="Container Name or ID">
                <input
                  className="inp mono"
                  value={form.ssh_host}
                  onChange={(e) => set("ssh_host", e.target.value)}
                  placeholder="my-container or abc123def"
                />
              </Field>
              <Field label="Command to run inside container">
                <input
                  className="inp mono"
                  value={form.command}
                  onChange={(e) => set("command", e.target.value)}
                  placeholder="python manage.py migrate"
                />
              </Field>
              <div
                style={{
                  padding: "10px 12px",
                  borderRadius: "var(--r-md)",
                  background: "rgba(91,95,199,.07)",
                  border: "1px solid rgba(91,95,199,.2)",
                  fontSize: 12,
                  color: "var(--t2)",
                }}
              >
                Runs:{" "}
                <code
                  style={{
                    fontFamily: "'JetBrains Mono',monospace",
                    color: "var(--accent-lt)",
                  }}
                >
                  docker exec &lt;container&gt; &lt;command&gt;
                </code>
              </div>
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
              <div
                style={{
                  padding: "10px 12px",
                  borderRadius: "var(--r-md)",
                  background: "rgba(61,214,140,.07)",
                  border: "1px solid rgba(61,214,140,.2)",
                  fontSize: 12,
                  color: "var(--t2)",
                }}
              >
                Checks if TCP port is open. Succeeds if port responds, fails if
                closed.
              </div>
            </>
          )}

          {/* AI Cron */}
          <div
            style={{
              background: "rgba(91,95,199,.07)",
              border: "1px solid rgba(91,95,199,.18)",
              borderRadius: "var(--r-md)",
              padding: 11,
            }}
          >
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
          </div>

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

        {/* Footer */}
        <div
          style={{
            display: "flex",
            justifyContent: "flex-end",
            gap: 8,
            padding: "11px 16px",
            borderTop: "1px solid var(--border)",
            background: "var(--bg2)",
          }}
        >
          <button className="btn btn-g" onClick={close}>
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
        </div>
      </div>
    </div>
  );
}
