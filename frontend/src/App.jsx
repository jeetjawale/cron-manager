import {
  Routes,
  Route,
  NavLink,
  useLocation,
  Navigate,
} from "react-router-dom";
import { useEffect, useState } from "react";
import { useAuth } from "./context/AuthContext";
import DashboardPage from "./pages/DashboardPage";
import JobsPage from "./pages/JobsPage";
import ExecutionsPage from "./pages/ExecutionsPage";
import TimelinePage from "./pages/TimelinePage";
import BackupPage from "./pages/BackupPage";
import LoginPage from "./pages/LoginPage";
import PipelinesPage from "./pages/PipelinesPage";
import NodesPage from "./pages/NodesPage";
import UsersPage from "./pages/UsersPage";
import OnboardingPage from "./pages/OnboardingPage";
import AccountPage from "./pages/AccountPage";

const NAV = [
  {
    to: "/",
    label: "Dashboard",
    d: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  },
  {
    to: "/jobs",
    label: "Jobs",
    d: "M12 2a10 10 0 1 1 0 20A10 10 0 0 1 12 2zM12 6v6l4 2",
  },
  { to: "/pipelines", label: "Pipelines", d: "M5 12h14M12 5l7 7-7 7" },
  { to: "/nodes", label: "Nodes", d: "M2 6h4v4H2z M18 6h4v4h-4z M10 14h4v4h-4z M4 10v4h6 M20 10v4h-6 M12 14v-4" },
  {
    to: "/timeline",
    label: "Timeline",
    d: "M8 2v4M16 2v4M3 8h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z",
  },
  {
    to: "/executions",
    label: "Logs",
    d: "M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M8 13h8M8 17h5",
  },
  {
    to: "/backup",
    label: "Backup",
    d: "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3",
  },
];

