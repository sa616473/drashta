import { useCallback, useEffect, useState } from "react";
import type { User } from "firebase/auth";

import {
  createApiKey,
  listApiKeys,
  revokeApiKey,
  type ApiKeyRecord,
  type CreateKeyResponse,
} from "../lib/portal-api";

export function ApiKeysPanel({ user }: { user: User }) {
  const [keys, setKeys] = useState<ApiKeyRecord[]>([]);
  const [label, setLabel] = useState("default");
  const [newKey, setNewKey] = useState<CreateKeyResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    const token = await user.getIdToken();
    const data = await listApiKeys(token);
    setKeys(data.keys.filter((k) => !k.revoked));
  }, [user]);

  useEffect(() => {
    void refresh().catch((err) => {
      setError(err instanceof Error ? err.message : "Failed to load keys");
    });
  }, [refresh]);

  async function onCreate() {
    setError(null);
    setBusy(true);
    setNewKey(null);
    try {
      const token = await user.getIdToken();
      const created = await createApiKey(token, label);
      setNewKey(created);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Create failed");
    } finally {
      setBusy(false);
    }
  }

  async function onRevoke(keyId: string) {
    setError(null);
    setBusy(true);
    try {
      const token = await user.getIdToken();
      await revokeApiKey(token, keyId);
      if (newKey?.key_id === keyId) setNewKey(null);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Revoke failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel">
      <h2>API keys</h2>
      <p className="muted">
        Use in the Python SDK as <code>X-Drashta-Key</code> (not your Firebase login token).
      </p>

      <div className="form inline">
        <label>
          Label
          <input value={label} onChange={(e) => setLabel(e.target.value)} />
        </label>
        <button type="button" disabled={busy} onClick={() => void onCreate()}>
          Create key
        </button>
      </div>

      {newKey && (
        <div className="key-reveal">
          <p className="warn">Copy now — shown once:</p>
          <code className="mono block">{newKey.key}</code>
        </div>
      )}

      {keys.length > 0 && (
        <ul className="key-list">
          {keys.map((k) => (
            <li key={k.key_id}>
              <span>
                <strong>{k.label}</strong>{" "}
                <span className="muted">{k.prefix ?? k.key_id}</span>
              </span>
              <button type="button" disabled={busy} onClick={() => void onRevoke(k.key_id)}>
                Revoke
              </button>
            </li>
          ))}
        </ul>
      )}

      {error && <p className="error">{error}</p>}
    </section>
  );
}
