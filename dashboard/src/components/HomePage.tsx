import { Link } from "react-router-dom";

const STATUS = [
  { component: "SDK + tests", status: "In repo", note: "pip install -e ." },
  { component: "Ingest + storage + receipt API", status: "Deployed", note: "Terraform on AWS" },
  { component: "Developer portal", status: "Shipped", note: "API keys, runs, Merkle tree, PDF" },
];

export function HomePage() {
  return (
    <div className="home">
      <section className="hero">
        <p className="eyebrow">Tamper-evident audit trails for AI agents</p>
        <h1>Prove what your agent did</h1>
        <p className="hero-lead">
          When an agent runs in a sensitive context, you can prove what it did — for
          compliance, legal questions, and customer trust — not a black box.
        </p>
        <div className="hero-actions">
          <Link to="/signup" className="btn btn-primary btn-lg">
            Get started free
          </Link>
          <Link to="/signin" className="btn btn-secondary btn-lg">
            Sign in
          </Link>
        </div>
      </section>

      <section className="home-section" id="how-it-works">
        <h2>How it works</h2>
        <p>
          <strong>Drashta.observe</strong> plus <strong>intercept(tool, run)</strong>, or{" "}
          <code>async with Drashta(...).instrument(agent) as run:</code> to wrap an
          object&apos;s public callables and restore them after <strong>seal()</strong>.
          Each tool call becomes a hashed step on a <strong>Run</strong>.{" "}
          <strong>seal()</strong> builds a receipt (hash chain + Merkle root), returns it,
          and schedules <strong>Emitter.flush</strong> in the background so the agent
          does not wait on the network.
        </p>
        <p>
          Ingest stores the run in <strong>S3</strong> (Object Lock) and indexes it in{" "}
          <strong>DynamoDB</strong>. The receipt API serves JSON verification and a{" "}
          <strong>PDF</strong> auditors can read.
        </p>

        <div className="flow-diagram">
          <div className="flow-step">
            <span className="flow-num">1</span>
            <strong>Agent runs</strong>
            <span className="muted">Tool calls intercepted</span>
          </div>
          <div className="flow-arrow">→</div>
          <div className="flow-step">
            <span className="flow-num">2</span>
            <strong>Steps hashed</strong>
            <span className="muted">Chain + Merkle root</span>
          </div>
          <div className="flow-arrow">→</div>
          <div className="flow-step">
            <span className="flow-num">3</span>
            <strong>Stored immutably</strong>
            <span className="muted">S3 + DynamoDB</span>
          </div>
          <div className="flow-arrow">→</div>
          <div className="flow-step">
            <span className="flow-num">4</span>
            <strong>Receipt</strong>
            <span className="muted">JSON + PDF verify</span>
          </div>
        </div>
      </section>

      <section className="home-section">
        <h2>Quickstart</h2>
        <p className="muted">Install the SDK, create an API key in the portal, and observe a run.</p>

        <div className="code-block">
          <div className="code-label">Install</div>
          <pre>
            <code>pip install -e .   # from repo root</code>
          </pre>
        </div>

        <div className="code-block">
          <div className="code-label">Python</div>
          <pre>
            <code>{`from drashta import Drashta

async def main():
    async with Drashta(api_key="your-key").observe("my-agent") as run:
        run.log_decision("approve claim", confidence=0.92, outcome="approved")
    print(run.last_receipt["merkle_root"])`}</code>
          </pre>
        </div>

        <p className="muted">
          Sign up → create a <code>dra_live_…</code> key → paste into your SDK. The{" "}
          <strong>Runs</strong> tab lists ingested runs with timeline, hash chain, Merkle
          tree, and PDF download.
        </p>
      </section>

      <section className="home-section">
        <h2>What&apos;s in the repo</h2>
        <div className="repo-grid">
          <div className="repo-card">
            <strong>drashta/</strong>
            <span className="muted">Python SDK</span>
          </div>
          <div className="repo-card">
            <strong>receipt_engine/</strong>
            <span className="muted">Timeline, verify, PDF</span>
          </div>
          <div className="repo-card">
            <strong>infra/modules/aws/</strong>
            <span className="muted">Terraform module</span>
          </div>
          <div className="repo-card">
            <strong>dashboard/</strong>
            <span className="muted">Developer portal (this app)</span>
          </div>
        </div>

        <table className="status-table">
          <thead>
            <tr>
              <th>Component</th>
              <th>Status</th>
              <th>Notes</th>
            </tr>
          </thead>
          <tbody>
            {STATUS.map((row) => (
              <tr key={row.component}>
                <td>{row.component}</td>
                <td>
                  <span className="badge ok">{row.status}</span>
                </td>
                <td className="muted">{row.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="home-section" id="integrity">
        <h2>Integrity</h2>
        <div className="integrity-grid">
          <div className="integrity-card">
            <h3>Hash chain</h3>
            <p>
              Each step&apos;s <code>hash</code> links via <code>prev_hash</code>; tampering
              breaks the chain downstream.
            </p>
          </div>
          <div className="integrity-card">
            <h3>Merkle root</h3>
            <p>
              Single digest over all step hashes; <strong>KMS</strong> signs the root on
              ingest for AWS-backed attestation.
            </p>
          </div>
          <div className="integrity-card">
            <h3>Receipt verification</h3>
            <p>
              JSON receipts expose <code>chain_ok</code>, <code>merkle_ok</code>, and{" "}
              <code>signature_ok</code> — visible in the dashboard and via API.
            </p>
          </div>
        </div>
      </section>

      <section className="home-section cta-section">
        <h2>Ready to audit your agents?</h2>
        <p className="muted">
          Create an account, generate a live API key, and ingest your first run in minutes.
        </p>
        <Link to="/signup" className="btn btn-primary btn-lg">
          Create free account
        </Link>
      </section>
    </div>
  );
}
