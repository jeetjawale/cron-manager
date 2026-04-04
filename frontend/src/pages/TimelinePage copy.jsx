import { useEffect, useState } from "react";
import { getJobs } from "../api";

function matchField(field, value, min, max) {
  if (field === "*") return true;
  // Step syntax: */5, 1-30/2, etc.
  if (field.includes("/")) {
    const [range, stepStr] = field.split("/");
    const step = parseInt(stepStr, 10);
    if (isNaN(step) || step <= 0) return false;
    let start = min, end = max;
    if (range !== "*") {
      if (range.includes("-")) {
        [start, end] = range.split("-").map(Number);
      } else {
        start = parseInt(range, 10);
      }
    }
    for (let v = start; v <= end; v += step) {
      if (v === value) return true;
    }
    return false;
  }
  // Range syntax: 1-5
  if (field.includes("-")) {
    const [lo, hi] = field.split("-").map(Number);
    return value >= lo && value <= hi;
  }
  // List syntax: 1,3,5
  return field.split(",").map(Number).includes(value);
}

function nextRuns(expr, n = 60) {
  try {
    const [mn, hr, dom, mo, dw] = expr.split(" ");
    const out = [],
      t = new Date();
    t.setSeconds(0, 0);
    for (let i = 0; i < 1440 && out.length < n; i++) {
      t.setMinutes(t.getMinutes() + 1);
      const matchMin = matchField(mn, t.getMinutes(), 0, 59);
      const matchHr = matchField(hr, t.getHours(), 0, 23);
      const matchDom = matchField(dom, t.getDate(), 1, 31);
      const matchMo = matchField(mo, t.getMonth() + 1, 1, 12);
      const matchDow = matchField(dw, t.getDay(), 0, 6);
      if (matchMin && matchHr && matchDom && matchMo && matchDow)
        out.push(new Date(t));
    }
    return out;
  } catch {
    return [];
  }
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
  start.setMinutes(0, 0, 0);
  const end = new Date(start);
  end.setHours(end.getHours() + 24);
  const total = end - start;
  const nowPct = Math.min(100, ((now - start) / total) * 100);
  const active = jobs.filter((j) => j.enabled);

  const marks = Array.from({ length: 7 }, (_, i) => {
    const h = (start.getHours() + i * 4) % 24;
    return { h: `${h}:00`, pct: ((i * 4) / 24) * 100 };
  });

  return (
    <div>
      <div style={{ marginBottom: 22 }}>
        <h1
          style={{
            fontSize: 19,
            fontWeight: 600,
            letterSpacing: "-.4px",
            marginBottom: 2,
          }}
        >
          Timeline
        </h1>
        <p style={{ fontSize: 12.5, color: "var(--t3)" }}>
          24h view · {active.length} active jobs ·{" "}
          <span style={{ fontFamily: "'JetBrains Mono',monospace" }}>
            now{" "}
            {now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
          </span>
        </p>
      </div>

      {!active.length ? (
        <div
          style={{
            textAlign: "center",
            padding: "52px 20px",
            border: "1px dashed var(--border)",
            borderRadius: "var(--r-lg)",
            color: "var(--t3)",
            fontSize: 13,
          }}
        >
          No active jobs — enable a job to see it here
        </div>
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
                const runs = nextRuns(job.cron_expr);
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
                            title={r.toLocaleTimeString()}
                            style={{
                              position: "absolute",
                              top: "50%",
                              left: `${pct}%`,
                              transform: "translate(-50%,-50%)",
                              width: 6,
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
