import { useState } from "react";

export const Field = ({ label, children }) => (
  <div>
    <label className="lbl">{label}</label>
    {children}
  </div>
);

export const SoftPanel = ({ children, tone = "default", style = {} }) => {
  const tones = {
    default: {
      background: "var(--elevated)",
      border: "1px solid var(--border)",
      color: "var(--t2)",
    },
    green: {
      background: "rgba(61,214,140,.07)",
      border: "1px solid rgba(61,214,140,.2)",
      color: "var(--t2)",
    },
    accent: {
      background: "rgba(91,95,199,.07)",
      border: "1px solid rgba(91,95,199,.18)",
      color: "var(--t2)",
    },
    red: {
      background: "var(--red-dim)",
      borderLeft: "3px solid var(--red)",
      color: "var(--red)",
    },
    amber: {
      background: "var(--amber-dim)",
      borderLeft: "3px solid var(--amber)",
      color: "var(--amber)",
    },
  };

  return (
    <div
      style={{
        padding: "10px 12px",
        borderRadius: "var(--r-md)",
        ...tones[tone],
        ...style,
      }}
    >
      {children}
    </div>
  );
};

export function JobTypeTab({ active, label, onClick }) {
  return (
    <button
      onClick={onClick}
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
        background: active ? "var(--elevated)" : "transparent",
        color: active ? "var(--t1)" : "var(--t2)",
      }}
    >
      {label}
    </button>
  );
}

export function TagsInput({ value, onChange }) {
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
        className="chip-row"
        style={{ marginBottom: 6 }}
      >
        {tags.map((t) => (
          <span
            key={t}
            className="filter-chip"
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 4,
              fontSize: 12,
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

export function EnvVarsEditor({ value, onChange }) {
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

export function ModalHeaderBadge({ title, subtitle }) {
  return (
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
          {title}
        </p>
        <p style={{ fontSize: 11, color: "var(--t3)" }}>{subtitle}</p>
      </div>
    </div>
  );
}
