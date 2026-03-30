import { useEffect, useState } from "react";
import { getUsers, deleteUser, updateUserRole } from "../api";
import { useAuth } from "../context/AuthContext";

const ROLES = ["admin", "manager", "user"];

const ROLE_META = {
  admin: {
    color: "var(--accent)",
    bg: "var(--accent-dim)",
    label: "Admin",
    desc: "Full access",
  },
  manager: {
    color: "var(--amber)",
    bg: "var(--amber-dim)",
    label: "Manager",
    desc: "All jobs, no user mgmt",
  },
  user: {
    color: "var(--green)",
    bg: "var(--green-dim)",
    label: "User",
    desc: "Own jobs only",
  },
};

const PERMS = {
  admin: [
    "View all jobs",
    "Create/edit jobs",
    "Delete jobs",
    "Manage users",
    "Analytics",
    "Pipelines",
    "Backup/restore",
    "Webhooks",
  ],
  manager: [
    "View all jobs",
    "Create/edit jobs",
    "Delete jobs",
    "Analytics",
    "Pipelines",
    "Webhooks",
  ],
  user: [
    "View own jobs",
    "Create/edit jobs",
    "Delete own jobs",
    "Pipelines",
    "Webhooks",
  ],
};

export default function UsersPage() {
  const { user: me, role, can } = useAuth();
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [updating, setUpdating] = useState({});
  const [selected, setSelected] = useState(null);

  const load = async () => {
    try {
      const r = await getUsers();
      setUsers(r.data);
      setError("");
    } catch (e) {
      setError(
        "Failed to load users: " + (e.response?.data?.error || e.message),
      );
    } finally {
      setLoading(false);
    }
  };
  useEffect(() => {
    load();
  }, []);

  if (!can("manage_users"))
    return (
      <div
        style={{
          textAlign: "center",
          padding: "60px 20px",
          color: "var(--t3)",
        }}
      >
        <svg
          width={36}
          height={36}
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          style={{ margin: "0 auto 12px", display: "block" }}
        >
          <rect x="3" y="11" width="18" height="11" rx="2" />
          <path d="M7 11V7a5 5 0 0 1 10 0v4" />
        </svg>
        <p style={{ fontWeight: 500, marginBottom: 4 }}>Access Denied</p>
        <p style={{ fontSize: 12.5 }}>Only admins can manage users</p>
      </div>
    );

  const handleRoleChange = async (uid, newRole) => {
    setUpdating((u) => ({ ...u, [uid]: true }));
    try {
      await updateUserRole(uid, newRole);
      setUsers((us) =>
        us.map((u) => (u.id === uid ? { ...u, role: newRole } : u)),
      );
    } catch (e) {
      alert(e.response?.data?.error || e.message);
    }
    setUpdating((u) => ({ ...u, [uid]: false }));
  };

  const handleDelete = async (uid, username) => {
    if (username === me) {
      alert("Can't delete yourself");
      return;
    }
    if (!confirm(`Delete user "${username}"?`)) return;
    try {
      await deleteUser(uid);
      load();
    } catch (e) {
      alert(e.response?.data?.error || e.message);
    }
  };

  const counts = ROLES.reduce(
    (a, r) => ({
      ...a,
      [r]: users.filter((u) => u.role === r).length,
    }),
    {},
  );

  return (
    <div>
      {error && (
        <div
          style={{
            padding: "9px 12px",
            borderRadius: "var(--r-md)",
            marginBottom: 16,
            background: "var(--red-dim)",
            color: "var(--red)",
            fontSize: 12.5,
            borderLeft: "3px solid var(--red)",
          }}
        >
          {error}
        </div>
      )}

      {/* Header */}
      <div style={{ marginBottom: 24 }}>
        <h1
          style={{
            fontSize: 19,
            fontWeight: 600,
            letterSpacing: "-.4px",
            marginBottom: 2,
          }}
        >
          Users
        </h1>
        <p style={{ fontSize: 12.5, color: "var(--t3)" }}>
          {users.length} members · manage roles and access
        </p>
      </div>

      {/* Role stats */}
      <div
        className="a-up"
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(3,1fr)",
          gap: 8,
          marginBottom: 20,
        }}
      >
        {ROLES.map((r) => {
          const m = ROLE_META[r];
          return (
            <div
              key={r}
              className="stat"
              style={{ borderLeft: `3px solid ${m.color}` }}
            >
              <div
                style={{
                  fontSize: 22,
                  fontWeight: 600,
                  color: m.color,
                  lineHeight: 1,
                }}
              >
                {counts[r] || 0}
              </div>
              <div
                style={{
                  fontSize: 12,
                  fontWeight: 600,
                  color: m.color,
                  marginTop: 3,
                }}
              >
                {m.label}
              </div>
              <div style={{ fontSize: 11, color: "var(--t3)", marginTop: 2 }}>
                {m.desc}
              </div>
            </div>
          );
        })}
      </div>

      {/* Permission matrix */}
      <div
        className="card a-up d1"
        style={{ padding: "16px 18px", marginBottom: 20 }}
      >
        <p
          style={{
            fontSize: 12,
            fontWeight: 600,
            color: "var(--t2)",
            textTransform: "uppercase",
            letterSpacing: ".06em",
            marginBottom: 12,
          }}
        >
          Role Permissions
        </p>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(3,1fr)",
            gap: 12,
          }}
        >
          {ROLES.map((r) => {
            const m = ROLE_META[r];
            return (
              <div key={r}>
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 6,
                    marginBottom: 8,
                  }}
                >
                  <div
                    style={{
                      width: 8,
                      height: 8,
                      borderRadius: "50%",
                      background: m.color,
                    }}
                  />
                  <span
                    style={{ fontSize: 12.5, fontWeight: 600, color: m.color }}
                  >
                    {m.label}
                  </span>
                </div>
                {PERMS[r].map((p) => (
                  <div
                    key={p}
                    style={{
                      fontSize: 11.5,
                      color: "var(--t2)",
                      marginBottom: 4,
                      display: "flex",
                      alignItems: "center",
                      gap: 5,
                    }}
                  >
                    <svg
                      width={10}
                      height={10}
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke={m.color}
                      strokeWidth="2.5"
                    >
                      <polyline points="20,6 9,17 4,12" />
                    </svg>
                    {p}
                  </div>
                ))}
              </div>
            );
          })}
        </div>
      </div>

      {/* User list */}
      {loading && (
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          {[1, 2, 3].map((i) => (
            <div key={i} className="skel" style={{ height: 64 }} />
          ))}
        </div>
      )}

      <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
        {users.map((u, i) => {
          const m = ROLE_META[u.role] || ROLE_META.user;
          const isMe = u.username === me;
          const isOpen = selected === u.id;

          return (
            <div
              key={u.id}
              className={`card a-up d${Math.min(i + 1, 5)}`}
              style={{ overflow: "hidden" }}
            >
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 12,
                  padding: "12px 14px",
                }}
              >
                {/* Avatar */}
                <div
                  style={{
                    width: 36,
                    height: 36,
                    borderRadius: "50%",
                    flexShrink: 0,
                    background: m.bg,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: 14,
                    fontWeight: 600,
                    color: m.color,
                  }}
                >
                  {u.username[0].toUpperCase()}
                </div>

                {/* Info */}
                <div style={{ flex: 1 }}>
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 7,
                      marginBottom: 2,
                    }}
                  >
                    <span style={{ fontWeight: 500, fontSize: 13.5 }}>
                      {u.username}
                    </span>
                    {isMe && <span className="badge b-gray">you</span>}
                    <span
                      style={{
                        fontSize: 11,
                        padding: "2px 8px",
                        borderRadius: 10,
                        background: m.bg,
                        color: m.color,
                        fontWeight: 600,
                      }}
                    >
                      {m.label}
                    </span>
                  </div>
                  <div style={{ fontSize: 11.5, color: "var(--t3)" }}>
                    Joined{" "}
                    {new Date(u.created_at).toLocaleDateString([], {
                      month: "short",
                      day: "numeric",
                      year: "numeric",
                    })}
                  </div>
                </div>

                {/* Role selector — not for self */}
                {!isMe && (
                  <div
                    style={{ display: "flex", alignItems: "center", gap: 6 }}
                  >
                    <select
                      value={u.role}
                      onChange={(e) => handleRoleChange(u.id, e.target.value)}
                      disabled={updating[u.id]}
                      style={{
                        background: "var(--elevated)",
                        border: "1px solid var(--border)",
                        borderRadius: "var(--r-sm)",
                        padding: "5px 10px",
                        color: "var(--t1)",
                        fontSize: 12.5,
                        cursor: "pointer",
                        fontFamily: "inherit",
                        outline: "none",
                        opacity: updating[u.id] ? 0.5 : 1,
                      }}
                    >
                      {ROLES.map((r) => (
                        <option key={r} value={r}>
                          {ROLE_META[r].label}
                        </option>
                      ))}
                    </select>

                    {updating[u.id] && (
                      <svg
                        width={12}
                        height={12}
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="var(--accent)"
                        strokeWidth="2.5"
                        style={{
                          animation: "spin .7s linear infinite",
                          flexShrink: 0,
                        }}
                      >
                        <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83" />
                      </svg>
                    )}
                  </div>
                )}

                {/* Expand permissions */}
                <button
                  className="btn-ico"
                  onClick={() => setSelected(isOpen ? null : u.id)}
                  title="View permissions"
                  style={{ color: isOpen ? "var(--accent)" : "var(--t3)" }}
                >
                  <svg
                    width={13}
                    height={13}
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    style={{
                      transform: isOpen ? "rotate(180deg)" : "none",
                      transition: "transform .2s",
                    }}
                  >
                    <polyline points="6,9 12,15 18,9" />
                  </svg>
                </button>

                {/* Delete */}
                {!isMe && (
                  <button
                    className="btn-ico"
                    onClick={() => handleDelete(u.id, u.username)}
                    title="Delete user"
                    onMouseOver={(e) =>
                      (e.currentTarget.style.color = "var(--red)")
                    }
                    onMouseOut={(e) =>
                      (e.currentTarget.style.color = "var(--t3)")
                    }
                  >
                    <svg
                      width={13}
                      height={13}
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.8"
                    >
                      <polyline points="3 6 5 6 21 6" />
                      <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6M9 6V4h6v2" />
                    </svg>
                  </button>
                )}
              </div>

              {/* Expanded permissions */}
              {isOpen && (
                <div
                  className="a-in"
                  style={{
                    borderTop: "1px solid var(--border)",
                    padding: "10px 14px",
                    background: "var(--elevated)",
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
                    {m.label} Permissions
                  </p>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                    {PERMS[u.role]?.map((p) => (
                      <span
                        key={p}
                        style={{
                          fontSize: 11.5,
                          padding: "3px 9px",
                          borderRadius: 6,
                          background: m.bg,
                          color: m.color,
                        }}
                      >
                        {p}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Info box */}
      <div className="card" style={{ padding: "16px 18px", marginTop: 16 }}>
        <h3 style={{ fontSize: 13, fontWeight: 600, marginBottom: 10 }}>
          How to grant admin access
        </h3>
        <div style={{ fontSize: 12.5, color: "var(--t3)", lineHeight: 1.8 }}>
          <p>
            · Set{" "}
            <code
              style={{
                fontFamily: "'JetBrains Mono',monospace",
                background: "var(--elevated)",
                padding: "1px 5px",
                borderRadius: 4,
                color: "var(--accent-lt)",
              }}
            >
              ADMIN_CODE
            </code>{" "}
            in your{" "}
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
            file
          </p>
          <p>· Share the code with trusted users when they register</p>
          <p>· Or promote any user directly using the role dropdown above</p>
          <p>· Changes take effect on next login</p>
        </div>
      </div>
    </div>
  );
}
