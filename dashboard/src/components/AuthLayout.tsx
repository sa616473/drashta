import { type ReactNode } from "react";
import { Link } from "react-router-dom";

type Props = {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer: ReactNode;
};

export function AuthLayout({ title, subtitle, children, footer }: Props) {
  return (
    <div className="auth-layout">
      <aside className="auth-aside">
        <Link to="/" className="brand brand-light">
          <span className="brand-mark">◈</span>
          Drashta
        </Link>
        <h2>Prove what your agent did</h2>
        <p>
          Capture every tool call, seal it with a hash chain and Merkle root, and pull a
          receipt auditors can verify — not a black box.
        </p>
        <ul className="auth-bullets">
          <li>Python SDK with <code>observe()</code> and <code>intercept()</code></li>
          <li>Immutable S3 storage + DynamoDB index</li>
          <li>JSON and PDF receipts with KMS attestation</li>
        </ul>
      </aside>
      <main className="auth-main">
        <Link to="/" className="brand auth-mobile-brand">
          <span className="brand-mark">◈</span>
          Drashta
        </Link>
        <div className="auth-card">
          <h1>{title}</h1>
          <p className="muted">{subtitle}</p>
          {children}
        </div>
        <p className="auth-footer">{footer}</p>
      </main>
    </div>
  );
}
