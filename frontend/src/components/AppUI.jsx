import { useCallback, useEffect, useId, useState } from "react";
import { createPortal } from "react-dom";

export function Button({
  children,
  variant = "primary",
  size = "md",
  className = "",
  loading = false,
  icon,
  ...props
}) {
  const variants = {
    primary: "btn-p",
    secondary: "btn-g",
    ghost: "btn-ico",
    danger: "btn-g",
  };

  const sizes = {
    sm: { padding: "4px 8px", fontSize: "11px" },
    md: { padding: "7px 15px", fontSize: "13.5px" },
    lg: { padding: "10px 20px", fontSize: "15px" },
  };

  const dangerStyle =
    variant === "danger" ? { color: "var(--red)", borderColor: "rgba(240,107,107,.2)" } : {};

  return (
    <button
      className={`btn ${variants[variant]} ${className}`}
      disabled={loading || props.disabled}
      style={{ ...sizes[size], ...dangerStyle, ...props.style }}
      {...props}
    >
      {loading ? (
        <svg
          width={13}
          height={13}
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.5"
          style={{ animation: "spin .7s linear infinite" }}
        >
          <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83" />
        </svg>
      ) : (
        icon
      )}
      {children}
    </button>
  );
}

export function Input({ label, error, ...props }) {
  const generatedId = useId();
  const id = props.id || generatedId;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 5, width: "100%" }}>
      {label && (
        <label className="lbl" htmlFor={id}>
          {label}
        </label>
      )}
      <input className="inp" id={id} {...props} />
      {error && <p style={{ fontSize: 11, color: "var(--red)", marginTop: 2 }}>{error}</p>}
    </div>
  );
}

export function Badge({ children, variant = "gray", className = "" }) {
  const variants = {
    accent: "b-accent",
    green: "b-green",
    red: "b-red",
    amber: "b-amber",
    gray: "b-gray",
  };

  return <span className={`badge ${variants[variant]} ${className}`}>{children}</span>;
}

export function Toast({ message, type = "success", onClose }) {
  useEffect(() => {
    const timer = setTimeout(onClose, 3000);
    return () => clearTimeout(timer);
  }, [onClose]);

  const icons = {
    success: "✓",
    error: "✕",
    info: "ℹ",
  };

  const colors = {
    success: "var(--green)",
    error: "var(--red)",
    info: "var(--accent)",
  };

  return (
    <div
      className="a-pop"
      style={{
        position: "fixed",
        bottom: 24,
        right: 24,
        zIndex: 1000,
        background: "var(--surface)",
        border: `1px solid var(--border-hi)`,
        borderLeft: `3px solid ${colors[type]}`,
        borderRadius: "var(--r-md)",
        padding: "12px 16px",
        boxShadow: "0 12px 32px rgba(0,0,0,.4)",
        display: "flex",
        alignItems: "center",
        gap: 12,
        minWidth: 200,
      }}
    >
      <span style={{ color: colors[type], fontWeight: "bold" }}>{icons[type]}</span>
      <span style={{ fontSize: 13.5, color: "var(--t1)" }}>{message}</span>
      <button
        onClick={onClose}
        style={{
          background: "none",
          border: "none",
          color: "var(--t3)",
          cursor: "pointer",
          marginLeft: "auto",
        }}
      >
        ✕
      </button>
    </div>
  );
}

export function EmptyState({ title, description, action, icon = "•" }) {
  return (
    <div
      className="card a-up"
      style={{
        textAlign: "center",
        padding: "52px 20px",
        borderStyle: "dashed",
      }}
    >
      <div style={{ fontSize: 30, marginBottom: 10 }}>{icon}</div>
      <p style={{ fontWeight: 600, marginBottom: 6 }}>{title}</p>
      <p style={{ fontSize: 12.5, color: "var(--t3)", marginBottom: action ? 18 : 0 }}>
        {description}
      </p>
      {action}
    </div>
  );
}

