const STEP_TITLE = {
  fontSize: 19,
  fontWeight: 700,
  marginBottom: 6,
}

const STEP_TEXT = {
  color: "var(--t2)",
  fontSize: 13,
  marginBottom: 16,
  lineHeight: 1.6,
}

const STEP_ACTIONS = {
  display: "flex",
  gap: 8,
}

const STEP_LIST = {
  display: "flex",
  flexDirection: "column",
  gap: 8,
  marginBottom: 20,
}

export function StepDot({ n, label, active, done }) {
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 4,
      }}
    >
      <div
        style={{
          width: 30,
          height: 30,
          borderRadius: "50%",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontSize: 12,
          fontWeight: 700,
          transition: "all .3s",
          background: done
            ? "var(--green)"
            : active
              ? "var(--accent)"
              : "var(--elevated)",
          color: done || active ? "#fff" : "var(--t3)",
          border: `2px solid ${done ? "var(--green)" : active ? "var(--accent)" : "var(--border)"}`,
        }}
      >
        {done ? "✓" : n}
      </div>
      <span
        style={{
          fontSize: 10.5,
          fontWeight: active ? 600 : 400,
          color: active ? "var(--t1)" : done ? "var(--t2)" : "var(--t3)",
          whiteSpace: "nowrap",
        }}
      >
        {label}
      </span>
    </div>
  );
}

export function StepLine({ done }) {
  return (
    <div
      style={{
        flex: 1,
        height: 2,
        marginBottom: 16,
        transition: "background .3s",
        background: done ? "var(--green)" : "var(--border)",
      }}
    />
  );
}

export function WelcomeStep({ role, content, user, onNext }) {
  return (
    <div className="a-up">
      <div style={{ textAlign: "center", marginBottom: 24 }}>
        <div style={{ fontSize: 52, marginBottom: 12 }}>
          {role === "admin" ? "⏱" : role === "manager" ? "🎛" : "👋"}
        </div>
        <h2
          style={{
            fontSize: 22,
            fontWeight: 700,
            letterSpacing: "-.4px",
            marginBottom: 8,
          }}
        >
          {content.title}
        </h2>
        <p style={{ color: "var(--t2)", fontSize: 13.5, lineHeight: 1.7 }}>
          Hey <strong style={{ color: content.color }}>{user}</strong>!{" "}
          {content.subtitle}
        </p>
      </div>

      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: 8,
          marginBottom: 24,
        }}
      >
        {content.features.map(({ icon, title, desc }) => (
          <div
            key={title}
            style={{
              display: "flex",
              gap: 12,
              padding: "11px 14px",
              background: "var(--elevated)",
              borderRadius: "var(--r-md)",
              border: "1px solid var(--border)",
            }}
          >
            <span style={{ fontSize: 18, flexShrink: 0, lineHeight: 1.4 }}>
              {icon}
            </span>
            <div>
              <p style={{ fontWeight: 600, fontSize: 13, marginBottom: 2 }}>
                {title}
              </p>
              <p style={{ fontSize: 12, color: "var(--t3)", lineHeight: 1.5 }}>
                {desc}
              </p>
            </div>
          </div>
        ))}
      </div>

      <button
        className="btn btn-p"
        onClick={onNext}
        style={{
          width: "100%",
          justifyContent: "center",
          padding: "10px",
          fontSize: 14,
        }}
      >
        Let's go →
      </button>
    </div>
  );
}

export function SampleJobsStep({ onBack, onNext }) {
  return (
    <div className="a-up">
      <h2 style={STEP_TITLE}>Sample Jobs</h2>
      <p style={STEP_TEXT}>
        We've added 1 starter job —{" "}
        <strong style={{ color: "var(--amber)" }}>disabled</strong>. Enable what
        it from the Jobs page or replace it with your own schedule.
      </p>
      <div style={{ ...STEP_LIST, gap: 6 }}>
        {[
          {
            name: "Hello World",
            cron: "* * * * *",
            type: "shell",
            color: "var(--t2)",
          },
        ].map(({ name, cron, type, color }) => (
          <div
            key={name}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 10,
              padding: "9px 13px",
              background: "var(--elevated)",
              borderRadius: "var(--r-md)",
              border: "1px solid var(--border)",
            }}
          >
            <div
              style={{
                width: 6,
                height: 6,
                borderRadius: "50%",
                background: "var(--border-hi)",
                flexShrink: 0,
              }}
            />
            <span style={{ flex: 1, fontWeight: 500, fontSize: 13 }}>
              {name}
            </span>
            <span
              style={{
                fontSize: 10.5,
                fontFamily: "'JetBrains Mono',monospace",
                color: "var(--accent-lt)",
                background: "var(--accent-dim)",
                padding: "2px 6px",
                borderRadius: 4,
              }}
            >
              {cron}
            </span>
            <span
              style={{
                fontSize: 10.5,
                padding: "2px 6px",
                borderRadius: 4,
                background: "var(--elevated)",
                color,
                border: "1px solid var(--border)",
              }}
            >
              {type}
            </span>
          </div>
        ))}
      </div>
      <div style={STEP_ACTIONS}>
        <button
          className="btn btn-g"
          onClick={onBack}
          style={{ flex: 1, justifyContent: "center" }}
        >
          ← Back
        </button>
        <button
          className="btn btn-p"
          onClick={onNext}
          style={{ flex: 2, justifyContent: "center" }}
        >
          Next →
        </button>
      </div>
    </div>
  );
}

