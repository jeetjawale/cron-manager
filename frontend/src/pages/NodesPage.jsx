import { useEffect, useState } from "react";
import {
  getNodes,
  createNode,
  updateNode,
  deleteNode,
  testNode,
  getSshCredentials,
} from "../api";
import {
  EmptyState,
  EntityRow,
  EntityRowCard,
  MetaPill,
  ModalShell,
  Button,
  Badge,
  Input,
} from "../components/AppUI";
import SshCredentialModal from "../components/SshCredentialModal";
import { useToast } from "../context/ToastContext";

function nodeStatus(node) {
  if (node.ssh_credential_id) {
    return {
      tone: "green",
      label: "Ready",
      detail: `Managed credential${node.ssh_credential_name ? `: ${node.ssh_credential_name}` : ""}.`,
    };
  }
  if (node.ssh_key_path) {
    return {
      tone: "green",
      label: "Ready",
      detail: "Identity key configured for SSH access.",
    };
  }
  if (node.password) {
    return {
      tone: "green",
      label: "Ready",
      detail: "Password auth configured for SSH access.",
    };
  }
  return {
    tone: "red",
    label: "Needs credentials",
    detail: "Add a password or identity key before using this node in jobs.",
  };
}

export default function NodesPage() {
  const showToast = useToast();
  const [nodes, setNodes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modal, setModal] = useState(false);
  const [editing, setEditing] = useState(null);
  const [testing, setTesting] = useState({});
  const [credentialModal, setCredentialModal] = useState(false);

  const load = async () => {
    try {
      const res = await getNodes();
      setNodes(res.data);
      setError("");
    } catch (e) {
      setError("Failed to load: " + (e.response?.data?.error || e.message));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    Promise.resolve().then(load);
  }, []);

  const del = async (id) => {
    if (!confirm("Delete node? Any jobs using this node will revert to local connection options."))
      return;
    try {
      await deleteNode(id);
      showToast("Node deleted");
      load();
    } catch (e) {
      showToast("Delete failed: " + (e.response?.data?.error || e.message), "error");
    }
  };

  const ping = async (id) => {
    setTesting((r) => ({ ...r, [id]: true }));
    try {
      const res = await testNode(id);
      if (res.data.status === "success") {
        showToast("Connection successful: " + res.data.message);
      } else {
        showToast("Connection failed: " + res.data.message, "error");
      }
    } catch (e) {
      showToast("Connection test failed: " + (e.response?.data?.error || e.message), "error");
    }
    setTesting((r) => ({ ...r, [id]: false }));
  };

  return (
    <div className="page-stack">
      <div className="hero-panel a-up">
        <div className="page-header" style={{ marginBottom: 0 }}>
          <div>
            <h1 className="page-title">Remote Nodes</h1>
            <p className="page-subtitle">
              Store reusable SSH targets for server jobs and verify connectivity before routing
              production work through them.
            </p>
          </div>
          <div className="page-actions">
            <Button variant="secondary" onClick={() => setCredentialModal(true)}>
              New Credential
            </Button>
            <Button
              variant="primary"
              onClick={() => {
                setEditing(null);
                setModal(true);
              }}
              icon={
                <svg
                  width={12}
                  height={12}
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.5"
                >
                  <rect x="2" y="2" width="20" height="8" rx="2" ry="2" />
                  <rect x="2" y="14" width="20" height="8" rx="2" ry="2" />
                  <line x1="6" y1="6" x2="6.01" y2="6" />
                  <line x1="6" y1="18" x2="6.01" y2="18" />
                </svg>
              }
            >
              New Node
            </Button>
          </div>
        </div>
      </div>

      {error && (
        <div
          style={{
            padding: "9px 12px",
            borderRadius: "var(--r-md)",
            marginBottom: 14,
            background: "var(--red-dim)",
            color: "var(--red)",
            fontSize: 12.5,
            borderLeft: "3px solid var(--red)",
          }}
        >
          {error}
        </div>
      )}

      {loading && (
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          {[1, 2].map((i) => (
            <div key={i} className="skel" style={{ height: 72 }} />
          ))}
        </div>
      )}

      {!loading && !error && !nodes.length && (
        <EmptyState
          icon="🖥"
          title="No remote nodes configured"
          description="Add servers to securely execute remote cron jobs over SSH."
          action={
            <Button
              variant="primary"
              onClick={() => {
                setEditing(null);
                setModal(true);
              }}
            >
              + Add Server Node
            </Button>
          }
        />
      )}

      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        {nodes.map((n, i) => {
          const status = nodeStatus(n);
          return (
            <EntityRowCard key={n.id} delay={i + 1}>
              <EntityRow
                title={n.name}
                meta={
                  <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                      <MetaPill mono>
                        {n.username}@{n.host}:{n.port}
                      </MetaPill>
                      {n.ssh_credential_id ? (
                        <MetaPill tone="green">
                          Managed credential{n.ssh_credential_name ? `: ${n.ssh_credential_name}` : ""}
                        </MetaPill>
                      ) : n.ssh_key_path ? (
                        <MetaPill tone="accent">
                          <svg
                            width={10}
                            height={10}
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="2"
                          >
                            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M16 13H8M16 17H8M10 9H8" />
                          </svg>
                          Identity key
                        </MetaPill>
                      ) : n.password ? (
                        <MetaPill tone="green">
                          <svg
                            width={10}
                            height={10}
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="2"
                          >
                            <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
                            <path d="M7 11V7a5 5 0 0 1 10 0v4" />
                          </svg>
                          Password auth
                        </MetaPill>
                      ) : (
                        <MetaPill tone="red">No auth configured</MetaPill>
                      )}
                      <MetaPill tone={status.tone}>{status.label}</MetaPill>
                    </div>
                    <div style={{ fontSize: 11.5, color: "var(--t3)" }}>{status.detail}</div>
                  </div>
                }
                actions={
                  <>
                    <Button
                      variant="ghost"
                      onClick={() => ping(n.id)}
                      disabled={testing[n.id] || status.tone === "red"}
                      title={status.tone === "red" ? "Add credentials before testing" : "Test Connection"}
                      style={{ color: testing[n.id] ? "var(--accent)" : "var(--t3)" }}
                      icon={
                        testing[n.id] ? (
                          <svg
                            width={13}
                            height={13}
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="2"
                            style={{ animation: "spin .7s linear infinite" }}
                          >
                            <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83" />
                          </svg>
                        ) : (
                          <svg
                            width={13}
                            height={13}
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="1.8"
                          >
                            <path d="M22 12h-4l-3 9L9 3l-3 9H2" />
                          </svg>
                        )
                      }
                    />

                    <Button
                      variant="ghost"
                      onClick={() => {
                        setEditing(n);
                        setModal(true);
                      }}
                      title="Edit"
                      icon={
                        <svg
                          width={13}
                          height={13}
                          viewBox="0 0 24 24"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="1.8"
                        >
                          <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                          <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4z" />
                        </svg>
                      }
                    />

                    <Button
                      variant="ghost"
                      onClick={() => del(n.id)}
                      title="Delete"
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
                  </>
                }
              />
            </EntityRowCard>
          );
        })}
      </div>

      {modal && (
        <NodeModal
          node={editing}
          onClose={() => setModal(false)}
          onSaved={() => {
            setModal(false);
            load();
          }}
        />
      )}
      {credentialModal && (
        <SshCredentialModal onClose={() => setCredentialModal(false)} onSaved={() => load()} />
      )}
    </div>
  );
}

