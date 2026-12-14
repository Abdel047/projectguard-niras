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
import ModelInfoPage from "./pages/ModelInfo";

// Fire menupunkter. Alle risikovurderinger og ML-modellens testresultater ligger under Indstillinger.
const NAV = [
  { to: "/", da: "Overblik" },
  { to: "/projects", da: "Projekter" },
  { to: "/risk-alerts", da: "Risikoalarmer" },
  { to: "/settings", da: "Indstillinger" },
];

const ROLE_LABEL = { ADMIN: "Administrator", PROJECT_MANAGER: "Projektleder", CONTROLLER: "Controller", VIEWER: "Læseadgang" };

// Diskret, men altid synlig markering af, at løsningen er en eksamensprototype.
const PrototypeNotice = () => (
  <div className="bg-rock-100 px-4 py-1 text-center text-[11px] text-rock-600 md:px-8 md:text-left">
    Eksamensprototype, EK 6. semester · syntetiske data · ikke et officielt NIRAS-produkt
  </div>
);

// NIRAS-logoet ligger kun lokalt (public/brand er udeladt i git). Mangler filen, vises kun ProjectGuard.
function Logo() {
  const [ok, setOk] = useState(true);
  if (!ok) return null;
  return <img src="/brand/niras-logo.png" alt="NIRAS" className="h-7 w-auto border-r border-rock-200 pr-3" onError={() => setOk(false)} />;
}

function Wordmark() {
  return (
    <span className="flex items-center gap-3">
      <Logo />
      <span className="flex items-baseline gap-2">
        <span className="text-lg font-bold tracking-tight text-spirit-700">ProjectGuard</span>
        <span className="hidden text-xs text-rock-500 sm:inline">Økonomisk risikoopfølgning i projekter</span>
      </span>
    </span>
  );
}

function Shell({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  return (
    <div className="flex min-h-screen flex-col">
      <PrototypeNotice />
      <header className="border-b border-rock-200 bg-white">
        <div className="mx-auto flex max-w-[1400px] flex-wrap items-center justify-between gap-x-6 gap-y-2 px-4 pt-3 md:px-8">
          <NavLink to="/" aria-label="ProjectGuard forside"><Wordmark /></NavLink>
          <div className="flex items-center gap-4 text-sm">
            <span className="text-right leading-tight">
              <span className="block font-semibold">{user?.full_name}</span>
              <span className="block text-xs text-rock-500">{user && ROLE_LABEL[user.role]}</span>
            </span>
            <button onClick={logout} className="btn-secondary px-3 py-1 text-xs">Log ud</button>
          </div>
        </div>
        <nav aria-label="Hovedmenu" className="mx-auto max-w-[1400px] overflow-x-auto px-4 md:px-8">
          <ul className="flex min-w-max gap-1 pt-2">
            {NAV.map((n) => (
              <li key={n.to}>
                <NavLink to={n.to} end={n.to === "/"}
                  className={({ isActive }) => `block border-b-4 px-3 py-2.5 text-sm font-semibold ${isActive ? "border-spirit-700 text-spirit-700" : "border-transparent text-rock-600 hover:border-rock-200 hover:text-spirit-700"}`}>
                  {n.da}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
      </header>
      <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 md:px-8 md:py-8">{children}</main>
      <footer className="border-t border-rock-200 bg-white px-4 py-3 text-xs text-rock-500 md:px-8">
        <div className="mx-auto max-w-[1400px]">ProjectGuard er udviklet af en studiegruppe på EK som eksamensprojekt. Farver og typografi er inspireret af NIRAS' offentlige hjemmeside; løsningen er ikke udviklet, godkendt eller anvendt af NIRAS.</div>
      </footer>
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
    <div className="flex min-h-screen flex-col">
      <PrototypeNotice />
      <div className="border-b border-rock-200 bg-white px-4 py-4 md:px-8"><Wordmark /></div>
      <div className="flex flex-1 items-start justify-center p-4 pt-12 md:pt-20">
        <form onSubmit={submit} className="card w-full max-w-sm p-8">
          <h1 className="text-xl font-bold">Log ind</h1>
          <p className="mb-6 mt-1 text-sm text-rock-500">Tidlig identifikation af økonomisk risiko i projekter</p>
          <label className="label" htmlFor="u">Brugernavn</label>
          <input id="u" className="input mb-4" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required />
          <label className="label" htmlFor="p">Adgangskode</label>
          <input id="p" type="password" className="input mb-4" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
          {error && <p className="notice mb-4 border-lava-600 bg-lava-50 text-lava-800" role="alert">{error}</p>}
          <button className="btn-primary w-full justify-center" disabled={busy}>{busy ? "Logger ind…" : "Log ind"}</button>
        </form>
      </div>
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
        <Route path="/model" element={<ModelInfoPage />} />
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
