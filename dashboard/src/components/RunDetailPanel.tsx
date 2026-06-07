import { useEffect, useState } from "react";
import type { User } from "firebase/auth";

import { MerkleTreePanel } from "./MerkleTreePanel";
import {
  downloadRunReceiptPdf,
  formatTimestamp,
  getRunReceipt,
  type RunReceipt,
} from "../lib/portal-api";
import { analyzeSteps, type StepIntegrity } from "../lib/integrity";

function stripMarkdown(text: string) {
  return text.replace(/\*\*/g, "");
}

function Check({ ok, label }: { ok?: boolean | null; label: string }) {
  if (ok == null) {
    return (
      <li>
        <span className="badge muted">{label}: n/a</span>
      </li>
    );
  }
  return (
    <li>
      <span className={`badge ${ok ? "ok" : "bad"}`}>
        {label}: {ok ? "pass" : "fail"}
      </span>
    </li>
  );
}

export function RunDetailPanel({
  user,
  runId,
  onBack,
}: {
  user: User;
  runId: string;
  onBack: () => void;
}) {
  const [receipt, setReceipt] = useState<RunReceipt | null>(null);
  const [stepChecks, setStepChecks] = useState<StepIntegrity[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      setError(null);
      setBusy(true);
      try {
        const token = await user.getIdToken();
        const data = await getRunReceipt(token, runId);
        if (!cancelled) {
          setReceipt(data);
          setStepChecks(await analyzeSteps(data.steps ?? []));
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load run");
        }
      } finally {
        if (!cancelled) setBusy(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [user, runId]);

  async function onDownloadPdf() {
    setError(null);
    setBusy(true);
    try {
      const token = await user.getIdToken();
      await downloadRunReceiptPdf(token, runId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "PDF download failed");
    } finally {
      setBusy(false);
    }
  }

  const v = receipt?.verification;

  return (
    <main className="page wide">
      <header className="top">
        <div>
          <button type="button" className="linkish" onClick={onBack}>
            ← Runs
          </button>
          <h1>{receipt?.agent ?? runId}</h1>
          <p className="muted mono">{runId}</p>
        </div>
        <button type="button" disabled={busy || !receipt} onClick={() => void onDownloadPdf()}>
          Download PDF
        </button>
      </header>

      {busy && !receipt && <p className="muted">Loading…</p>}

      {receipt && (
        <>
          <section className="panel">
            <h2>Summary</h2>
            <dl className="meta grid">
              <div>
                <dt>Sealed</dt>
                <dd>{formatTimestamp(receipt.sealed_at)}</dd>
              </div>
              <div>
                <dt>Steps</dt>
                <dd>{receipt.steps?.length ?? 0}</dd>
              </div>
              <div className="span2">
                <dt>Merkle root</dt>
                <dd className="mono">{receipt.merkle_root ?? "—"}</dd>
              </div>
            </dl>
          </section>

          <section className="panel">
            <h2>Verification</h2>
            <ul className="checks">
              <Check ok={v?.chain_ok} label="Hash chain" />
              <Check ok={v?.hashes_ok} label="Step hashes" />
              <Check ok={v?.merkle_ok} label="Merkle root" />
              <Check ok={v?.signature_ok} label="KMS signature" />
            </ul>
            {v?.overall != null && (
              <p className={v.overall ? "ok-text" : "error"}>
                {v.overall ? "Receipt integrity verified." : "Receipt verification failed."}
              </p>
            )}
          </section>

          <MerkleTreePanel receipt={receipt} />

          <section className="panel">
            <h2>Timeline</h2>
            <ol className="timeline">
              {(receipt.timeline ?? []).map((line) => (
                <li key={line}>{stripMarkdown(line)}</li>
              ))}
            </ol>
          </section>

          {(receipt.steps?.length ?? 0) > 0 && (
            <section className="panel">
              <h2>Hash chain</h2>
              <ul className="chain-list">
                {receipt.steps!.map((step, i) => {
                  const check = stepChecks[i];
                  const stepOk = check ? check.hashOk && check.linkOk : undefined;
                  return (
                    <li key={step.id ?? i} className={stepOk === false ? "chain-bad" : undefined}>
                      <div className="chain-head">
                        <strong>{step.tool ?? step.id}</strong>
                        {step.error && <span className="badge bad">error</span>}
                        {check && (
                          <>
                            {!check.linkOk && <span className="badge bad">link</span>}
                            {!check.hashOk && <span className="badge bad">hash</span>}
                            {check.linkOk && check.hashOk && (
                              <span className="badge ok">ok</span>
                            )}
                          </>
                        )}
                      </div>
                      <div className="mono small">
                        hash: {step.hash?.slice(0, 16)}…
                      </div>
                      <div className="mono small muted">
                        prev:{" "}
                        {step.prev_hash ? `${step.prev_hash.slice(0, 16)}…` : "null (genesis)"}
                      </div>
                    </li>
                  );
                })}
              </ul>
            </section>
          )}
        </>
      )}

      {error && <p className="error">{error}</p>}
    </main>
  );
}
