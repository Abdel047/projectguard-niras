import { useMemo, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { post, type Alert, type Assessment, type Project } from "../api";
import { useAuth } from "../auth";
import {
  Empty, ErrorBox, FEATURE_LABELS, Kpi, Loading, PageHeader, PROJECT_TYPES, RiskBadge, StatusBadge,
  dateDk, mio, money, pct, prob, useApi, CHART,
} from "../lib";

function SnapshotForm({ projectId, onSaved }: { projectId: string; onSaved: () => void }) {
  const [f, setF] = useState({ period_end: "", actual_cost: "", estimate_to_complete: "", percent_complete: "", actual_hours: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await post(`/api/projects/${projectId}/snapshots`, f);
      setF({ period_end: "", actual_cost: "", estimate_to_complete: "", percent_complete: "", actual_hours: "" });
      onSaved();
    } catch (err) { setError((err as Error).message); } finally { setBusy(false); }
  };
  const input = (k: keyof typeof f, label: string, type = "number", extra: Record<string, string> = {}) => (
    <div><label className="label" htmlFor={k}>{label}</label>
      <input id={k} className="input" type={type} value={f[k]} onChange={set(k)} required {...extra} /></div>
  );
  return (
    <form onSubmit={submit} className="card p-5">
      <h2 className="section-title">Registrér økonomisk snapshot</h2>
      <p className="mb-4 text-xs text-rock-500">Registreringen udløser automatisk en ny risikovurdering.</p>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {input("period_end", "Periodens udgang", "date")}
        {input("actual_cost", "Akkumuleret Actual Cost (kr.)", "number", { min: "0", step: "0.01" })}
        {input("estimate_to_complete", "Estimate to Complete (kr.)", "number", { min: "0", step: "0.01" })}
        {input("percent_complete", "Færdiggørelsesgrad (%)", "number", { min: "0", max: "100", step: "0.01" })}
        {input("actual_hours", "Akkumulerede timer", "number", { min: "0", step: "0.1" })}
      </div>
      {error && <p className="mt-3 notice border-lava-600 bg-lava-50 text-lava-800">{error}</p>}
      <button className="btn-primary mt-4" disabled={busy}>{busy ? "Gemmer og vurderer…" : "Gem snapshot"}</button>
    </form>
  );
}

export default function ProjectDetailPage() {
  const { id } = useParams();
  const { can } = useAuth();
  const project = useApi<Project>(`/api/projects/${id}`);
  const assessments = useApi<Assessment[]>(`/api/risk-assessments?project_id=${id}`);
  const alerts = useApi<Alert[]>(`/api/risk-alerts?project_id=${id}`);
  const reloadAll = () => { project.reload(); assessments.reload(); alerts.reload(); };

  const chart = useMemo(() => {
    const p = project.data;
    if (!p?.snapshots) return [];
    const bySnap = new Map((assessments.data ?? []).map((a) => [a.snapshot_id, a]));
    return p.snapshots.map((s) => ({
      period: s.period_end.slice(0, 7),
      burn: +(s.actual_cost / p.working_budget * 100).toFixed(1),
      progress: s.percent_complete,
      risk: bySnap.has(s.id) ? +(bySnap.get(s.id)!.probability * 100).toFixed(1) : null,
    }));
  }, [project.data, assessments.data]);

  if (project.loading && !project.data) return <Loading />;
  if (project.error) return <ErrorBox message={project.error} onRetry={project.reload} />;
  const p = project.data!;
  const latestA = assessments.data?.[0];
  const activeAlert = alerts.data?.find((a) => a.status !== "CLOSED");

  return (
    <>
      <Link to="/projects" className="text-sm text-rock-500 hover:text-rock-800">← Projects</Link>
      <PageHeader title={`${p.project_number} · ${p.name}`}
        subtitle={`${PROJECT_TYPES[p.project_type] ?? p.project_type} · ${p.project_manager} · ${dateDk(p.start_date)} – ${dateDk(p.planned_end_date)}`}
        action={<StatusBadge status={p.status} />} />

      {activeAlert && (
        <div className="notice mb-6 flex flex-wrap items-center justify-between gap-2 border-lava-600 bg-lava-50 text-lava-800">
          <span>Aktiv risikoalarm ({activeAlert.priority === "CRITICAL" ? "kritisk" : "høj"} prioritet) – sandsynlighed {prob(activeAlert.latest_probability)}.</span>
          <Link to={`/risk-alerts/${activeAlert.id}`} className="font-medium underline">Gå til alarm</Link>
        </div>
      )}

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <Kpi label="Working Budget" value={mio(p.working_budget)} />
        <Kpi label="Actual Cost" value={p.latest ? mio(p.latest.actual_cost) : "–"} hint={p.latest ? `${pct(p.latest.actual_cost / p.working_budget * 100)} af budget` : undefined} />
        <Kpi label="Fremdrift" value={p.latest ? pct(p.latest.percent_complete) : "–"} />
        <Kpi label="Rapporteret EAC" value={p.latest ? mio(p.latest.estimate_at_completion) : "–"} tone={p.latest && p.latest.budget_variance < 0 ? "bad" : "default"} />
        <Kpi label="ML-risiko (seneste)" value={latestA ? prob(latestA.probability) : "–"} tone={latestA?.risk_level === "HIGH" ? "bad" : "default"} hint={latestA ? `Model ${latestA.model_version}` : "Ingen vurdering"} />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <section className="card p-5 lg:col-span-2">
          <h2 className="section-title">Budgetforbrug, fremdrift og risiko over tid</h2>
          <p className="mb-4 text-xs text-rock-500">Når budgetforbruget løber fra fremdriften, stiger sandsynligheden for overskridelse.</p>
          {chart.length === 0 ? <Empty title="Ingen snapshots endnu" text="Registrér det første snapshot herunder." /> : (
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={chart}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART.grid} vertical={false} />
                <XAxis dataKey="period" tick={{ fontSize: 11, fill: CHART.axis }} />
                <YAxis tick={{ fontSize: 11, fill: CHART.axis }} domain={[0, (max: number) => Math.max(100, Math.ceil(max / 10) * 10)]} tickFormatter={(v) => `${v} %`} />
                <Tooltip formatter={(v) => `${v} %`} />
                <Legend wrapperStyle={{ fontSize: 12 }} itemSorter={null} />
                <Line isAnimationActive={false} dataKey="burn" name="Budgetforbrug" stroke={CHART.ink} strokeWidth={2} dot={false} />
                <Line isAnimationActive={false} dataKey="progress" name="Fremdrift" stroke="#2D657D" strokeWidth={2.5} dot={false} />
                <Line isAnimationActive={false} dataKey="risk" name="ML-sandsynlighed" stroke={CHART.risk} strokeWidth={2} strokeDasharray="5 3" dot={{ r: 2 }} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </section>
        <section className="card p-5">
          <h2 className="section-title">Hvorfor denne vurdering?</h2>
          <p className="mb-4 text-xs text-rock-500">Største bidrag til seneste score (procentpoint ift. et typisk projekt)</p>
          {!latestA ? <Empty title="Ingen vurdering" /> : (
            <ul className="space-y-3">
              {latestA.factors.map((f) => (
                <li key={f.feature}>
                  <div className="flex justify-between text-xs"><span className="text-rock-700">{FEATURE_LABELS[f.feature] ?? f.feature}</span>
                    <span className={`tabular-nums font-medium ${f.contribution > 0 ? "text-lava-700" : "text-life-700"}`}>{f.contribution > 0 ? "+" : ""}{f.contribution.toLocaleString("da-DK")} pp</span></div>
                  <div className="mt-1 h-1.5 bg-rock-100"><div className={`h-1.5 ${f.contribution > 0 ? "bg-lava-600" : "bg-life-600"}`} style={{ width: `${Math.min(100, Math.abs(f.contribution) * 2)}%` }} /></div>
                </li>
              ))}
              <li className="pt-2 text-xs text-rock-500">Traditionel EAC-regel: {latestA.baseline_flag ? "flager projektet" : "flager ikke projektet"}</li>
            </ul>
          )}
        </section>
      </div>

      {p.status === "ACTIVE" && can("ADMIN", "PROJECT_MANAGER", "CONTROLLER") && <div className="mt-6"><SnapshotForm projectId={p.id} onSaved={reloadAll} /></div>}

      <section className="card mt-6 overflow-hidden">
        <div className="section-head"><h2 className="section-title">Historik: snapshots og vurderinger</h2></div>
        {!p.snapshots?.length ? <Empty title="Ingen historik endnu" /> : (
          <div className="overflow-x-auto">
            <table className="min-w-full">
              <thead><tr>
                <th className="th">Periode</th><th className="th text-right">Actual Cost</th><th className="th text-right">ETC</th><th className="th text-right">EAC</th>
                <th className="th text-right">Afvigelse</th><th className="th text-right">Fremdrift</th><th className="th text-right">CPI</th><th className="th text-right">Timer</th><th className="th">ML-risiko</th>
              </tr></thead>
              <tbody className="divide-y divide-rock-200">
                {[...p.snapshots].reverse().map((s) => {
                  const a = assessments.data?.find((x) => x.snapshot_id === s.id);
                  return (
                    <tr key={s.id}>
                      <td className="td">{dateDk(s.period_end)}</td>
                      <td className="td text-right tabular-nums">{money(s.actual_cost)}</td>
                      <td className="td text-right tabular-nums">{money(s.estimate_to_complete)}</td>
                      <td className="td text-right tabular-nums">{money(s.estimate_at_completion)}</td>
                      <td className={`td text-right tabular-nums ${s.budget_variance < 0 ? "text-lava-700" : ""}`}>{money(s.budget_variance)}</td>
                      <td className="td text-right tabular-nums">{pct(s.percent_complete, 1)}</td>
                      <td className="td text-right tabular-nums">{s.cost_performance_index?.toLocaleString("da-DK") ?? "–"}</td>
                      <td className="td text-right tabular-nums">{s.actual_hours.toLocaleString("da-DK")}</td>
                      <td className="td">{a ? <span className="inline-flex gap-2"><span className="tabular-nums">{prob(a.probability)}</span><RiskBadge level={a.risk_level} /></span> : "–"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
