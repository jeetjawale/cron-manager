import { useState } from "react";
import { useAuth } from "../context/AuthContext";
import { useNavigate } from "react-router-dom";
import { createJob, runJobNow, deleteJob, completeOnboarding } from "../api";

// ── Role-specific content ─────────────────────────────
const ROLE_CONTENT = {
  admin: {
    title: "Welcome, Admin!",
    subtitle: "You have full access to CronManager. Let's get you set up.",
    color: "var(--accent)",
    steps: ["Welcome", "Sample Jobs", "Configuration", "Test", "Done"],
    features: [
      {
        icon: "🌱",
        title: "6 sample jobs loaded",
        desc: "Disabled by default — enable what you need",
      },
      {
        icon: "👥",
        title: "Full user management",
        desc: "Invite team members, set roles from the Users page",
      },
      {
        icon: "🔐",
        title: "Admin invite code",
        desc: "Set ADMIN_CODE in .env to grant admin access on register",
      },
      {
        icon: "🔒",
        title: "Security active",
        desc: "Rate limiting, command sanitization, JWT auth enabled",
      },
      {
        icon: "📊",
        title: "Analytics dashboard",
        desc: "Track job success rates, run history and failures",
      },
      {
        icon: "🔗",
        title: "Pipelines & webhooks",
        desc: "Chain jobs together or trigger from external services",
      },
    ],
    config: [
      {
        key: "JWT_SECRET_KEY",
        required: true,
        desc: "Min 32 chars — change from default",
      },
      {
        key: "ADMIN_CODE",
        required: false,
        desc: "Secret code to grant admin on register",
      },
      {
        key: "ANTHROPIC_API_KEY",
        required: false,
        desc: "For AI cron expression generator",
      },
      {
        key: "TELEGRAM_BOT_TOKEN",
        required: false,
        desc: "Telegram notifications on job failure",
      },
      { key: "SMTP_HOST", required: false, desc: "Email notifications" },
    ],
  },
  manager: {
    title: "Welcome, Manager!",
    subtitle: "You can view and manage all jobs across the team.",
    color: "var(--amber)",
    steps: ["Welcome", "Your Access", "Done"],
    features: [
      {
        icon: "👁",
        title: "See all jobs",
        desc: "You can view, edit and run every job in the system",
      },
      {
        icon: "➕",
        title: "Create jobs",
        desc: "Create shell, HTTP, SSH, and port monitor jobs",
      },
      {
        icon: "🔗",
        title: "Pipelines",
        desc: "Chain jobs together and run them in sequence",
      },
      {
        icon: "🔔",
        title: "Webhooks",
        desc: "Generate webhook URLs to trigger jobs externally",
      },
      {
        icon: "📊",
        title: "Analytics",
        desc: "View dashboard stats and job success rates",
      },
      {
        icon: "❌",
        title: "No user management",
        desc: "Contact an admin to invite or manage team members",
      },
    ],
  },
  user: {
    title: "Welcome!",
    subtitle: "You're all set to start scheduling jobs.",
    color: "var(--green)",
    steps: ["Welcome", "Your Access", "Done"],
    features: [
      {
        icon: "➕",
        title: "Create your own jobs",
        desc: "Shell commands, HTTP requests, SSH, Port monitoring",
      },
      {
        icon: "⏱",
        title: "Flexible scheduling",
        desc: "Use cron expressions or the AI generator to set schedules",
      },
      {
        icon: "🔔",
        title: "Notifications",
        desc: "Get Telegram or email alerts when your jobs fail",
      },
      {
        icon: "🔗",
        title: "Pipelines",
        desc: "Chain your jobs together to run in sequence",
      },
      {
        icon: "🔒",
        title: "Your jobs only",
        desc: "You can only see and manage jobs you create",
      },
      {
        icon: "👤",
        title: "Need more access?",
        desc: "Ask an admin to promote you to Manager role",
      },
    ],
  },
};

