// Fælles hooks, formattering og UI-byggesten.
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { api, type RiskLevel } from "./api";

export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const load = useCallback(() => {
    if (!path) return;
    setLoading(true);
    setError(null);
    api<T>(path).then(setData).catch((e: Error) => setError(e.message)).finally(() => setLoading(false));
  }, [path]);
  useEffect(load, [load]);
  return { data, error, loading, reload: load };
}

const dkk = new Intl.NumberFormat("da-DK", { maximumFractionDigits: 0 });
export const money = (v: number) => `${dkk.format(v)} kr.`;
export const mio = (v: number) => `${(v / 1_000_000).toLocaleString("da-DK", { maximumFractionDigits: 1, minimumFractionDigits: 1 })} mio. kr.`;
export const pct = (v: number, digits = 0) => `${v.toLocaleString("da-DK", { maximumFractionDigits: digits })} %`;
export const prob = (p: number) => `${(p * 100).toLocaleString("da-DK", { maximumFractionDigits: 0 })} %`;
export const dateDk = (s: string) => new Date(s).toLocaleDateString("da-DK", { day: "2-digit", month: "short", year: "numeric" });
export const dateTimeDk = (s: string) => new Date(s).toLocaleString("da-DK", { dateStyle: "short", timeStyle: "short" });

export const PROJECT_TYPES: Record<string, string> = {
  BUILDINGS: "Byggeri", INFRASTRUCTURE: "Infrastruktur", ENVIRONMENT: "Miljø",
  ENERGY: "Energi", DEVELOPMENT_CONSULTING: "Udviklingsrådgivning",
};

export const FEATURE_LABELS: Record<string, string> = {
  budget_burn: "Budgetforbrug", percent_complete: "Færdiggørelsesgrad",
  burn_minus_progress: "Budgetforbrug minus fremdrift", cost_performance_index: "Cost Performance Index (CPI)",
  reported_eac_ratio: "Rapporteret EAC / budget", hours_burn: "Timeforbrug / planlagte timer",
  hours_minus_progress: "Timeforbrug minus fremdrift", time_elapsed: "Forløbet tid",
  schedule_gap: "Fremdrift minus forløbet tid", cpi_trend: "Ændring i CPI", eac_trend: "Ændring i EAC",
  cost_velocity: "Omkostningstakt (seneste periode)", log_budget: "Projektstørrelse",
};

const LEVEL_STYLE: Record<RiskLevel, string> = {
  HIGH: "bg-red-50 text-red-700 ring-red-600/20",
  MEDIUM: "bg-amber-50 text-amber-800 ring-amber-600/20",
  LOW: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
};
const LEVEL_LABEL: Record<RiskLevel, string> = { HIGH: "Høj", MEDIUM: "Middel", LOW: "Lav" };

export function Badge({ className, children }: { className: string; children: ReactNode }) {
  return <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${className}`}>{children}</span>;
}
export const RiskBadge = ({ level }: { level: RiskLevel | null | undefined }) =>
  level ? <Badge className={LEVEL_STYLE[level]}>{LEVEL_LABEL[level]}</Badge> : <span className="text-slate-400">–</span>;

const STATUS: Record<string, [string, string]> = {
  OPEN: ["Åben", "bg-red-50 text-red-700 ring-red-600/20"],
  IN_PROGRESS: ["I gang", "bg-sky-50 text-sky-700 ring-sky-600/20"],
  CLOSED: ["Afsluttet", "bg-slate-100 text-slate-600 ring-slate-500/20"],
  ACTIVE: ["Aktiv", "bg-teal-50 text-teal-700 ring-teal-600/20"],
  COMPLETED: ["Afsluttet", "bg-slate-100 text-slate-600 ring-slate-500/20"],
  CRITICAL: ["Kritisk", "bg-red-600 text-white ring-red-700"],
  HIGH: ["Høj", "bg-orange-50 text-orange-700 ring-orange-600/20"],
};
export const StatusBadge = ({ status }: { status: string }) => {
  const [label, cls] = STATUS[status] ?? [status, "bg-slate-100 text-slate-600 ring-slate-500/20"];
  return <Badge className={cls}>{label}</Badge>;
};

export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

export const Loading = () => (
  <div className="flex items-center gap-3 p-8 text-sm text-slate-500">
    <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-300 border-t-teal-700" /> Henter data…
  </div>
);
export const ErrorBox = ({ message, onRetry }: { message: string; onRetry?: () => void }) => (
  <div className="rounded-md border border-red-200 bg-red-50 p-4 text-sm text-red-800">
    {message} {onRetry && <button className="ml-2 font-medium underline" onClick={onRetry}>Prøv igen</button>}
  </div>
);
export const Empty = ({ title, text }: { title: string; text?: string }) => (
  <div className="p-10 text-center">
    <p className="text-sm font-medium text-slate-700">{title}</p>
    {text && <p className="mt-1 text-sm text-slate-500">{text}</p>}
  </div>
);

export function Kpi({ label, value, hint, tone = "default" }: { label: string; value: string; hint?: string; tone?: "default" | "bad" | "good" }) {
  const color = tone === "bad" ? "text-red-700" : tone === "good" ? "text-emerald-700" : "text-slate-900";
  return (
    <div className="card p-4">
      <p className="text-xs font-medium text-slate-500">{label}</p>
      <p className={`mt-1 text-2xl font-semibold tabular-nums ${color}`}>{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}
