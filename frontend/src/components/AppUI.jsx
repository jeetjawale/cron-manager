import { useEffect, useState } from "react";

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

export function ModalShell({
  title,
  subtitle,
  children,
  footer,
  onClose,
  maxWidth = 480,
}) {
  const [ready, setReady] = useState(false);

  useEffect(() => {
    requestAnimationFrame(() => setReady(true));
  }, []);

  const close = () => {
    setReady(false);
    setTimeout(onClose, 180);
  };

  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 100,
        background: ready ? "rgba(0,0,0,.65)" : "transparent",
        backdropFilter: ready ? "blur(6px)" : "none",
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
          maxWidth,
          background: "var(--surface)",
          border: "1px solid var(--border-hi)",
          borderRadius: 22,
          overflow: "hidden",
          boxShadow: "0 24px 60px rgba(0,0,0,.6)",
          opacity: ready ? 1 : 0,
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
          <button className="btn-ico" onClick={close}>
            <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M18 6 6 18M6 6l12 12" />
            </svg>
          </button>
        </div>

        <div
          style={{
            padding: "14px 16px",
            display: "flex",
            flexDirection: "column",
            gap: 14,
            maxHeight: "calc(92vh - 120px)",
            overflowY: "auto",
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
    </div>
  );
}