function NodeModal({ node, onClose, onSaved }) {
  const showToast = useToast();
  const [name, setName] = useState(node?.name || "");
  const [host, setHost] = useState(node?.host || "");
  const [port, setPort] = useState(node?.port || 22);
  const [username, setUsername] = useState(node?.username || "root");
  const [sshKeyPath, setSshKeyPath] = useState(node?.ssh_key_path || "");
  const [sshCredentialId, setSshCredentialId] = useState(node?.ssh_credential_id || "");
  const [credentials, setCredentials] = useState([]);
  const [credentialModal, setCredentialModal] = useState(false);

  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");

  useEffect(() => {
    getSshCredentials()
      .then((res) => setCredentials(res.data))
      .catch(() => setCredentials([]));
  }, []);

  const validateHost = (value) => {
    const trimmed = value.trim();
    if (!trimmed) return "Host is required.";
    if (/\s/.test(trimmed)) return "Host must not contain spaces.";
    if (trimmed.includes("://")) return "Enter only a hostname or IP, not a URL.";
    if (trimmed.includes("/")) return "Host must not contain path segments.";
    if (trimmed.includes("@")) return "Host must not include a username.";
    return "";
  };

  const save = async () => {
    if (!name.trim() || !host.trim() || !username.trim()) {
      setFormError("Name, host, and username are required.");
      return;
    }
    const hostError = validateHost(host);
    if (hostError) {
      setFormError(hostError);
      return;
    }
    if (!sshCredentialId && !sshKeyPath.trim()) {
      setFormError("Select a managed SSH credential or enter an SSH private key path.");
      return;
    }
    setFormError("");
    setSaving(true);
    try {
      const data = {
        name,
        host,
        port: Number(port),
        username,
        password: "",
        ssh_key_path: sshKeyPath,
        ssh_credential_id: sshCredentialId || null,
      };
      node ? await updateNode(node.id, data) : await createNode(data);
      showToast(node ? "Node updated" : "Node created");
      onSaved();
    } catch (e) {
      setFormError(e.response?.data?.error || e.message);
      showToast("Save failed", "error");
      setSaving(false);
    }
  };

  return (
    <ModalShell
      title={node ? "Edit Remote Node" : "New Remote Node"}
      subtitle="Secure credentials for remote SSH execution"
      onClose={onClose}
      maxWidth={480}
      footer={(close) => (
        <>
          <Button variant="secondary" onClick={close}>
            Cancel
          </Button>
          <Button variant="primary" onClick={save} disabled={saving} style={{ minWidth: 100 }}>
            {saving ? "Saving…" : node ? "Save Changes" : "Create Node"}
          </Button>
        </>
      )}
    >
      {formError && <div className="result-banner error">{formError}</div>}
      <div>
        <label className="lbl">Friendly Name</label>
        <input
          className="inp"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Production Web Server"
        />
      </div>

      <div className="modal-grid-2">
        <div style={{ flex: 2 }}>
          <label className="lbl">Host / IP</label>
          <input
            className="inp"
            value={host}
            onChange={(e) => setHost(e.target.value)}
            placeholder="192.168.1.50"
          />
          <p className="form-hint">
            Use a raw hostname or IP like `prod-web-1`, `10.0.0.15`, or `example.internal`.
          </p>
        </div>
        <div style={{ flex: 1 }}>
          <label className="lbl">Port</label>
          <input
            type="number"
            className="inp"
            value={port}
            onChange={(e) => setPort(e.target.value)}
            placeholder="22"
          />
        </div>
      </div>

      <div>
        <label className="lbl">SSH Username</label>
        <input
          className="inp"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          placeholder="root"
        />
      </div>

      <div className="auth-panel">
        <div className="result-banner info" style={{ marginBottom: 10 }}>
          Managed SSH credentials are recommended for deployed environments. Legacy server-side key
          paths still work where allowed.
        </div>
        <div>
          <label className="lbl">Managed SSH Credential</label>
          <div style={{ display: "flex", gap: 8 }}>
            <select
              className="inp"
              value={sshCredentialId}
              onChange={(e) => setSshCredentialId(e.target.value)}
              style={{ flex: 1 }}
            >
              <option value="">Select a credential…</option>
              {credentials.map((credential) => (
                <option key={credential.id} value={credential.id}>
                  {credential.name} ({credential.fingerprint})
                </option>
              ))}
            </select>
            <button type="button" className="btn btn-g" onClick={() => setCredentialModal(true)}>
              New
            </button>
          </div>
          <p className="form-hint">
            Paste the private key into CronManager once, then reuse it safely across nodes and SSH
            jobs.
          </p>
        </div>

        <div>
          <label className="lbl">Legacy SSH Private Key Absolute Path</label>
          <input
            className="inp"
            value={sshKeyPath}
            onChange={(e) => setSshKeyPath(e.target.value)}
            placeholder="/home/user/.ssh/id_rsa"
          />
          <p className="form-hint">
            Optional fallback for existing self-hosted setups where the backend already has access
            to a key file.
          </p>
        </div>
      </div>
      {credentialModal && (
        <SshCredentialModal
          onClose={() => setCredentialModal(false)}
          onSaved={(credential) => {
            setCredentials((current) => [credential, ...current]);
            setSshCredentialId(String(credential.id));
          }}
        />
      )}
    </ModalShell>
  );
}
