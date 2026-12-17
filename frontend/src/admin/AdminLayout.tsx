import { useState, type FormEvent } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../lib/api";
import { clearToken, setToken, useToken } from "../lib/auth";
import type { Overview } from "../lib/types";
import { usePageTitle } from "../components/ui";

export default function AdminLayout() {
  const token = useToken();
  usePageTitle("Admin");
  return token ? <Console /> : <Login />;
}

function Console() {
  const qc = useQueryClient();
  const overview = useQuery({ queryKey: ["admin", "overview"], queryFn: () => api<Overview>("/api/admin/overview", { auth: true }) });
  const unread = overview.data?.unread_messages ?? 0;
  const link = ({ isActive }: { isActive: boolean }) => (isActive ? "active" : "");

  return (
    <div className="container admin">
      <nav className="admin-nav" aria-label="Admin">
        <NavLink to="/admin" end className={link}>
          Overview
        </NavLink>
        <NavLink to="/admin/projects" className={link}>
          Projects
        </NavLink>
        <NavLink to="/admin/posts" className={link}>
          Posts
        </NavLink>
        <NavLink to="/admin/messages" className={link}>
          Messages {unread > 0 && <span className="badge accent">{unread}</span>}
        </NavLink>
        <NavLink to="/admin/metrics" className={link}>
          Metrics
        </NavLink>
        <button
          className="btn ghost small"
          style={{ marginTop: 12, justifyContent: "flex-start" }}
          onClick={() => {
            clearToken();
            qc.removeQueries({ queryKey: ["admin"] });
          }}
        >
          Log out
        </button>
      </nav>
      <div>
        <Outlet />
      </div>
    </div>
  );
}

function Login() {
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const res = await api<{ access_token: string }>("/api/auth/login", { method: "POST", body: { password } });
      setToken(res.access_token);
    } catch (err) {
      setError(
        err instanceof ApiError && err.status === 503
          ? "Admin login is disabled. Set ADMIN_PASSWORD on the server."
          : err instanceof Error
            ? err.message
            : "Login failed",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="container">
      <form className="card center-card stack" onSubmit={submit}>
        <h2>Admin console</h2>
        <p className="muted small">Manage projects, posts, messages and metrics.</p>
        <label className="field">
          <span>Password</span>
          <input
            className="input"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            autoFocus
          />
        </label>
        {error && (
          <div className="alert error" role="alert">
            {error}
          </div>
        )}
        <button className="btn primary" disabled={busy || !password}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </div>
  );
}
