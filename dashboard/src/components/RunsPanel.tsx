import { useCallback, useEffect, useState } from "react";
import type { User } from "firebase/auth";

import { formatTimestamp, listRuns, type RunSummary } from "../lib/portal-api";

export function RunsPanel({
  user,
  onSelect,
}: {
  user: User;
  onSelect: (runId: string) => void;
}) {
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [cursor, setCursor] = useState<string | undefined>();
  const [nextCursor, setNextCursor] = useState<string | undefined>();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(
    async (pageCursor?: string, append = false) => {
      setError(null);
      setBusy(true);
      try {
        const token = await user.getIdToken();
        const data = await listRuns(token, pageCursor);
        setRuns((prev) => (append ? [...prev, ...data.runs] : data.runs));
        setNextCursor(data.next_cursor);
        setCursor(pageCursor);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load runs");
      } finally {
        setBusy(false);
      }
    },
    [user],
  );

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <section className="panel">
      <h2>Runs</h2>
      <p className="muted">Agent runs ingested with your API keys.</p>

      {runs.length === 0 && !busy && !error && (
        <p className="muted">No runs yet. Use the Python SDK with your <code>dra_live_…</code> key.</p>
      )}

      {runs.length > 0 && (
        <ul className="run-list">
          {runs.map((run) => (
            <li key={run.run_id}>
              <button
                type="button"
                className="run-row"
                onClick={() => onSelect(run.run_id)}
              >
                <span className="run-main">
                  <strong>{run.agent ?? "unknown agent"}</strong>
                  <span className="muted mono">{run.run_id}</span>
                </span>
                <span className="run-meta">
                  <span>{formatTimestamp(run.sealed_at)}</span>
                  <span>{run.step_count ?? 0} steps</span>
                  {run.verified && <span className="badge ok">verified</span>}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}

      {nextCursor && nextCursor !== cursor && (
        <div className="actions">
          <button type="button" disabled={busy} onClick={() => void load(nextCursor, true)}>
            Load more
          </button>
        </div>
      )}

      {error && <p className="error">{error}</p>}
    </section>
  );
}
