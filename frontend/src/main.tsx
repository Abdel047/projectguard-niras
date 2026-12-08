import { StrictMode, useState, type FormEvent, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, NavLink, Route, Routes } from "react-router-dom";
import "./index.css";
import { AuthProvider, useAuth } from "./auth";
import { Loading } from "./lib";
import OverviewPage from "./pages/Overview";
import ProjectsPage from "./pages/Projects";
import ProjectDetailPage from "./pages/ProjectDetail";
import AssessmentsPage from "./pages/Assessments";
import AlertsPage from "./pages/Alerts";
import SettingsPage from "./pages/Settings";

const NAV = [
  { to: "/", label: "Overview", icon: "M3 13h8V3H3v10zm0 8h8v-6H3v6zm10 0h8V11h-8v10zm0-18v6h8V3h-8z" },
  { to: "/projects", label: "Projects", icon: "M3 7h18M3 12h18M3 17h12" },
  { to: "/risk-assessments", label: "Risk Assessments", icon: "M4 19l5-6 4 3 7-9" },
  { to: "/risk-alerts", label: "Risk Alerts", icon: "M12 9v4m0 4h.01M10.3 3.9L2.4 18a2 2 0 001.7 3h15.8a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z" },
  { to: "/settings", label: "Settings", icon: "M12 15a3 3 0 100-6 3 3 0 000 6zm7.4-3a7.4 7.4 0 00-.1-1.3l2-1.6-2-3.4-2.4 1a7.6 7.6 0 00-2.2-1.3L14.4 3h-4l-.4 2.4a7.6 7.6 0 00-2.2 1.3l-2.4-1-2 3.4 2 1.6a7.4 7.4 0 000 2.6l-2 1.6 2 3.4 2.4-1a7.6 7.6 0 002.2 1.3l.4 2.4h4l.4-2.4a7.6 7.6 0 002.2-1.3l2.4 1 2-3.4-2-1.6c.1-.4.1-.9.1-1.3z" },
];

const ROLE_LABEL = { ADMIN: "Administrator", PROJECT_MANAGER: "Projektleder", CONTROLLER: "Controller", VIEWER: "Læseadgang" };

function Shell({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-slate-800 bg-slate-900 text-slate-300 md:flex">
        <div className="flex items-center gap-2.5 px-5 py-5">
          <img src="/favicon.svg" alt="" className="h-8 w-8" />
          <div>
            <p className="text-sm font-semibold text-white">ProjectGuard</p>
            <p className="text-[11px] text-slate-400">Project Risk Management</p>
          </div>
        </div>
        <nav className="mt-2 flex-1 space-y-0.5 px-3">
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.to === "/"}
              className={({ isActive }) => `flex items-center gap-3 rounded-md px-3 py-2 text-sm ${isActive ? "bg-slate-800 font-medium text-white" : "hover:bg-slate-800/60 hover:text-white"}`}>
              <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round"><path d={n.icon} /></svg>
              {n.label}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-slate-800 p-4">
          <p className="text-sm font-medium text-white">{user?.full_name}</p>
          <p className="text-xs text-slate-400">{user && ROLE_LABEL[user.role]}</p>
          <button onClick={logout} className="mt-3 text-xs text-slate-400 hover:text-white">Log ud</button>
          <p className="mt-4 text-[10px] leading-snug text-slate-500">Akademisk prototype. Syntetiske data. Ikke et NIRAS-produkt.</p>
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 md:hidden">
          <span className="font-semibold">ProjectGuard</span>
          <select className="input w-auto" onChange={(e) => (window.location.href = e.target.value)} value={window.location.pathname}>
            {NAV.map((n) => <option key={n.to} value={n.to}>{n.label}</option>)}
          </select>
        </header>
        <main className="mx-auto w-full max-w-7xl flex-1 p-4 md:p-8">{children}</main>
      </div>
    </div>
  );
}

function LoginPage() {
  const { login } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try { await login(username, password); } catch (err) { setError((err as Error).message); } finally { setBusy(false); }
  };
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-100 p-4">
      <form onSubmit={submit} className="card w-full max-w-sm p-8">
        <div className="mb-6 flex items-center gap-3">
          <img src="/favicon.svg" alt="" className="h-10 w-10" />
          <div>
            <h1 className="text-lg font-semibold">ProjectGuard</h1>
            <p className="text-xs text-slate-500">Proaktiv projektøkonomisk risikostyring</p>
          </div>
        </div>
        <label className="label" htmlFor="u">Brugernavn</label>
        <input id="u" className="input mb-4" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required />
        <label className="label" htmlFor="p">Adgangskode</label>
        <input id="p" type="password" className="input mb-4" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        {error && <p className="mb-4 rounded-md bg-red-50 p-2 text-sm text-red-700">{error}</p>}
        <button className="btn-primary w-full justify-center" disabled={busy}>{busy ? "Logger ind…" : "Log ind"}</button>
        <p className="mt-6 text-[11px] leading-snug text-slate-500">Akademisk prototype (EK, 6. semester) med syntetiske data. Ikke et officielt NIRAS-produkt.</p>
      </form>
    </div>
  );
}

function App() {
  const { user, ready } = useAuth();
  if (!ready) return <Loading />;
  if (!user) return <LoginPage />;
  return (
    <Shell>
      <Routes>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/projects" element={<ProjectsPage />} />
        <Route path="/projects/:id" element={<ProjectDetailPage />} />
        <Route path="/risk-assessments" element={<AssessmentsPage />} />
        <Route path="/risk-alerts" element={<AlertsPage />} />
        <Route path="/risk-alerts/:id" element={<AlertsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" />} />
      </Routes>
    </Shell>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider><App /></AuthProvider>
    </BrowserRouter>
  </StrictMode>,
);
