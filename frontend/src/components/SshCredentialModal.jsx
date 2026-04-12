import { useState } from "react";
import { createSshCredential } from "../api";
import { ModalShell } from "./AppUI";

export default function SshCredentialModal({ onClose, onSaved }) {
  const [name, setName] = useState("");
  const [privateKey, setPrivateKey] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const save = async () => {
    if (!name.trim() || !privateKey.trim()) {
      setError("Name and private key are required.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      const res = await createSshCredential({
        name: name.trim(),
        private_key: privateKey,
      });
      onSaved?.(res.data);
      onClose?.();
    } catch (e) {
      setError(e.response?.data?.error || e.message);
      setSaving(false);
    }
  };

  return (
    <ModalShell
      title="New SSH Credential"
      subtitle="Paste a private key once and reuse it across nodes and SSH jobs."
      onClose={onClose}
      maxWidth={560}
      footer={() => (
        <>
          <button className="btn btn-g" onClick={onClose}>Cancel</button>
          <button className="btn btn-p" onClick={save} disabled={saving} style={{ minWidth: 110 }}>
            {saving ? "Saving…" : "Save Credential"}
          </button>
        </>
      )}
    >
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        {error && <div className="result-banner error">{error}</div>}
        <div className="result-banner info">
          The private key is encrypted at rest and is never shown again after creation.
        </div>
        <div>
          <label className="lbl">Credential Name</label>
          <input
            className="inp"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Production deploy key"
          />
        </div>
        <div>
          <label className="lbl">Private Key</label>
          <textarea
            className="inp mono"
            value={privateKey}
            onChange={(e) => setPrivateKey(e.target.value)}
            placeholder="Paste your SSH private key here. It will be encrypted and never shown again."
            style={{ minHeight: 220, resize: "vertical", lineHeight: 1.45 }}
          />
        </div>
      </div>
    </ModalShell>
  );
}
