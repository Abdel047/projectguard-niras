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
// Afvigelser under 1 mio. vises i hele kroner, så små overskridelser ikke ender som "-0,0 mio. kr."
export const amount = (v: number) => (Math.abs(v) >= 1_000_000 ? mio(v) : money(Math.round(v / 1000) * 1000));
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

// Rød og orange er reserveret til risiko og prioritet; arbejdsstatus vises i petrol/grå.
// Statusmarkører: kantet mærke med farvet kvadrat. Farve bruges aldrig alene – teksten bærer betydningen.
const LEVEL: Record<RiskLevel, [string, string, string]> = {
  HIGH: ["Høj", "bg-lava-600", "text-lava-700"],
  MEDIUM: ["Middel", "bg-sun-500", "text-sun-700"],
  LOW: ["Lav", "bg-life-600", "text-life-700"],
};
// Diagramfarver hentes fra temaet i index.css, så alle farver styres ét sted.
const v = (name: string) => `var(--color-${name})`;
export const RISK_HEX: Record<RiskLevel, string> = { HIGH: v("lava-600"), MEDIUM: v("sun-500"), LOW: v("life-600") };
export const CHART = { grid: v("rock-200"), axis: v("rock-500"), ink: v("rock-800"), spirit: v("spirit-700"), spirit2: v("spirit-600"), accent: v("spirit-400"), risk: v("lava-600") };

export function Tag({ dot, text = "text-rock-700", children }: { dot: string; text?: string; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1.5 text-xs font-semibold whitespace-nowrap ${text}`}>
      <span aria-hidden className={`h-2.5 w-2.5 shrink-0 ${dot}`} />{children}
    </span>
  );
}
export const RiskBadge = ({ level }: { level: RiskLevel | null | undefined }) => {
  if (!level) return <span className="text-rock-400">–</span>;
  const [label, dot, text] = LEVEL[level];
  return <Tag dot={dot} text={text}>{label}</Tag>;
};

const STATUS: Record<string, [string, string, string?]> = {
  OPEN: ["Åben", "bg-spirit-700"],
  IN_PROGRESS: ["I gang", "bg-spirit-400"],
  CLOSED: ["Afsluttet", "bg-rock-300"],
  ACTIVE: ["Aktiv", "bg-spirit-400"],
  COMPLETED: ["Afsluttet", "bg-rock-300"],
  CRITICAL: ["Kritisk", "bg-lava-600", "text-lava-700"],
  HIGH: ["Høj prioritet", "bg-sun-500", "text-sun-700"],
};
export const StatusBadge = ({ status }: { status: string }) => {
  const [label, dot, text] = STATUS[status] ?? [status, "bg-rock-300"];
  return <Tag dot={dot} text={text}>{label}</Tag>;
};

export function PageHeader({ title, subtitle, action, eyebrow }: { title: string; subtitle?: string; action?: ReactNode; eyebrow?: string }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4 border-b border-rock-200 pb-4">
      <div>
        {eyebrow && <p className="mb-1 text-xs font-semibold text-rock-500">{eyebrow}</p>}
        <h1 className="text-2xl font-bold text-rock-800">{title}</h1>
        {subtitle && <p className="mt-1 max-w-3xl text-sm text-rock-500">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

export const Loading = () => (
  <div className="flex items-center gap-3 p-8 text-sm text-rock-500" role="status">
    <span className="h-4 w-4 animate-spin rounded-full border-2 border-rock-200 border-t-spirit-700" /> Henter data…
  </div>
);
export const ErrorBox = ({ message, onRetry }: { message: string; onRetry?: () => void }) => (
  <div className="notice border-lava-600 bg-lava-50 text-lava-800" role="alert">
    {message} {onRetry && <button className="ml-2 font-semibold underline" onClick={onRetry}>Prøv igen</button>}
  </div>
);
export const Empty = ({ title, text }: { title: string; text?: string }) => (
  <div className="p-10 text-center">
    <p className="text-sm font-semibold text-rock-700">{title}</p>
    {text && <p className="mt-1 text-sm text-rock-500">{text}</p>}
  </div>
);

// Kompakt nøgletal: etiket, værdi og evt. forklaring. Ingen ikoner eller farveflader.
export function Kpi({ label, value, hint, tone = "default" }: { label: string; value: string; hint?: string; tone?: "default" | "bad" | "good" }) {
  const color = tone === "bad" ? "text-lava-700" : tone === "good" ? "text-life-700" : "text-rock-800";
  const bar = tone === "bad" ? "border-t-lava-600" : tone === "good" ? "border-t-life-600" : "border-t-rock-800";
  return (
    <div className={`border border-t-[3px] border-rock-200 bg-white px-4 py-3 ${bar}`}>
      <p className="text-xs font-semibold text-rock-500">{label}</p>
      <p className={`mt-1 text-xl font-bold tabular-nums ${color}`}>{value}</p>
      {hint && <p className="mt-0.5 text-xs text-rock-500">{hint}</p>}
    </div>
  );
}
