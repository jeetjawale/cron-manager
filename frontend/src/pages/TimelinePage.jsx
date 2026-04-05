import { useEffect, useState } from "react";
import { getJobs } from "../api";
import { EmptyState } from "../components/AppUI";
import { formatLocalTime } from "../lib/time";

function parseCronPart(part, min, max) {
  if (!part || part === "*") return null;

  const values = new Set();
  for (const segment of part.split(",")) {
    const [base, stepToken] = segment.split("/");
    const step = stepToken ? Number(stepToken) : 1;
    if (!Number.isInteger(step) || step <= 0) return null;

    let start = min;
    let end = max;
    if (base && base !== "*") {
      if (base.includes("-")) {
        const [rangeStart, rangeEnd] = base.split("-").map(Number);
        if (!Number.isInteger(rangeStart) || !Number.isInteger(rangeEnd)) {
          return null;
        }
        start = rangeStart;
        end = rangeEnd;
      } else {
        const value = Number(base);
        if (!Number.isInteger(value)) return null;
        start = value;
        end = value;
      }
    }

    if (start < min || end > max || start > end) return null;
    for (let value = start; value <= end; value += step) values.add(value);
  }

  return values;
}

function parseCronExpression(expr) {
  const parts = (expr || "").trim().split(/\s+/);
  if (parts.length !== 5) return null;

  const [mn, hr, dom, mo, dw] = parts;
  return {
    minute: parseCronPart(mn, 0, 59),
    hour: parseCronPart(hr, 0, 23),
    dayOfMonth: parseCronPart(dom, 1, 31),
    month: parseCronPart(mo, 1, 12),
    dayOfWeek: parseCronPart(dw, 0, 6),
  };
}

function matchesPart(set, value) {
  return !set || set.has(value);
}

function nextRunsInLocalDay(expr, dayStart) {
  const cron = parseCronExpression(expr);
  if (!cron) return [];

  const out = [];
  for (let i = 0; i < 1440; i++) {
    const current = new Date(dayStart);
    current.setMinutes(i, 0, 0);
    if (
      matchesPart(cron.minute, current.getMinutes()) &&
      matchesPart(cron.hour, current.getHours()) &&
      matchesPart(cron.dayOfMonth, current.getDate()) &&
      matchesPart(cron.month, current.getMonth() + 1) &&
      matchesPart(cron.dayOfWeek, current.getDay())
    ) {
      out.push(current);
    }
  }
  return out;
}

const PALETTE = [
  "#5b5fc7",
  "#3dd68c",
  "#e8a045",
  "#f06b6b",
  "#a78bfa",
  "#34d399",
  "#60a5fa",
];

