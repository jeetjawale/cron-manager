import { useEffect, useState } from "react";
import {
  getAnalyticsSummary,
  getRunsPerHour,
  getRunsPerDay,
  getJobStats,
  getRecentFailures,
} from "../api";
import {
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import { formatLocalDateTime } from "../lib/time";
import { useToast } from "../context/ToastContext";
import { Badge } from "../components/AppUI";

const StatCard = ({ label, value, sub, color = "var(--t1)" }) => (
  <div className="metric-card a-pop">
    <div className="metric-kicker">{label}</div>
    <div className="metric-value" style={{ color }}>
      {value}
    </div>
    {sub && <div className="metric-meta">{sub}</div>}
  </div>
);

const chartStyle = { fontSize: 11, fontFamily: "'JetBrains Mono',monospace" };

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null;
  return (
    <div
      style={{
        background: "var(--elevated)",
        border: "1px solid var(--border-hi)",
        borderRadius: "var(--r-md)",
        padding: "8px 12px",
        fontSize: 12,
        boxShadow: "0 10px 30px rgba(0,0,0,.4)",
      }}
    >
      <p style={{ color: "var(--t2)", marginBottom: 4, fontWeight: 600 }}>{label}</p>
      {payload.map((p, i) => (
        <p key={i} style={{ color: p.color, margin: "2px 0" }}>
          {p.name}: {p.value}
        </p>
      ))}
    </div>
  );
};