export function ConfigStep({ content, onBack, onNext }) {
  return (
    <div className="a-up">
      <h2 style={STEP_TITLE}>.env Configuration</h2>
      <p style={STEP_TEXT}>
        Make sure these are set in your{" "}
        <code
          style={{
            fontFamily: "'JetBrains Mono',monospace",
            background: "var(--elevated)",
            padding: "1px 5px",
            borderRadius: 4,
            color: "var(--accent-lt)",
          }}
        >
          .env
        </code>{" "}
        file.
      </p>
      <div style={{ ...STEP_LIST, gap: 6 }}>
        {content.config?.map(({ key, required, desc }) => (
          <div
            key={key}
            style={{
              display: "flex",
              gap: 12,
              padding: "10px 13px",
              background: "var(--elevated)",
              borderRadius: "var(--r-md)",
              border: `1px solid ${required ? "rgba(240,107,107,.2)" : "var(--border)"}`,
            }}
          >
            <div style={{ flex: 1, minWidth: 0 }}>
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 6,
                  marginBottom: 2,
                }}
              >
                <code
                  style={{
                    fontFamily: "'JetBrains Mono',monospace",
                    fontSize: 12,
                    color: "var(--accent-lt)",
                  }}
                >
                  {key}
                </code>
                {required && (
                  <span
                    style={{
                      fontSize: 10,
                      padding: "1px 5px",
                      borderRadius: 3,
                      background: "var(--red-dim)",
                      color: "var(--red)",
                      fontWeight: 600,
                    }}
                  >
                    required
                  </span>
                )}
              </div>
              <p style={{ fontSize: 12, color: "var(--t3)" }}>{desc}</p>
            </div>
          </div>
        ))}
      </div>
      <div style={STEP_ACTIONS}>
        <button
          className="btn btn-g"
          onClick={onBack}
          style={{ flex: 1, justifyContent: "center" }}
        >
          ← Back
        </button>
        <button
          className="btn btn-p"
          onClick={onNext}
          style={{ flex: 2, justifyContent: "center" }}
        >
          Next →
        </button>
      </div>
    </div>
  );
}

export function TestStep({
  testing,
  tested,
  testResult,
  onRunTest,
  onBack,
  onNext,
}) {
  return (
    <div className="a-up">
      <h2 style={STEP_TITLE}>Test Your Setup</h2>
      <p style={STEP_TEXT}>
        Run a quick test to make sure everything works end-to-end.
      </p>
      <div
        style={{
          background: "var(--elevated)",
          borderRadius: "var(--r-lg)",
          padding: "16px",
          marginBottom: 16,
          border: "1px solid var(--border)",
        }}
      >
        <p
          style={{
            fontSize: 11,
            fontWeight: 600,
            color: "var(--t2)",
            textTransform: "uppercase",
            letterSpacing: ".06em",
            marginBottom: 8,
          }}
        >
          Test command
        </p>
        <pre
          style={{
            fontFamily: "'JetBrains Mono',monospace",
            fontSize: 12,
            color: "var(--accent-lt)",
            marginBottom: 14,
            lineHeight: 1.6,
          }}
        >
          echo "✓ CronManager is working! $(date)"
        </pre>
        {!tested ? (
          <button
            className="btn btn-p"
            onClick={onRunTest}
            disabled={testing}
            style={{ width: "100%", justifyContent: "center", padding: "9px" }}
          >
            {testing ? (
              <>
                <svg
                  width={13}
                  height={13}
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="#fff"
                  strokeWidth="2.5"
                  style={{
                    animation: "spin .7s linear infinite",
                    marginRight: 6,
                  }}
                >
                  <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83" />
                </svg>
                Running…
              </>
            ) : (
              "▶  Run Test Job"
            )}
          </button>
        ) : (
          <div
            className="a-in"
            style={{
              padding: "12px",
              borderRadius: "var(--r-md)",
              background: testResult?.ok
                ? "var(--green-dim)"
                : "var(--red-dim)",
              border: `1px solid ${testResult?.ok ? "rgba(61,214,140,.3)" : "rgba(240,107,107,.3)"}`,
            }}
          >
            <p
              style={{
                fontWeight: 600,
                fontSize: 13,
                marginBottom: 6,
                color: testResult?.ok ? "var(--green)" : "var(--red)",
              }}
            >
              {testResult?.ok
                ? "✓ Test passed!"
                : "✗ Test failed — check backend logs"}
            </p>
            <pre
              style={{
                fontFamily: "'JetBrains Mono',monospace",
                fontSize: 11.5,
                color: testResult?.ok ? "var(--green)" : "var(--red)",
                whiteSpace: "pre-wrap",
                margin: 0,
              }}
            >
              {testResult?.output}
            </pre>
          </div>
        )}
      </div>
      <div style={STEP_ACTIONS}>
        <button
          className="btn btn-g"
          onClick={onBack}
          style={{ flex: 1, justifyContent: "center" }}
        >
          ← Back
        </button>
        <button
          className="btn btn-p"
          onClick={onNext}
          disabled={!tested}
          style={{
            flex: 2,
            justifyContent: "center",
            opacity: tested ? 1 : 0.5,
          }}
        >
          {tested ? "Finish Setup →" : "Run test first"}
        </button>
      </div>
    </div>
  );
}

