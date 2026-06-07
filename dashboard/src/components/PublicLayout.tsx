import { Link, Outlet } from "react-router-dom";

export function PublicLayout() {
  return (
    <div className="public-shell">
      <header className="site-header">
        <Link to="/" className="brand">
          <span className="brand-mark">◈</span>
          Drashta
        </Link>
        <nav className="site-nav">
          <a href="/#how-it-works">How it works</a>
          <a href="/#integrity">Integrity</a>
          <Link to="/signin" className="nav-link">
            Sign in
          </Link>
          <Link to="/signup" className="btn btn-primary btn-sm">
            Get started
          </Link>
        </nav>
      </header>
      <Outlet />
      <footer className="site-footer">
        <p className="muted">
          Tamper-evident audit trails for AI agents — SDK, immutable storage, receipts.
        </p>
      </footer>
    </div>
  );
}
