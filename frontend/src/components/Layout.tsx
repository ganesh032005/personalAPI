import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { get, trackView } from "../lib/api";
import type { Profile } from "../lib/types";
import { Icon } from "./ui";

type Theme = "light" | "dark";

function currentTheme(): Theme {
  const set = document.documentElement.dataset.theme;
  if (set === "light" || set === "dark") return set;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(currentTheme);
  const next: Theme = theme === "dark" ? "light" : "dark";
  return (
    <button
      className="icon-btn"
      onClick={() => {
        document.documentElement.dataset.theme = next;
        try {
          localStorage.setItem("theme", next);
        } catch {
          /* ignore */
        }
        setTheme(next);
      }}
      aria-label={`Switch to ${next} theme`}
      title={`Switch to ${next} theme`}
    >
      <Icon name={theme === "dark" ? "sun" : "moon"} />
    </button>
  );
}

export function useProfile() {
  return useQuery({ queryKey: ["profile"], queryFn: () => get<Profile>("/api/profile"), staleTime: 5 * 60_000 });
}

const NAV = [
  { to: "/projects", label: "Projects" },
  { to: "/blog", label: "Blog" },
  { to: "/dashboard", label: "Dashboard" },
  { to: "/ask", label: "Ask my AI" },
];

export default function Layout() {
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const { data: profile } = useProfile();
  const name = profile?.about.name ?? "Ganesh";
  const github = profile?.links.github;

  useEffect(() => {
    setOpen(false);
    window.scrollTo(0, 0);
    trackView(pathname);
  }, [pathname]);

  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <header className="site-header">
        <div className="container">
          <Link to="/" className="brand" aria-label={`${name}, home`}>
            <span className="brand-mark" aria-hidden="true">
              {name.charAt(0)}
            </span>
            {name}
          </Link>
          <button className="icon-btn menu-btn" aria-expanded={open} aria-controls="nav" onClick={() => setOpen(!open)} aria-label="Menu">
            <Icon name="menu" />
          </button>
          <nav id="nav" className={`nav${open ? " open" : ""}`} aria-label="Main">
            {NAV.map((n) => (
              <NavLink key={n.to} to={n.to} className={({ isActive }) => (isActive ? "active" : "")}>
                {n.label}
              </NavLink>
            ))}
            <ThemeToggle />
          </nav>
        </div>
      </header>
      <main id="main">
        <Outlet />
      </main>
      <footer className="site-footer">
        <div className="container">
          <span>
            © {new Date().getFullYear()} {name}. Built with FastAPI, React and Claude.
          </span>
          <span className="row">
            {github && (
              <a href={github} target="_blank" rel="noopener noreferrer">
                GitHub
              </a>
            )}
            <a href="/docs">API docs</a>
            <a href="/api">JSON API</a>
            <Link to="/admin">Admin</Link>
          </span>
        </div>
      </footer>
    </>
  );
}
