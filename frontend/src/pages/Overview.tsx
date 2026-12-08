import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Overview } from "../api";
import { Empty, ErrorBox, Kpi, Loading, PageHeader, RiskBadge, mio, pct, prob, useApi } from "../lib";

export default function OverviewPage() {
  const { data, error, loading, reload } = useApi<Overview>("/api/portfolio/overview");
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;
  if (!data) return null;
  const trend = data.risk_trend.slice(-18);

  return (
    <>
      <PageHeader title="Overview" subtitle="Porteføljens økonomiske status og risikobillede for aktive projekter" />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Kpi label="Aktive projekter" value={String(data.active_projects)} />
        <Kpi label="Samlet Working Budget" value={mio(data.total_budget)} />
        <Kpi label="Actual Cost til dato" value={mio(data.actual_cost)} hint={data.total_budget ? `${pct((data.actual_cost / data.total_budget) * 100)} af budget` : undefined} />
        <Kpi label="Estimate at Completion" value={mio(data.estimate_at_completion)} hint="Projektledernes rapporterede EAC" />
        <Kpi label="Budgetafvigelse (budget − EAC)" value={mio(data.budget_variance)} tone={data.budget_variance < 0 ? "bad" : "good"} />
        <Kpi label="Højrisikoprojekter (ML)" value={String(data.high_risk_projects)} tone={data.high_risk_projects ? "bad" : "default"} hint="Seneste vurdering = høj" />
        <Kpi label="Aktive risikoalarmer" value={String(data.active_alerts)} tone={data.active_alerts ? "bad" : "default"} />
        <Kpi label="Gns. risiko seneste måned" value={trend.length ? prob(trend[trend.length - 1].avg_probability) : "–"} />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <section className="card p-5">
          <h2 className="text-sm font-semibold">Risikoudvikling over tid</h2>
          <p className="mb-4 text-xs text-slate-500">Antal vurderinger pr. risikoniveau pr. måned</p>
          {trend.length === 0 ? <Empty title="Ingen vurderinger endnu" /> : (
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="low" name="Lav" stackId="a" fill="#10b981" />
                <Bar dataKey="medium" name="Middel" stackId="a" fill="#f59e0b" />
                <Bar dataKey="high" name="Høj" stackId="a" fill="#dc2626" />
              </BarChart>
            </ResponsiveContainer>
          )}
        </section>
        <section className="card p-5">
          <h2 className="text-sm font-semibold">Gennemsnitlig sandsynlighed for budgetoverskridelse</h2>
          <p className="mb-4 text-xs text-slate-500">Alle vurderinger pr. måned</p>
          {trend.length === 0 ? <Empty title="Ingen vurderinger endnu" /> : (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} domain={[0, 1]} tickFormatter={(v) => `${Math.round(v * 100)}%`} />
                <Tooltip formatter={(v) => prob(Number(v))} />
                <Line type="monotone" dataKey="avg_probability" name="Gns. sandsynlighed" stroke="#0f766e" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </section>
      </div>

      <section className="card mt-6 overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-4">
          <h2 className="text-sm font-semibold">Projekter med højest risiko</h2>
        </div>
        {data.top_risks.length === 0 ? <Empty title="Ingen vurderede projekter" /> : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200">
              <thead className="bg-slate-50"><tr>
                <th className="th">Projekt</th><th className="th">Projektleder</th><th className="th text-right">Fremdrift</th>
                <th className="th text-right">Budgetafvigelse</th><th className="th text-right">Sandsynlighed</th><th className="th">Niveau</th>
              </tr></thead>
              <tbody className="divide-y divide-slate-100">
                {data.top_risks.map((r) => (
                  <tr key={r.project_id} className="hover:bg-slate-50">
                    <td className="td"><Link className="font-medium text-teal-800 hover:underline" to={`/projects/${r.project_id}`}>{r.project_number}</Link> <span className="text-slate-600">{r.name}</span></td>
                    <td className="td text-slate-600">{r.project_manager}</td>
                    <td className="td text-right tabular-nums">{pct(r.percent_complete)}</td>
                    <td className={`td text-right tabular-nums ${r.budget_variance < 0 ? "text-red-700" : ""}`}>{mio(r.budget_variance)}</td>
                    <td className="td text-right font-medium tabular-nums">{prob(r.probability)}</td>
                    <td className="td"><RiskBadge level={r.risk_level} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