export function MetaPill({ children, tone = "default", mono = false }) {
  const tones = {
    default: {
      background: "var(--elevated)",
      border: "1px solid var(--border)",
      color: "var(--t2)",
    },
    accent: {
      background: "rgba(63,140,255,.08)",
      border: "1px solid rgba(63,140,255,.16)",
      color: "var(--t2)",
    },
    green: {
      background: "rgba(61,214,140,.07)",
      border: "1px solid rgba(61,214,140,.16)",
      color: "var(--t2)",
    },
    red: {
      background: "var(--red-dim)",
      border: "1px solid rgba(240,107,107,.16)",
      color: "var(--red)",
    },
  };

  return (
    <span
      style={{
        fontSize: 11,
        padding: "4px 10px",
        borderRadius: 999,
        display: "inline-flex",
        alignItems: "center",
        gap: 5,
        whiteSpace: "nowrap",
        fontFamily: mono ? "'JetBrains Mono',monospace" : "inherit",
        ...tones[tone],
      }}
    >
      {children}
    </span>
  );
}

export function EntityRowCard({ children, delay = 1 }) {
  return (
    <div
      className={`card a-up d${Math.min(delay, 6)}`}
      style={{ overflow: "hidden", borderRadius: 18 }}
    >
      {children}
    </div>
  );
}

export function EntityRow({ title, meta, actions, children }) {
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 12, padding: "12px 14px" }}>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ fontWeight: 600, fontSize: 14, marginBottom: 4 }}>{title}</div>
        {meta}
        {children}
      </div>
      {actions ? <div style={{ display: "flex", gap: 6, flexShrink: 0 }}>{actions}</div> : null}
    </div>
  );
}

export function ModalShell({
  title,
  subtitle,
  children,
  footer,
  onClose,
  maxWidth = 480,
  closeOnBackdrop = true,
  closeOnEscape = true,
  showCloseButton = true,
  panelStyle,
  contentStyle,
}) {
  const [ready, setReady] = useState(false);

  useEffect(() => {
    requestAnimationFrame(() => setReady(true));
  }, []);

  useEffect(() => {
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previousOverflow;
    };
  }, []);

  const close = useCallback(() => {
    setReady(false);
    setTimeout(onClose, 180);
  }, [onClose]);

  useEffect(() => {
    const onKeyDown = (event) => {
      if (event.key === "Escape" && closeOnEscape) close();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [close, closeOnEscape]);

  if (typeof document === "undefined") return null;

  return createPortal(
    <div
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 400,
        background: ready ? "rgba(0,0,0,.65)" : "transparent",
        backdropFilter: ready ? "blur(6px)" : "none",
        transition: "all .18s",
        display: "flex",
        alignItems: "flex-start",
        justifyContent: "center",
        padding: "88px 16px 28px",
        overflowY: "auto",
      }}
      onClick={closeOnBackdrop ? close : undefined}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className={ready ? "a-pop" : ""}
        style={{
          width: "100%",
          maxWidth,
          background: "var(--surface)",
          border: "1px solid var(--border-hi)",
          borderRadius: 22,
          overflow: "hidden",
          boxShadow: "0 24px 60px rgba(0,0,0,.6)",
          opacity: ready ? 1 : 0,
          margin: "0 auto",
          ...panelStyle,
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            padding: "14px 16px 13px",
            borderBottom: "1px solid var(--border)",
            background: "linear-gradient(180deg, rgba(255,255,255,.03), rgba(255,255,255,.015))",
          }}
        >
          <div>
            <p style={{ fontWeight: 700, fontSize: 14, color: "var(--t1)" }}>{title}</p>
            {subtitle && (
              <p style={{ fontSize: 11.5, color: "var(--t3)", marginTop: 2 }}>{subtitle}</p>
            )}
          </div>
          {showCloseButton ? (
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
          ) : (
            <div style={{ width: 30, height: 30 }} />
          )}
        </div>

        <div
          style={{
            padding: "14px 16px",
            display: "flex",
            flexDirection: "column",
            gap: 14,
            maxHeight: "calc(92vh - 120px)",
            overflowY: "auto",
            ...contentStyle,
          }}
        >
          {children}
        </div>

        {footer ? (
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
            {footer(close)}
          </div>
        ) : null}
      </div>
    </div>,
    document.body,
  );
}
