import { useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { onAuthStateChanged, type User } from "firebase/auth";

import { DashboardApp } from "./components/DashboardApp";
import { HomePage } from "./components/HomePage";
import { PublicLayout } from "./components/PublicLayout";
import { SignInPage } from "./components/SignInPage";
import { SignUpPage } from "./components/SignUpPage";
import { auth } from "./lib/firebase";

function ProtectedRoute({ user, children }: { user: User | null; children: React.ReactNode }) {
  if (!user) {
    return <Navigate to="/signin" replace />;
  }
  return children;
}

function GuestOnly({ user, children }: { user: User | null; children: React.ReactNode }) {
  if (user) {
    return <Navigate to="/app" replace />;
  }
  return children;
}

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    return onAuthStateChanged(auth, (next) => {
      setUser(next);
      setReady(true);
    });
  }, []);

  if (!ready) {
    return (
      <div className="loading-screen">
        <span className="brand-mark">◈</span>
        <p className="muted">Loading…</p>
      </div>
    );
  }

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<PublicLayout />}>
          <Route index element={<HomePage />} />
        </Route>
        <Route
          path="/signin"
          element={
            <GuestOnly user={user}>
              <SignInPage />
            </GuestOnly>
          }
        />
        <Route
          path="/signup"
          element={
            <GuestOnly user={user}>
              <SignUpPage />
            </GuestOnly>
          }
        />
        <Route
          path="/app"
          element={
            <ProtectedRoute user={user}>
              <DashboardApp user={user!} />
            </ProtectedRoute>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