export default function TimelinePage() {
  const [jobs, setJobs] = useState([]);
  const [now, setNow] = useState(new Date());

  useEffect(() => {
    getJobs().then((r) => setJobs(r.data));
  }, []);
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 30000);
    return () => clearInterval(t);
  }, []);

  const start = new Date(now);
  start.setHours(0, 0, 0, 0);
  const end = new Date(start);
  end.setDate(end.getDate() + 1);
  const total = end - start;
  const nowPct = Math.min(100, ((now - start) / total) * 100);
  const active = jobs.filter((j) => j.enabled);

  const marks = Array.from({ length: 7 }, (_, i) => {
    const hour = i === 6 ? 24 : i * 4;
    return {
      h: `${String(hour % 24).padStart(2, "0")}:00`,
      pct: (hour / 24) * 100,
    };
  });

  return (
    <div className="page-stack">
      <div className="hero-panel a-up">
        <div className="page-header" style={{ marginBottom: 0 }}>
          <div>
            <h1 className="page-title">Timeline</h1>
            <p className="page-subtitle">
              24-hour schedule view for active jobs. Right now it is{" "}
              <span style={{ fontFamily: "'JetBrains Mono',monospace" }}>
                {formatLocalTime(now, { hour: "2-digit", minute: "2-digit" })}
              </span>
              {" "}with {active.length} enabled jobs in the lane map.
            </p>
          </div>
        </div>
      </div>

      {!active.length ? (
        <EmptyState
          icon="🕒"
          title="No active jobs"
          description="Enable a scheduled job to place it on the 24-hour timeline."
        />
      ) : (
        <div
          className="card a-up"
          style={{ padding: "18px 18px 16px", overflowX: "auto" }}
        >
          <div style={{ minWidth: 520 }}>
            {/* Hour marks */}
            <div
              style={{
                position: "relative",
                height: 18,
                marginLeft: 144,
                marginBottom: 6,
              }}
            >
              {marks.map((m, i) => (
                <span
                  key={i}
                  style={{
                    position: "absolute",
                    left: `${m.pct}%`,
                    transform: "translateX(-50%)",
                    fontSize: 10.5,
                    color: "var(--t3)",
                    fontFamily: "'JetBrains Mono',monospace",
                  }}
                >
                  {m.h}
                </span>
              ))}
            </div>

            {/* Rows */}
            <div style={{ position: "relative" }}>
              {/* Grid lines */}
              {marks.map((m, i) => (
                <div
                  key={i}
                  style={{
                    position: "absolute",
                    top: 0,
                    bottom: 0,
                    pointerEvents: "none",
                    left: `calc(144px + ${m.pct}% * (100% - 144px) / 100)`,
                    width: 1,
                    background: "var(--border)",
                  }}
                />
              ))}

              {active.map((job, ji) => {
                const col = PALETTE[ji % PALETTE.length];
                const runs = nextRunsInLocalDay(job.cron_expr, start);
                return (
                  <div
                    key={job.id}
                    className={`a-up d${Math.min(ji + 1, 6)}`}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      marginBottom: 7,
                    }}
                  >
                    <div
                      style={{
                        width: 144,
                        paddingRight: 12,
                        flexShrink: 0,
                        textAlign: "right",
                        fontSize: 12,
                        fontWeight: 500,
                        color: col,
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                        whiteSpace: "nowrap",
                      }}
                    >
                      {job.name}
                    </div>

                    <div
                      style={{
                        flex: 1,
                        height: 28,
                        borderRadius: 6,
                        position: "relative",
                        background: `${col}0a`,
                        border: `1px solid ${col}1a`,
                      }}
                    >
                      {/* Now line */}
                      <div
                        style={{
                          position: "absolute",
                          top: -3,
                          bottom: -3,
                          left: `${nowPct}%`,
                          width: 1.5,
                          background: "var(--accent)",
                          boxShadow: "0 0 5px var(--accent)",
                        }}
                      >
                        <div
                          style={{
                            position: "absolute",
                            top: -3,
                            left: -3,
                            width: 7,
                            height: 7,
                            borderRadius: "50%",
                            background: "var(--accent)",
                          }}
                        />
                      </div>

                      {/* Run markers */}
                      {runs.map((r, i) => {
                        const pct = ((r - start) / total) * 100;
                        if (pct < 0 || pct > 100) return null;
                        return (
                          <div
                            key={i}
                            title={formatLocalTime(r, {
                              hour: "2-digit",
                              minute: "2-digit",
                            })}
                            style={{
                              position: "absolute",
                              top: "50%",
                              left: `${pct}%`,
                              transform: "translate(-50%,-50%)",
                              width: runs.length > 240 ? 2 : 4,
                              height: 18,
                              borderRadius: 3,
                              background: col,
                              opacity: 0.7,
                              cursor: "default",
                              transition: "opacity .15s",
                            }}
                            onMouseOver={(e) => (e.target.style.opacity = 1)}
                            onMouseOut={(e) => (e.target.style.opacity = 0.7)}
                          />
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Legend */}
            <div
              style={{
                display: "flex",
                flexWrap: "wrap",
                gap: "6px 18px",
                marginTop: 14,
                paddingLeft: 144,
              }}
            >
              {active.map((job, ji) => (
                <div
                  key={job.id}
                  style={{ display: "flex", alignItems: "center", gap: 5 }}
                >
                  <div
                    style={{
                      width: 7,
                      height: 7,
                      borderRadius: 2,
                      background: PALETTE[ji % PALETTE.length],
                      flexShrink: 0,
                    }}
                  />
                  <span style={{ fontSize: 11, color: "var(--t3)" }}>
                    {job.name}
                  </span>
                </div>
              ))}
              <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
                <div
                  style={{
                    width: 1.5,
                    height: 11,
                    background: "var(--accent)",
                    borderRadius: 1,
                  }}
                />
                <span style={{ fontSize: 11, color: "var(--t3)" }}>now</span>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