export function AccessStep({ role, content, onBack, onNext }) {
  return (
    <div className="a-up">
      <h2 style={STEP_TITLE}>Your Access</h2>
      <p style={STEP_TEXT}>
        Here's what you can do as a{" "}
        <strong style={{ color: content.color }}>{role}</strong>.
      </p>
      <div style={STEP_LIST}>
        {[
          { label: "Create & manage jobs", ok: true },
          { label: "View and run all team jobs", ok: role === "manager" },
          { label: "Access analytics dashboard", ok: role === "manager" },
          { label: "Manage users and roles", ok: false },
          { label: "Export and import backup", ok: false },
        ].map(({ label, ok }) => (
          <div
            key={label}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 10,
              padding: "9px 13px",
              background: "var(--elevated)",
              borderRadius: "var(--r-md)",
              border: "1px solid var(--border)",
              opacity: ok ? 1 : 0.5,
            }}
          >
            <svg
              width={14}
              height={14}
              viewBox="0 0 24 24"
              fill="none"
              stroke={ok ? "var(--green)" : "var(--t3)"}
              strokeWidth="2.5"
            >
              {ok ? (
                <polyline points="20,6 9,17 4,12" />
              ) : (
                <path d="M18 6 6 18M6 6l12 12" />
              )}
            </svg>
            <span
              style={{ fontSize: 13, color: ok ? "var(--t1)" : "var(--t3)" }}
            >
              {label}
            </span>
          </div>
        ))}
      </div>
      <div style={STEP_ACTIONS}>
        <button
          className="btn btn-g"
          onClick={onBack}
          style={{ flex: 1, justifyContent: "center" }}
        >
          ← Back
        </button>
        <button
          className="btn btn-p"
          onClick={onNext}
          style={{ flex: 2, justifyContent: "center" }}
        >
          Next →
        </button>
      </div>
    </div>
  );
}

export function DoneStep({ role, finishing, onFinish, onQuickNavigate }) {
  return (
    <div className="a-up" style={{ textAlign: "center" }}>
      <div style={{ fontSize: 52, marginBottom: 12 }}>🎉</div>
      <h2
        style={{
          fontSize: 22,
          fontWeight: 700,
          marginBottom: 8,
          letterSpacing: "-.4px",
        }}
      >
        You're all set!
      </h2>
      <p
        style={{
          color: "var(--t2)",
          marginBottom: 24,
          lineHeight: 1.7,
          fontSize: 13.5,
        }}
      >
        {role === "admin"
          ? "CronManager is ready. Head to Jobs to enable the starter job or create your own."
          : role === "manager"
            ? "You can see and manage all jobs. Head to Jobs to get started."
            : "Head to Jobs to create your first scheduled job."}
      </p>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "1fr 1fr",
          gap: 8,
          marginBottom: 24,
        }}
      >
        {[
          { label: "📋 Jobs", path: "/jobs" },
          { label: "📊 Dashboard", path: "/" },
          { label: "🔗 Pipelines", path: "/pipelines" },
          { label: "📅 Timeline", path: "/timeline" },
        ].map(({ label, path }) => (
          <button
            key={path}
            className="btn btn-g"
            onClick={() => onQuickNavigate(path)}
            style={{ justifyContent: "center", fontSize: 13 }}
          >
            {label}
          </button>
        ))}
      </div>

      <button
        className="btn btn-p"
        onClick={onFinish}
        disabled={finishing}
        style={{
          width: "100%",
          justifyContent: "center",
          padding: "11px",
          fontSize: 14,
        }}
      >
        {finishing ? "Saving…" : "Go to Jobs →"}
      </button>
    </div>
  );
}
