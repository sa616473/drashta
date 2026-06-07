import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { createUserWithEmailAndPassword } from "firebase/auth";

import { AuthLayout } from "./AuthLayout";
import { GoogleSignInButton } from "./GoogleSignInButton";
import { friendlyAuthError } from "../lib/auth";
import { auth } from "../lib/firebase";

export function SignUpPage() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function withBusy(fn: () => Promise<void>) {
    setError(null);
    if (password !== confirm) {
      setError("Passwords do not match.");
      return;
    }
    if (password.length < 6) {
      setError("Password must be at least 6 characters.");
      return;
    }
    setBusy(true);
    try {
      await fn();
      navigate("/app");
    } catch (err) {
      setError(
        friendlyAuthError(err instanceof Error ? err.message : "Sign up failed"),
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthLayout
      title="Create your account"
      subtitle="Get API keys, view runs, and download verified receipts."
      footer={
        <>
          Already have an account? <Link to="/signin">Sign in</Link>
        </>
      }
    >
      <GoogleSignInButton
        disabled={busy}
        label="Sign up with Google"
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
            await createUserWithEmailAndPassword(auth, email, password);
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
            autoComplete="new-password"
            placeholder="At least 6 characters"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={6}
          />
        </label>
        <label>
          Confirm password
          <input
            type="password"
            autoComplete="new-password"
            placeholder="Repeat password"
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            required
            minLength={6}
          />
        </label>
        <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
          {busy ? "Creating account…" : "Create account"}
        </button>
      </form>

      {error && <p className="error auth-error">{error}</p>}

      <p className="muted fine-print">
        By creating an account you agree to use Drashta for development and audit purposes.
      </p>
    </AuthLayout>
  );
}