const StepDot = ({ n, label, active, done }) => (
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

const StepLine = ({ done }) => (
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

export default function OnboardingPage() {
  const { user, role, markOnboarded } = useAuth();
  const navigate = useNavigate();
  const content = ROLE_CONTENT[role] || ROLE_CONTENT.user;

  const [step, setStep] = useState(0);
  const [testing, setTesting] = useState(false);
  const [tested, setTested] = useState(false);
  const [testResult, setTestResult] = useState(null);
  const [finishing, setFinishing] = useState(false);

  const next = () => setStep((s) => s + 1);
  const back = () => setStep((s) => s - 1);

  const finish = async () => {
    setFinishing(true);
    try {
      await completeOnboarding();
      markOnboarded();
      navigate("/jobs");
    } catch {
      // Even if API fails, mark locally and proceed
      markOnboarded();
      navigate("/jobs");
    }
  };

  const runTest = async () => {
    setTesting(true);
    let jobId = null;
    try {
      const r = await createJob({
        name: "Onboarding Test",
        command: 'echo "✓ CronManager is working! $(date)"',
        job_type: "shell",
        cron_expr: "* * * * *",
        enabled: 0,
        tags: '["example"]',
        env_vars: "{}",
        retry_count: 0,
        retry_delay: 60,
        timeout_seconds: 10,
        notify_on_fail: 0,
        notify_on_recover: 0,
      });
      jobId = r.data.id;
      const run = await runJobNow(jobId, { wait: 1 });
      setTestResult({
        ok: run.data.exit_code === 0,
        output: run.data.stdout || run.data.stderr || "(no output)",
      });
      setTested(true);
    } catch (e) {
      setTestResult({
        ok: false,
        output: e.response?.data?.error || e.message,
      });
      setTested(true);
    } finally {
      // Always clean up the ephemeral test job so it doesn't litter the jobs list
      if (jobId) {
        try {
          await deleteJob(jobId);
        } catch {
          /* best-effort */
        }
      }
    }
    setTesting(false);
  };

  // ── Step content per role ──────────────────────────

  // Shared: welcome step
  const WelcomeStep = () => (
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
        onClick={next}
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

  // Admin only: sample jobs step
  const SampleJobsStep = () => (
    <div className="a-up">
      <h2 style={{ fontSize: 19, fontWeight: 700, marginBottom: 6 }}>
        Sample Jobs
      </h2>
      <p
        style={{
          color: "var(--t2)",
          fontSize: 13,
          marginBottom: 16,
          lineHeight: 1.6,
        }}
      >
        We've added 6 example jobs — all{" "}
        <strong style={{ color: "var(--amber)" }}>disabled</strong>. Enable what
        you need from the Jobs page.
      </p>
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: 6,
          marginBottom: 20,
        }}
      >
        {[
          {
            name: "System Health Check",
            cron: "*/5 * * * *",
            type: "shell",
            color: "var(--t2)",
          },
          {
            name: "Ping Google DNS",
            cron: "*/5 * * * *",
            type: "port",
            color: "var(--green)",
          },
          {
            name: "Check Website",
            cron: "*/10 * * * *",
            type: "http",
            color: "var(--accent-lt)",
          },
          {
            name: "Clean Temp Files",
            cron: "0 2 * * *",
            type: "shell",
            color: "var(--t2)",
          },
          {
            name: "Disk Usage Report",
            cron: "0 8 * * 1",
            type: "shell",
            color: "var(--t2)",
          },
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
      <div style={{ display: "flex", gap: 8 }}>
        <button
          className="btn btn-g"
          onClick={back}
          style={{ flex: 1, justifyContent: "center" }}
        >
          ← Back
        </button>
        <button
          className="btn btn-p"
          onClick={next}
          style={{ flex: 2, justifyContent: "center" }}
        >
          Next →
        </button>
      </div>
    </div>
  );

  // Admin only: config step
  const ConfigStep = () => (
    <div className="a-up">
      <h2 style={{ fontSize: 19, fontWeight: 700, marginBottom: 6 }}>
        .env Configuration
      </h2>
      <p
        style={{
          color: "var(--t2)",
          fontSize: 13,
          marginBottom: 16,
          lineHeight: 1.6,
        }}
      >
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
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: 6,
          marginBottom: 20,
        }}
      >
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
      <div style={{ display: "flex", gap: 8 }}>
        <button
          className="btn btn-g"
          onClick={back}
          style={{ flex: 1, justifyContent: "center" }}
        >
          ← Back
        </button>
        <button
          className="btn btn-p"
          onClick={next}
          style={{ flex: 2, justifyContent: "center" }}
        >
          Next →
        </button>
      </div>
    </div>
  );

  // Admin only: test step
  const TestStep = () => (
    <div className="a-up">
      <h2 style={{ fontSize: 19, fontWeight: 700, marginBottom: 6 }}>
        Test Your Setup
      </h2>
      <p
        style={{
          color: "var(--t2)",
          fontSize: 13,
          marginBottom: 16,
          lineHeight: 1.6,
        }}
      >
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
            onClick={runTest}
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
      <div style={{ display: "flex", gap: 8 }}>
        <button
          className="btn btn-g"
          onClick={back}
          style={{ flex: 1, justifyContent: "center" }}
        >
          ← Back
        </button>
        <button
          className="btn btn-p"
          onClick={next}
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

  // Shared: access summary for manager/user
  const AccessStep = () => (
    <div className="a-up">
      <h2 style={{ fontSize: 19, fontWeight: 700, marginBottom: 6 }}>
        Your Access
      </h2>
      <p
        style={{
          color: "var(--t2)",
          fontSize: 13,
          marginBottom: 16,
          lineHeight: 1.6,
        }}
      >
        Here's what you can do as a{" "}
        <strong style={{ color: content.color }}>{role}</strong>.
      </p>
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: 8,
          marginBottom: 20,
        }}
      >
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
      <div style={{ display: "flex", gap: 8 }}>
        <button
          className="btn btn-g"
          onClick={back}
          style={{ flex: 1, justifyContent: "center" }}
        >
          ← Back
        </button>
        <button
          className="btn btn-p"
          onClick={next}
          style={{ flex: 2, justifyContent: "center" }}
        >
          Next →
        </button>
      </div>
    </div>
  );

  // Shared: done step
  const DoneStep = () => (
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
          ? "CronManager is ready. Head to Jobs to enable sample jobs or create your own."
          : role === "manager"
            ? "You can see and manage all jobs. Head to Jobs to get started."
            : "Head to Jobs to create your first scheduled job."}
      </p>

      {/* Quick nav */}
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
            onClick={async () => {
              await finish();
              navigate(path);
            }}
            style={{ justifyContent: "center", fontSize: 13 }}
          >
            {label}
          </button>
        ))}
      </div>

      <button
        className="btn btn-p"
        onClick={finish}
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

  // ── Step map per role ──────────────────────────────
  const STEPS = {
    admin: [
      <WelcomeStep />,
      <SampleJobsStep />,
      <ConfigStep />,
      <TestStep />,
      <DoneStep />,
    ],
    manager: [<WelcomeStep />, <AccessStep />, <DoneStep />],
    user: [<WelcomeStep />, <AccessStep />, <DoneStep />],
  };

  const steps = STEPS[role] || STEPS.user;
  const stepNames = content.steps;

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        background: "var(--bg)",
        padding: 16,
      }}
    >
      <div style={{ width: "100%", maxWidth: 540 }}>
        {/* Progress bar */}
        <div
          style={{
            background: "var(--surface)",
            borderRadius: "var(--r-lg)",
            border: "1px solid var(--border)",
            padding: "16px 20px",
            marginBottom: 16,
          }}
        >
          <div style={{ display: "flex", alignItems: "center" }}>
            {stepNames.map((name, i) => (
              <div
                key={name}
                style={{
                  display: "flex",
                  alignItems: "center",
                  flex: i < stepNames.length - 1 ? 1 : 0,
                }}
              >
                <StepDot
                  n={i + 1}
                  label={name}
                  active={step === i}
                  done={step > i}
                />
                {i < stepNames.length - 1 && <StepLine done={step > i} />}
              </div>
            ))}
          </div>
        </div>

        {/* Card */}
        <div
          style={{
            background: "var(--surface)",
            border: "1px solid var(--border-hi)",
            borderRadius: "var(--r-xl)",
            padding: "26px 26px 22px",
            boxShadow: "0 20px 50px rgba(0,0,0,.35)",
          }}
        >
          {steps[step]}
        </div>

        {/* Skip link */}
        <div style={{ textAlign: "center", marginTop: 12 }}>
          <button
            onClick={finish}
            style={{
              background: "none",
              border: "none",
              cursor: "pointer",
              fontSize: 12,
              color: "var(--t3)",
              fontFamily: "inherit",
            }}
          >
            Skip setup →
          </button>
        </div>
      </div>
    </div>
  );
}
