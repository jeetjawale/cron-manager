import { useEffect, useState, useCallback } from "react";
import {
  createInvite,
  deleteUser,
  getInvites,
  getUsers,
  issueUserPasswordReset,
  revokeInvite,
  updateUserRole,
} from "../api";
import { useAuth } from "../context/useAuth";
import { formatLocalDate, formatLocalDateTime } from "../lib/time";
import { useToast } from "../context/ToastContext";
import { Badge, Button, Input } from "../components/AppUI";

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
  user: ["View own jobs", "Create/edit jobs", "Delete own jobs", "Pipelines", "Webhooks"],
};

export default function UsersPage() {
  const { user: me, can } = useAuth();
  const showToast = useToast();
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [updating, setUpdating] = useState({});
  const [selected, setSelected] = useState(null);
  const [invites, setInvites] = useState([]);
  const [inviteForm, setInviteForm] = useState({ role: "user", expires_hours: 72, email: "" });
  const [inviteToken, setInviteToken] = useState("");

  const load = useCallback(async () => {
    try {
      const [usersRes, invitesRes] = await Promise.all([getUsers(), getInvites()]);
      setUsers(usersRes.data);
      setInvites(invitesRes.data);
      setError("");
    } catch (e) {
      const msg = "Failed to load users: " + (e.response?.data?.error || e.message);
      setError(msg);
      showToast(msg, "error");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    Promise.resolve().then(load);
  }, [load]);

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
      showToast(`User role updated to ${newRole}`);
      setUsers((us) => us.map((u) => (u.id === uid ? { ...u, role: newRole } : u)));
    } catch (e) {
      showToast(e.response?.data?.error || e.message, "error");
    }
    setUpdating((u) => ({ ...u, [uid]: false }));
  };

  const handleDelete = async (uid, username) => {
    if (username === me) {
      showToast("Can't delete yourself", "error");
      return;
    }
    if (
      !confirm(
        `Delete user "${username}"? Their jobs, pipelines, and nodes will transfer to you.`,
      )
    )
      return;
    try {
      await deleteUser(uid);
      showToast(`User "${username}" deleted`);
      load();
    } catch (e) {
      showToast(e.response?.data?.error || e.message, "error");
    }
  };

  const counts = ROLES.reduce(
    (a, r) => ({
      ...a,
      [r]: users.filter((u) => u.role === r).length,
    }),
    {},
  );

  const handleInviteCreate = async () => {
    try {
      const r = await createInvite(inviteForm);
      setInviteToken(r.data.token);
      showToast("Invite created successfully");
      load();
    } catch (e) {
      showToast(e.response?.data?.error || e.message, "error");
    }
  };

  const handleInviteRevoke = async (id) => {
    try {
      await revokeInvite(id);
      showToast("Invite revoked");
      load();
    } catch (e) {
      showToast(e.response?.data?.error || e.message, "error");
    }
  };

  const handlePasswordReset = async (uid, username) => {
    try {
      const r = await issueUserPasswordReset(uid);
      const tokenMsg = r.data.reset_token ? ` Reset token generated.` : "";
      showToast(`Password reset issued for ${username}.${tokenMsg}`);
      if (r.data.reset_token) {
        setInviteToken(r.data.reset_token); // Reuse invite token box for display
      }
    } catch (e) {
      showToast(e.response?.data?.error || e.message, "error");
    }
  };

  return (
    <div className="page-stack">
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

      <div className="hero-panel a-up">
        <div className="page-header" style={{ marginBottom: 0 }}>
          <div>
            <h1 className="page-title">Users</h1>
            <p className="page-subtitle">
              {users.length} members across the workspace. Manage roles, team invites, and the
              permission model from one place.
            </p>
          </div>
        </div>
      </div>

      <div className="metrics-grid a-up">
        {ROLES.map((r) => {
          const m = ROLE_META[r];
          return (
            <div key={r} className="metric-card">
              <div className="metric-kicker">{m.label}</div>
              <div className="metric-value" style={{ color: m.color }}>
                {counts[r] || 0}
              </div>
              <div className="metric-meta">{m.desc}</div>
            </div>
          );
        })}
      </div>

      {/* Permission matrix */}
      <div className="card section-card a-up d1">
        <div className="section-header">
          <p className="section-title">Role Permissions</p>
        </div>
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
                  <span style={{ fontSize: 12.5, fontWeight: 600, color: m.color }}>{m.label}</span>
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

      <div className="card section-card a-up d2">
        <h3 style={{ fontSize: 13, fontWeight: 600, marginBottom: 10 }}>Team Invites</h3>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1.2fr .8fr .8fr auto",
            gap: 8,
            alignItems: "end",
            marginBottom: 12,
          }}
        >
          <Input
            label="Email / note"
            value={inviteForm.email}
            onChange={(e) => setInviteForm((f) => ({ ...f, email: e.target.value }))}
            placeholder="optional label"
          />
          <div>
            <label className="lbl">Role</label>
            <select
              className="inp"
              value={inviteForm.role}
              onChange={(e) => setInviteForm((f) => ({ ...f, role: e.target.value }))}
            >
              {ROLES.map((r) => (
                <option key={r} value={r}>
                  {ROLE_META[r].label}
                </option>
              ))}
            </select>
          </div>
          <Input
            label="Expires (h)"
            type="number"
            min="1"
            value={inviteForm.expires_hours}
            onChange={(e) =>
              setInviteForm((f) => ({ ...f, expires_hours: Number(e.target.value || 72) }))
            }
          />
          <Button variant="primary" onClick={handleInviteCreate}>
            Create Invite
          </Button>
        </div>
        {inviteToken && (
          <div
            style={{
              padding: "9px 12px",
              borderRadius: "var(--r-md)",
              background: "var(--elevated)",
              marginBottom: 12,
            }}
          >
            <div style={{ fontSize: 11, color: "var(--t3)", marginBottom: 4 }}>
              Copy this token now
            </div>
            <div
              style={{
                fontFamily: "'JetBrains Mono',monospace",
                fontSize: 11.5,
                color: "var(--accent-lt)",
                wordBreak: "break-all",
              }}
            >
              {inviteToken}
            </div>
          </div>
        )}
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          {invites.length === 0 && <p style={{ fontSize: 12.5, color: "var(--t3)" }}>No active invites</p>}
          {invites.map((invite) => (
            <div
              key={invite.id}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 10,
                padding: "9px 10px",
                borderRadius: "var(--r-md)",
                background: "var(--elevated)",
              }}
            >
              <Badge variant={ROLE_META[invite.role]?.label.toLowerCase() === "admin" ? "accent" : ROLE_META[invite.role]?.label.toLowerCase() === "manager" ? "amber" : "green"}>
                {invite.role}
              </Badge>
              <span style={{ fontSize: 12.5, color: "var(--t2)" }}>
                {invite.email || invite.note || "Unlabeled invite"}
              </span>
              <span style={{ marginLeft: "auto", fontSize: 11.5, color: "var(--t3)" }}>
                expires {formatLocalDateTime(invite.expires_at)}
              </span>
              <Button variant="ghost" onClick={() => handleInviteRevoke(invite.id)} title="Revoke invite" icon={<span>✕</span>} />
            </div>
          ))}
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
                    <span style={{ fontWeight: 500, fontSize: 13.5 }}>{u.username}</span>
                    {isMe && <span className="badge b-gray">you</span>}
                    <Badge variant={u.role === "admin" ? "accent" : u.role === "manager" ? "amber" : "green"}>
                      {m.label}
                    </Badge>
                  </div>
                  <div style={{ fontSize: 11.5, color: "var(--t3)" }}>
                    Joined{" "}
                    {formatLocalDate(u.created_at, {
                      month: "short",
                      day: "numeric",
                      year: "numeric",
                    })}
                  </div>
                </div>

                {/* Role selector — not for self */}
                {!isMe && (
                  <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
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
                <Button
                  variant="ghost"
                  onClick={() => setSelected(isOpen ? null : u.id)}
                  title="View permissions"
                  style={{ color: isOpen ? "var(--accent)" : "var(--t3)" }}
                  icon={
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
                  }
                />

                {/* Password reset */}
                {!isMe && (
                  <Button
                    variant="ghost"
                    onClick={() => handlePasswordReset(u.id, u.username)}
                    title="Issue password reset"
                    icon={
                      <svg
                        width={13}
                        height={13}
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="1.8"
                      >
                        <path d="M12 3a5 5 0 0 0-5 5v2" />
                        <path d="M8 11h8a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2Z" />
                        <path d="M12 15v2" />
                      </svg>
                    }
                  />
                )}

                {/* Delete */}
                {!isMe && (
                  <Button
                    variant="ghost"
                    onClick={() => handleDelete(u.id, u.username)}
                    title="Delete user"
                    className="btn-danger-hover"
                    icon={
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
                    }
                  />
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
                      <Badge key={p} variant={u.role === "admin" ? "accent" : u.role === "manager" ? "amber" : "green"}>
                        {p}
                      </Badge>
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
        <h3 style={{ fontSize: 13, fontWeight: 600, marginBottom: 10 }}>Access model</h3>
        <div style={{ fontSize: 12.5, color: "var(--t3)", lineHeight: 1.8 }}>
          <p>· Initial admin setup now requires an explicit bootstrap token</p>
          <p>· Elevated access should be granted by invite or role change</p>
          <p>· Or promote any user directly using the role dropdown above</p>
          <p>· Admins can issue password reset tokens for users from this page</p>
          <p>· Changes take effect on next login</p>
        </div>
      </div>
    </div>
  );
}