export default function DashboardPage() {
  const showToast = useToast();
  const [summary, setSummary] = useState(null);
  const [perHour, setPerHour] = useState([]);
  const [perDay, setPerDay] = useState([]);
  const [jobStats, setJobStats] = useState([]);
  const [failures, setFailures] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const fetchAll = async () => {
      try {
        const [s, h, d, j, f] = await Promise.all([
          getAnalyticsSummary(),
          getRunsPerHour(),
          getRunsPerDay(),
          getJobStats(),
          getRecentFailures(),
        ]);
        setSummary(s.data);
        setPerHour(h.data);
        setPerDay(d.data);
        setJobStats(j.data);
        setFailures(f.data);
        setError("");
      } catch (e) {
        const msg = "Failed to load analytics: " + (e.response?.data?.error || e.message);
        setError(msg);
        showToast(msg, "error");
      } finally {
        setLoading(false);
      }
    };

    fetchAll();
    const t = setInterval(fetchAll, 30000); // 30s for production feel
    return () => clearInterval(t);
  }, [showToast]);

  if (loading)
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        {[80, 200, 200].map((h, i) => (
          <div key={i} className="skel" style={{ height: h }} />
        ))}
      </div>
    );

  if (error)
    return (
      <div
        style={{
          padding: "12px 16px",
          borderRadius: "var(--r-md)",
          background: "var(--red-dim)",
          color: "var(--red)",
          fontSize: 13,
          borderLeft: "3px solid var(--red)",
        }}
      >
        {error}
      </div>
    );

  const hourData = Array.from({ length: 24 }, (_, i) => {
    const h = String(i).padStart(2, "0");
    const found = perHour.find((r) => r.hour === h);
    return { hour: `${h}:00`, success: found?.success || 0, failed: found?.failed || 0 };
  });

  return (
    <div className="page-stack">
      <div className="hero-panel a-up">
        <div className="page-header" style={{ marginBottom: 0 }}>
          <div>
            <h1 className="page-title">Dashboard</h1>
            <p className="page-subtitle">
              Live operational view across jobs, pipelines, failures, and throughput.
            </p>
          </div>
        </div>
      </div>

      {summary && (
        <div className="metrics-grid a-up d1">
          <StatCard label="Total Jobs" value={summary.total_jobs} color="var(--t1)" />
          <StatCard label="Active" value={summary.active_jobs} color="var(--green)" />
          <StatCard label="Runs Today" value={summary.runs_today} color="var(--accent-lt)" />
          <StatCard
            label="Success Rate"
            value={`${summary.success_rate}%`}
            color={
              summary.success_rate >= 90
                ? "var(--green)"
                : summary.success_rate >= 70
                  ? "var(--amber)"
                  : "var(--red)"
            }
            sub={`${summary.total_runs} total runs`}
          />
        </div>
      )}

      <div className="split-grid a-up d2">
        <div className="card section-card">
          <div className="section-header">
            <h3 className="section-title">Throughput • Last 24 Hours</h3>
          </div>
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={hourData} barSize={8} barGap={2}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
              <XAxis dataKey="hour" tick={chartStyle} stroke="var(--border)" tickLine={false} interval={3} />
              <YAxis tick={chartStyle} stroke="var(--border)" tickLine={false} width={28} />
              <Tooltip content={<CustomTooltip />} />
              <Bar dataKey="success" name="Success" fill="#3dd68c" radius={[3, 3, 0, 0]} />
              <Bar dataKey="failed" name="Failed" fill="#f06b6b" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="card section-card">
          <div className="section-header">
            <h3 className="section-title">Trends • Last 30 Days</h3>
          </div>
          <ResponsiveContainer width="100%" height={180}>
            <AreaChart data={perDay}>
              <defs>
                <linearGradient id="gSuccess" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#3dd68c" stopOpacity={0.2} />
                  <stop offset="95%" stopColor="#3dd68c" stopOpacity={0} />
                </linearGradient>
                <linearGradient id="gFailed" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#f06b6b" stopOpacity={0.2} />
                  <stop offset="95%" stopColor="#f06b6b" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
              <XAxis
                dataKey="date"
                tick={chartStyle}
                stroke="var(--border)"
                tickLine={false}
                tickFormatter={(v) => v.slice(5)}
              />
              <YAxis tick={chartStyle} stroke="var(--border)" tickLine={false} width={28} />
              <Tooltip content={<CustomTooltip />} />
              <Area
                type="monotone"
                dataKey="success"
                name="Success"
                stroke="#3dd68c"
                fill="url(#gSuccess)"
                strokeWidth={2}
                dot={false}
              />
              <Area
                type="monotone"
                dataKey="failed"
                name="Failed"
                stroke="#f06b6b"
                fill="url(#gFailed)"
                strokeWidth={2}
                dot={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="card section-card a-up d3">
        <div className="section-header">
          <h3 className="section-title">Per-Job Performance</h3>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          {jobStats.length === 0 && (
            <p style={{ color: "var(--t3)", fontSize: 13 }}>No data yet — run some jobs first</p>
          )}
          {jobStats.map((job) => {
            const rate = job.total_runs > 0 ? Math.round((job.successes / job.total_runs) * 100) : 0;
            return (
              <div
                key={job.id}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 12,
                  padding: "10px 12px",
                  background: "var(--bg2)",
                  borderRadius: "var(--r-md)",
                  border: "1px solid var(--border)",
                }}
              >
                <div style={{ width: 160, flexShrink: 0 }}>
                  <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 2 }}>{job.name}</div>
                  <Badge variant={job.job_type === "http" ? "accent" : job.job_type === "ssh" ? "amber" : "gray"}>
                    {job.job_type}
                  </Badge>
                </div>
                <div style={{ flex: 1 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
                    <span style={{ fontSize: 11, color: "var(--t3)" }}>{job.total_runs} runs</span>
                    <span
                      style={{
                        fontSize: 11,
                        fontWeight: 700,
                        color: rate >= 90 ? "var(--green)" : rate >= 70 ? "var(--amber)" : "var(--red)",
                      }}
                    >
                      {rate}%
                    </span>
                  </div>
                  <div style={{ height: 6, background: "var(--border)", borderRadius: 3, overflow: "hidden" }}>
                    <div
                      style={{
                        height: "100%",
                        borderRadius: 3,
                        transition: "width .6s cubic-bezier(0.22, 1, 0.36, 1)",
                        width: `${rate}%`,
                        background: rate >= 90 ? "var(--green)" : rate >= 70 ? "var(--amber)" : "var(--red)",
                      }}
                    />
                  </div>
                </div>
                <div
                  style={{
                    display: "flex",
                    gap: 16,
                    flexShrink: 0,
                    fontFamily: "'JetBrains Mono',monospace",
                    fontSize: 11,
                  }}
                >
                  <span style={{ color: "var(--green)" }}>✓ {job.successes}</span>
                  <span style={{ color: "var(--red)" }}>✕ {job.failures}</span>
                  <span style={{ color: "var(--t3)" }}>
                    {job.avg_duration ? `${Number(job.avg_duration).toFixed(1)}s` : "—"}
                  </span>
                </div>
                <div
                  className="dot"
                  style={{
                    background:
                      job.last_status === "success"
                        ? "var(--green)"
                        : job.last_status === "failed"
                          ? "var(--red)"
                          : "var(--t3)",
                  }}
                />
              </div>
            );
          })}
        </div>
      </div>

      {failures.length > 0 && (
        <div className="card section-card a-up d4">
          <div className="section-header">
            <h3 className="section-title">Recent Critical Failures</h3>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
            {failures.map((f) => (
              <div
                key={f.id}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 12,
                  padding: "9px 12px",
                  background: "var(--red-dim)",
                  border: "1px solid rgba(240,107,107,.15)",
                  borderRadius: "var(--r-md)",
                }}
              >
                <div style={{ width: 8, height: 8, borderRadius: "50%", background: "var(--red)", flexShrink: 0 }} />
                <div style={{ flex: 1, minWidth: 0 }}>
                  <span style={{ fontWeight: 600, fontSize: 13 }}>{f.job_name}</span>
                  <span
                    style={{
                      fontFamily: "'JetBrains Mono',monospace",
                      fontSize: 11,
                      color: "var(--t3)",
                      marginLeft: 8,
                    }}
                  >
                    {formatLocalDateTime(f.started_at, {
                      month: "short",
                      day: "numeric",
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </span>
                </div>
                {f.stderr && (
                  <span
                    style={{
                      fontFamily: "'JetBrains Mono',monospace",
                      fontSize: 11,
                      color: "var(--red)",
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      whiteSpace: "nowrap",
                      maxWidth: 200,
                    }}
                  >
                    {f.stderr.slice(0, 60)}
                  </span>
                )}
                <Badge variant="red">exit {f.exit_code}</Badge>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
