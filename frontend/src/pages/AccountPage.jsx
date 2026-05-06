import { useState, useEffect } from "react";
import { useAuth } from "../context/useAuth";
import {
  changePassword,
  createApiKey,
  getApiKeys,
  getNotificationSettings,
  getSessions,
  revokeApiKey,
  revokeSession,
  updateNotificationSettings,
} from "../api";
import { EmptyState, Badge, Button, Input } from "../components/AppUI";
import { formatLocalDateTime } from "../lib/time";
import { useToast } from "../context/ToastContext";

export default function AccountPage() {
  const { user, role, logout } = useAuth();
  const showToast = useToast();

  const [form, setForm] = useState({ email: "", telegram_chat_id: "" });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [passwordForm, setPasswordForm] = useState({ current_password: "", new_password: "" });
  const [apiKeys, setApiKeys] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [newApiKey, setNewApiKey] = useState("");
  const [apiKeyName, setApiKeyName] = useState("");

  useEffect(() => {
    Promise.all([getNotificationSettings(), getApiKeys(), getSessions()])
      .then(([settingsRes, keysRes, sessionsRes]) => {
        setForm({
          email: settingsRes.data.email || "",
          telegram_chat_id: settingsRes.data.telegram_chat_id || "",
        });
        setApiKeys(keysRes.data || []);
        setSessions(sessionsRes.data || []);
      })
      .catch(() => showToast("Failed to load settings", "error"))
      .finally(() => setLoading(false));
  }, [showToast]);

  const handleSave = async () => {
    setSaving(true);
    try {
      await updateNotificationSettings(form);
      showToast("Notification settings saved");
    } catch (e) {
      showToast(e.response?.data?.error || "Failed to save", "error");
    }
    setSaving(false);
  };

  const reloadSecurity = async () => {
    try {
      const [keysRes, sessionsRes] = await Promise.all([getApiKeys(), getSessions()]);
      setApiKeys(keysRes.data || []);
      setSessions(sessionsRes.data || []);
    } catch (e) {
      showToast("Failed to refresh security settings", "error");
    }
  };

  const handlePasswordChange = async () => {
    try {
      const response = await changePassword(passwordForm);
      setPasswordForm({ current_password: "", new_password: "" });
      if (response.data?.reauth_required) {
        showToast("Password updated. Please sign in again.");
        await logout();
        return;
      }
      showToast("Password updated successfully");
    } catch (e) {
      showToast(e.response?.data?.error || "Failed to update password", "error");
    }
  };

  const handleCreateApiKey = async () => {
    try {
      const r = await createApiKey({ name: apiKeyName || "CLI key" });
      setNewApiKey(r.data.api_key || "");
      setApiKeyName("");
      showToast("API key created");
      await reloadSecurity();
    } catch (e) {
      showToast(e.response?.data?.error || "Failed to create API key", "error");
    }
  };

  return (
    <div className="page-stack">
      <div className="hero-panel a-up">
        <div className="page-header" style={{ marginBottom: 0 }}>
          <div>
            <h1 className="page-title">Account</h1>
            <p className="page-subtitle">
              Manage your personal notification channels, security posture, API keys, and active
              sessions.
            </p>
          </div>
        </div>
      </div>

      <div
        className="card section-card a-up d1"
        style={{ display: "flex", alignItems: "center", gap: 16 }}
      >
        <div
          style={{
            width: 40,
            height: 40,
            borderRadius: "50%",
            background: "var(--accent-dim)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontSize: 16,
            fontWeight: 700,
            color: "var(--accent-lt)",
            flexShrink: 0,
          }}
        >
          {user?.[0]?.toUpperCase()}
        </div>
        <div>
          <p style={{ fontWeight: 600, fontSize: 14 }}>{user}</p>
          <p style={{ fontSize: 11.5, color: "var(--t3)", marginTop: 2 }}>
            <Badge variant={role === "admin" ? "accent" : role === "manager" ? "amber" : "green"}>
              {role}
            </Badge>
          </p>
        </div>
      </div>

      <div className="card section-card a-up d2">
        <div className="section-header">
          <h2 className="section-title">Notification Channels</h2>
        </div>
        <p style={{ fontSize: 12.5, color: "var(--t3)", marginBottom: 20, lineHeight: 1.6 }}>
          When a job you own fails or recovers, alerts are sent here. Leave blank to use the system
          default (configured by admin).
        </p>

        {loading ? (
          <div className="skel" style={{ height: 160 }} />
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
            <Input
              label="Email address"
              type="email"
              placeholder="you@example.com"
              value={form.email}
              onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
            />

            <Input
              label="Telegram Chat ID"
              placeholder="e.g. 123456789"
              value={form.telegram_chat_id}
              onChange={(e) => setForm((f) => ({ ...f, telegram_chat_id: e.target.value }))}
            />

            <Button variant="primary" onClick={handleSave} loading={saving} style={{ width: 100 }}>
              Save
            </Button>
          </div>
        )}
      </div>

      <div className="card section-card a-up d3">
        <div className="section-header">
          <h2 className="section-title">Password</h2>
        </div>
        <p style={{ fontSize: 12.5, color: "var(--t3)", marginBottom: 16 }}>
          Updating your password revokes existing sessions and sends you back to login.
        </p>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr 1fr auto",
            gap: 10,
            alignItems: "flex-end",
          }}
        >
          <Input
            label="Current password"
            type="password"
            value={passwordForm.current_password}
            onChange={(e) =>
              setPasswordForm((f) => ({ ...f, current_password: e.target.value }))
            }
          />
          <Input
            label="New password"
            type="password"
            value={passwordForm.new_password}
            onChange={(e) => setPasswordForm((f) => ({ ...f, new_password: e.target.value }))}
          />
          <Button variant="secondary" onClick={handlePasswordChange}>
            Update
          </Button>
        </div>
      </div>

      <div className="card section-card a-up d4">
        <div className="section-header">
          <h2 className="section-title">API Keys</h2>
        </div>
        <p style={{ fontSize: 12.5, color: "var(--t3)", marginBottom: 16 }}>
          Use API keys for scripts, CI, and machine access. Each key is only shown once when
          created.
        </p>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr auto",
            gap: 10,
            alignItems: "flex-end",
            marginBottom: 12,
          }}
        >
          <Input
            label="Key name"
            placeholder="e.g. CI/CD Pipeline"
            value={apiKeyName}
            onChange={(e) => setApiKeyName(e.target.value)}
          />
          <Button variant="primary" onClick={handleCreateApiKey}>
            Create key
          </Button>
        </div>
        {newApiKey && (
          <div
            style={{
              padding: "8px 10px",
              borderRadius: "var(--r-md)",
              background: "var(--elevated)",
              color: "var(--accent-lt)",
              fontFamily: "'JetBrains Mono',monospace",
              fontSize: 11.5,
              marginBottom: 12,
              wordBreak: "break-all",
              border: "1px solid var(--border-hi)",
            }}
          >
            <div style={{ fontSize: 10, textTransform: "uppercase", marginBottom: 4 }}>
              Generated API Key
            </div>
            {newApiKey}
          </div>
        )}
        {apiKeys.length ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {apiKeys.map((key) => (
              <div
                key={key.id}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 10,
                  padding: "9px 10px",
                  borderRadius: "var(--r-md)",
                  background: "var(--elevated)",
                  border: "1px solid var(--border)",
                }}
              >
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 12.5, fontWeight: 600 }}>{key.name}</div>
                  <div style={{ fontSize: 11.5, color: "var(--t3)" }}>
                    {key.key_prefix}… · created {formatLocalDateTime(key.created_at)}
                  </div>
                </div>
                <Button
                  variant="ghost"
                  onClick={async () => {
                    await revokeApiKey(key.id);
                    reloadSecurity();
                    showToast("API key revoked");
                  }}
                  title="Revoke key"
                  icon={<span>✕</span>}
                />
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            icon="🔑"
            title="No API keys yet"
            description="Create a dedicated machine key when you need scripts or CI to call the API without interactive login."
          />
        )}
      </div>

      <div className="card section-card a-up d5">
        <div className="section-header">
          <h2 className="section-title">Sessions</h2>
        </div>
        <p style={{ fontSize: 12.5, color: "var(--t3)", marginBottom: 16 }}>
          Revoke refresh-token sessions you no longer trust.
        </p>
        {sessions.length ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {sessions.map((session) => (
              <div
                key={session.id}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 10,
                  padding: "9px 10px",
                  borderRadius: "var(--r-md)",
                  background: "var(--elevated)",
                  border: "1px solid var(--border)",
                }}
              >
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 12.5, fontWeight: 600 }}>Session #{session.id}</div>
                  <div style={{ fontSize: 11.5, color: "var(--t3)" }}>
                    created {formatLocalDateTime(session.created_at)}
                  </div>
                </div>
                {!session.revoked_at && (
                  <Button
                    variant="ghost"
                    onClick={async () => {
                      await revokeSession(session.id);
                      reloadSecurity();
                      showToast("Session revoked");
                    }}
                    title="Revoke session"
                    icon={<span>✕</span>}
                  />
                )}
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            icon="🛡"
            title="No active sessions"
            description="Trusted browser and device sessions appear here so you can revoke them when needed."
          />
        )}
      </div>

      <div
        className="card section-card a-up d6"
        style={{
          marginTop: 16,
          fontSize: 12.5,
          color: "var(--t3)",
          lineHeight: 1.7,
        }}
      >
        <strong style={{ color: "var(--t2)" }}>How notifications work</strong>
        <br />
        Enable <em>Notify on failure</em> or <em>Notify on recovery</em> on any job to receive
        alerts. If you have contact details set above, alerts go directly to you. If not, they
        fallback to the server-wide address configured by the admin.
      </div>
    </div>
  );
}
