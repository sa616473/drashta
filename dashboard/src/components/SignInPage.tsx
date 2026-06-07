import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { signInWithEmailAndPassword } from "firebase/auth";

import { AuthLayout } from "./AuthLayout";
import { GoogleSignInButton } from "./GoogleSignInButton";
import { friendlyAuthError } from "../lib/auth";
import { auth } from "../lib/firebase";

export function SignInPage() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function withBusy(fn: () => Promise<void>) {
    setError(null);
    setBusy(true);
    try {
      await fn();
      navigate("/app");
    } catch (err) {
      setError(
        friendlyAuthError(err instanceof Error ? err.message : "Sign in failed"),
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthLayout
      title="Welcome back"
      subtitle="Sign in to manage API keys and view agent runs."
      footer={
        <>
          Don&apos;t have an account? <Link to="/signup">Create one</Link>
        </>
      }
    >
      <GoogleSignInButton
        disabled={busy}
        onError={(msg) => setError(friendlyAuthError(msg))}
        onStart={() => {
          setError(null);
          setBusy(true);
        }}
        onSuccess={() => navigate("/app")}
        onDone={() => setBusy(false)}
      />

      <div className="auth-divider">
        <span>or</span>
      </div>

      <form
        className="form auth-form"
        onSubmit={(e) => {
          e.preventDefault();
          void withBusy(async () => {
            await signInWithEmailAndPassword(auth, email, password);
          });
        }}
      >
        <label>
          Email
          <input
            type="email"
            autoComplete="email"
            placeholder="you@company.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </label>
        <label>
          Password
          <input
            type="password"
            autoComplete="current-password"
            placeholder="••••••••"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>
        <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>

      {error && <p className="error auth-error">{error}</p>}
    </AuthLayout>
  );
}
