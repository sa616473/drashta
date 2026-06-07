import { useState } from "react";
import { Link } from "react-router-dom";
import { signOut, type User } from "firebase/auth";

import { ApiKeysPanel } from "./ApiKeysPanel";
import { RunDetailPanel } from "./RunDetailPanel";
import { RunsPanel } from "./RunsPanel";
import { auth } from "../lib/firebase";

type Tab = "runs" | "keys";

export function DashboardApp({ user }: { user: User }) {
  const [tab, setTab] = useState<Tab>("runs");
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);

  if (selectedRunId) {
    return (
      <RunDetailPanel
        user={user}
        runId={selectedRunId}
        onBack={() => setSelectedRunId(null)}
      />
    );
  }

  return (
    <main className="page wide">
      <header className="top">
        <div>
          <Link to="/" className="brand brand-inline">
            <span className="brand-mark">◈</span>
            Drashta
          </Link>
          <p className="muted">Signed in as {user.email ?? user.uid}</p>
        </div>
        <button type="button" onClick={() => void signOut(auth)}>
          Sign out
        </button>
      </header>

      <nav className="tabs">
        <button
          type="button"
          className={tab === "runs" ? "active" : undefined}
          onClick={() => setTab("runs")}
        >
          Runs
        </button>
        <button
          type="button"
          className={tab === "keys" ? "active" : undefined}
          onClick={() => setTab("keys")}
        >
          API keys
        </button>
      </nav>

      {tab === "runs" ? (
        <RunsPanel user={user} onSelect={setSelectedRunId} />
      ) : (
        <ApiKeysPanel user={user} />
      )}
    </main>
  );
}
