import { useEffect, useState, useCallback } from "react";
import { searchExecutions } from "../api";
import { EmptyState, Badge, Input, Button } from "../components/AppUI";
import { formatLocalDateTime, parseDateValue } from "../lib/time";

export default function ExecutionsPage() {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(null);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [searching, setSearching] = useState(false);

  const load = useCallback(async () => {
    const params = {};
    if (search.trim()) params.q = search.trim();
    if (filter === "pass") params.status = "pass";
    if (filter === "fail") params.status = "fail";

    try {
      const r = await searchExecutions(params);
      setLogs(r.data);
    } finally {
      setLoading(false);
      setSearching(false);
    }
  }, [search, filter]);

  // Auto-refresh when no search active
  useEffect(() => {
    Promise.resolve().then(load);
    if (!search.trim()) {
      const t = setInterval(load, 10000);
      return () => clearInterval(t);
    }
  }, [load, search]);

  // Debounce search
  useEffect(() => {
    const t = setTimeout(() => {
      setSearching(true);
      load();
    }, 400);
    return () => clearTimeout(t);
  }, [search, filter, load]);

  const passes = logs.filter((l) => l.exit_code === 0).length;
  const fails = logs.filter((l) => l.exit_code !== 0).length;

  return (
    <div className="page-stack">
      <div className="hero-panel a-up">
        <div className="page-header" style={{ marginBottom: 0, alignItems: "center" }}>
          <div>
            <h1 className="page-title">Logs</h1>
            <p className="page-subtitle">
              {search
                ? `${logs.length} results for "${search}"`
                : `${logs.length} executions with background refresh every 10s.`}
            </p>
          </div>

          <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
            <div style={{ position: "relative" }}>
              <svg
                width={13}
                height={13}
                viewBox="0 0 24 24"
                fill="none"
                stroke="var(--t3)"
                strokeWidth="2"
                style={{
                  position: "absolute",
                  left: 10,
                  top: "50%",
                  transform: "translateY(-50%)",
                  pointerEvents: "none",
                }}
              >
                <circle cx="11" cy="11" r="8" />
                <path d="m21 21-4.35-4.35" />
              </svg>
              <input
                className="inp"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search job or output…"
                style={{ paddingLeft: 30, width: 220, fontSize: 12.5 }}
              />
              {searching && (
                <svg
                  width={11}
                  height={11}
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="var(--t3)"
                  strokeWidth="2.5"
                  style={{
                    position: "absolute",
                    right: 10,
                    top: "50%",
                    transform: "translateY(-50%)",
                    animation: "spin .7s linear infinite",
                  }}
                >
                  <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83" />
                </svg>
              )}
            </div>

            <div
              style={{
                display: "flex",
                background: "var(--surface)",
                border: "1px solid var(--border)",
                borderRadius: "var(--r-md)",
                padding: 3,
                gap: 2,
              }}
            >
              {[
                { k: "all", l: `All (${logs.length})` },
                { k: "pass", l: `✓ ${passes}` },
                { k: "fail", l: `✕ ${fails}` },
              ].map(({ k, l }) => (
                <button
                  key={k}
                  onClick={() => setFilter(k)}
                  style={{
                    background: filter === k ? "var(--elevated)" : "transparent",
                    border: `1px solid ${filter === k ? "var(--border-hi)" : "transparent"}`,
                    borderRadius: 6,
                    padding: "4px 12px",
                    fontSize: 12,
                    fontWeight: filter === k ? 500 : 400,
                    color: filter === k ? "var(--t1)" : "var(--t2)",
                    cursor: "pointer",
                    fontFamily: "inherit",
                    transition: "all .14s",
                  }}
                >
                  {l}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {loading && (
        <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="skel" style={{ height: 52 }} />
          ))}
        </div>
      )}

      {!loading && logs.length === 0 && (
        <EmptyState
          icon="🧾"
          title={search ? `No results for "${search}"` : "No executions yet"}
          description={
            search ? "Try a different query or clear the filters." : "Run a job to start building history here."
          }
        />
      )}

      <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
        {logs.map((log, i) => {
          const ok = log.exit_code === 0;
          const isOp = open === log.id;
          const dur =
            log.started_at && log.ended_at
              ? ((parseDateValue(log.ended_at) - parseDateValue(log.started_at)) / 1000).toFixed(
                  1,
                ) + "s"
              : "—";

          return (
            <div
              key={log.id}
              className={`card a-up d${Math.min(i + 1, 6)}`}
              onClick={() => setOpen(isOp ? null : log.id)}
              style={{
                cursor: "pointer",
                overflow: "hidden",
                borderColor: isOp
                  ? ok
                    ? "rgba(61,214,140,.3)"
                    : "rgba(240,107,107,.3)"
                  : "var(--border)",
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 10, padding: "10px 13px" }}>
                <div
                  style={{
                    width: 22,
                    height: 22,
                    borderRadius: 6,
                    flexShrink: 0,
                    background: ok ? "var(--green-dim)" : "var(--red-dim)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: 11,
                    fontWeight: 700,
                    color: ok ? "var(--green)" : "var(--red)",
                  }}
                >
                  {ok ? "✓" : "✕"}
                </div>

                <div style={{ flex: 1, minWidth: 0 }}>
                  <span style={{ fontWeight: 500, fontSize: 13 }}>{log.job_name}</span>
                  <span
                    style={{
                      fontFamily: "'JetBrains Mono',monospace",
                      fontSize: 11,
                      color: "var(--t3)",
                      marginLeft: 8,
                    }}
                  >
                    {formatLocalDateTime(log.started_at, {
                      month: "short",
                      day: "numeric",
                      hour: "2-digit",
                      minute: "2-digit",
                      second: "2-digit",
                    })}
                  </span>
                  {log.triggered_by !== "scheduler" && (
                    <Badge variant="accent" style={{ marginLeft: 6 }}>
                      {log.triggered_by}
                    </Badge>
                  )}
                </div>

                <div style={{ display: "flex", alignItems: "center", gap: 10, flexShrink: 0 }}>
                  <span
                    style={{ fontFamily: "'JetBrains Mono',monospace", fontSize: 11, color: "var(--t3)" }}
                  >
                    {dur}
                  </span>
                  <span
                    style={{ fontFamily: "'JetBrains Mono',monospace", fontSize: 11, color: "var(--t3)" }}
                  >
                    CPU {log.cpu_used}%
                  </span>
                  <Badge variant={ok ? "green" : "red"}>exit {log.exit_code}</Badge>
                  <svg
                    width={11}
                    height={11}
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="var(--t3)"
                    strokeWidth="2"
                    style={{
                      transform: isOp ? "rotate(180deg)" : "none",
                      transition: "transform .2s",
                      flexShrink: 0,
                    }}
                  >
                    <polyline points="6 9 12 15 18 9" />
                  </svg>
                </div>
              </div>

              {isOp && (
                <div
                  className="a-in"
                  style={{
                    borderTop: "1px solid var(--border)",
                    padding: "12px 13px",
                    display: "flex",
                    flexDirection: "column",
                    gap: 10,
                  }}
                >
                  {[
                    { l: "stdout", c: log.stdout, col: "var(--green)" },
                    { l: "stderr", c: log.stderr, col: "var(--red)" },
                  ]
                    .filter((x) => x.c)
                    .map(({ l, c, col }) => (
                      <div key={l}>
                        <p
                          style={{
                            fontSize: 10,
                            fontWeight: 600,
                            textTransform: "uppercase",
                            letterSpacing: ".08em",
                            color: col,
                            marginBottom: 5,
                          }}
                        >
                          {l}
                        </p>
                        <pre
                          style={{
                            fontFamily: "'JetBrains Mono',monospace",
                            fontSize: 12,
                            background: "var(--bg)",
                            border: "1px solid var(--border)",
                            borderRadius: "var(--r-md)",
                            padding: "9px 12px",
                            margin: 0,
                            color: col,
                            overflowX: "auto",
                            lineHeight: 1.6,
                            whiteSpace: "pre-wrap",
                            wordBreak: "break-all",
                          }}
                        >
                          {c}
                        </pre>
                      </div>
                    ))}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