function Layout() {
  const { user, role, logout, theme, toggleTheme } = useAuth();
  const loc = useLocation();
  const [t, setT] = useState(new Date());

  useEffect(() => {
    const i = setInterval(() => setT(new Date()), 1000);
    return () => clearInterval(i);
  }, []);

  return (
    <div
      style={{ display: "flex", flexDirection: "column", minHeight: "100vh" }}
    >
      <nav
        style={{
          height: 48,
          display: "flex",
          alignItems: "center",
          padding: "0 20px",
          gap: 4,
          background: "var(--bg2)",
          borderBottom: "1px solid var(--border)",
          position: "sticky",
          top: 0,
          zIndex: 50,
          backdropFilter: "blur(10px)",
        }}
      >
        {/* Logo */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 8,
            marginRight: 16,
          }}
        >
          <div
            style={{
              width: 26,
              height: 26,
              borderRadius: 7,
              background: "var(--accent)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <svg
              width={14}
              height={14}
              viewBox="0 0 24 24"
              fill="none"
              stroke="#fff"
              strokeWidth="2.5"
            >
              <circle cx="12" cy="12" r="10" />
              <polyline points="12,6 12,12 16,14" />
            </svg>
          </div>
          <span
            style={{ fontWeight: 600, fontSize: 14.5, letterSpacing: "-.3px" }}
          >
            cron<span style={{ color: "var(--accent)" }}>manager</span>
          </span>
        </div>

        {/* Nav links */}
        {NAV.map(({ to, label, d }) => (
          <NavLink
            key={to}
            to={to}
            end
            style={({ isActive }) => ({
              display: "flex",
              alignItems: "center",
              gap: 6,
              padding: "4px 10px",
              borderRadius: "var(--r-sm)",
              fontSize: 13,
              fontWeight: isActive ? 500 : 400,
              textDecoration: "none",
              transition: "all .15s",
              color: isActive ? "var(--t1)" : "var(--t2)",
              background: isActive ? "var(--elevated)" : "transparent",
            })}
          >
            <svg
              width={13}
              height={13}
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d={d} />
            </svg>
            {label}
          </NavLink>
        ))}

        {/* Right side */}
        <div
          style={{
            marginLeft: "auto",
            display: "flex",
            alignItems: "center",
            gap: 8,
          }}
        >
          {/* Clock */}
          <span
            style={{
              fontFamily: "'JetBrains Mono',monospace",
              fontSize: 11.5,
              color: "var(--t3)",
            }}
          >
            {t.toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
              second: "2-digit",
            })}
          </span>

          {/* Theme toggle */}
          <button
            className="btn-ico"
            onClick={toggleTheme}
            title="Toggle theme"
          >
            {theme === "dark" ? (
              <svg
                width={14}
                height={14}
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
              >
                <circle cx="12" cy="12" r="5" />
                <line x1="12" y1="1" x2="12" y2="3" />
                <line x1="12" y1="21" x2="12" y2="23" />
                <line x1="4.22" y1="4.22" x2="5.64" y2="5.64" />
                <line x1="18.36" y1="18.36" x2="19.78" y2="19.78" />
                <line x1="1" y1="12" x2="3" y2="12" />
                <line x1="21" y1="12" x2="23" y2="12" />
                <line x1="4.22" y1="19.78" x2="5.64" y2="18.36" />
                <line x1="18.36" y1="5.64" x2="19.78" y2="4.22" />
              </svg>
            ) : (
              <svg
                width={14}
                height={14}
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
              >
                <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
              </svg>
            )}
          </button>

          {/* Only admins can manage users */}
          {role === "admin" && (
            <NavLink
              to="/users"
              style={({ isActive }) => ({
                display: "flex",
                alignItems: "center",
                gap: 5,
                padding: "4px 10px",
                borderRadius: "var(--r-sm)",
                fontSize: 13,
                textDecoration: "none",
                transition: "all .15s",
                color: isActive ? "var(--t1)" : "var(--t2)",
                background: isActive ? "var(--elevated)" : "transparent",
              })}
            >
              <svg
                width={13}
                height={13}
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
              >
                <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
                <circle cx="9" cy="7" r="4" />
                <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
                <path d="M16 3.13a4 4 0 0 1 0 7.75" />
              </svg>
              Users
            </NavLink>
          )}

          {/* Role badge in navbar */}
          <div
            style={{
              fontSize: 10.5,
              padding: "2px 8px",
              borderRadius: 10,
              fontWeight: 600,
              background:
                role === "admin"
                  ? "var(--accent-dim)"
                  : role === "manager"
                    ? "var(--amber-dim)"
                    : "var(--green-dim)",
              color:
                role === "admin"
                  ? "var(--accent-lt)"
                  : role === "manager"
                    ? "var(--amber)"
                    : "var(--green)",
            }}
          >
            {role}
          </div>

          {/* Username */}
          <span style={{ fontSize: 12, color: "var(--t2)" }}>{user}</span>

          {/* Account / notification settings */}
          <NavLink
            to="/account"
            title="Account settings"
            style={({ isActive }) => ({
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              width: 28,
              height: 28,
              borderRadius: "var(--r-sm)",
              background: isActive ? "var(--elevated)" : "transparent",
              color: isActive ? "var(--t1)" : "var(--t2)",
              border: "none",
              cursor: "pointer",
              transition: "all .15s",
            })}
          >
            <svg width={14} height={14} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
              <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
              <circle cx="12" cy="7" r="4" />
            </svg>
          </NavLink>

          {/* Logout */}
          <button className="btn-ico" onClick={logout} title="Logout">
            <svg
              width={13}
              height={13}
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
            >
              <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
              <polyline points="16,17 21,12 16,7" />
              <line x1="21" y1="12" x2="9" y2="12" />
            </svg>
          </button>
        </div>
      </nav>

      <main
        key={loc.pathname}
        className="a-up"
        style={{
          flex: 1,
          maxWidth: 960,
          width: "100%",
          margin: "0 auto",
          padding: "28px 20px",
        }}
      >
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/jobs" element={<JobsPage />} />
          <Route path="/pipelines" element={<PipelinesPage />} />
          <Route path="/nodes" element={<NodesPage />} />
          <Route path="/timeline" element={<TimelinePage />} />
          <Route path="/executions" element={<ExecutionsPage />} />
          <Route path="/backup" element={<BackupPage />} />
          <Route path="/users" element={<UsersPage />} />
          <Route path="/account" element={<AccountPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}

export default function App() {
  const { token, loading, role, onboarded } = useAuth();

  if (loading) return null;

  if (!token) {
    return (
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }

  // Show onboarding if not completed yet (stored in DB, cached in localStorage)
  if (!onboarded) {
    return (
      <Routes>
        <Route path="/onboarding" element={<OnboardingPage />} />
        <Route path="*" element={<Navigate to="/onboarding" replace />} />
      </Routes>
    );
  }

  return (
    <Routes>
      <Route path="/login" element={<Navigate to="/" replace />} />
      <Route path="/onboarding" element={<Navigate to="/" replace />} />
      <Route path="*" element={<Layout />} />
    </Routes>
  );
}
