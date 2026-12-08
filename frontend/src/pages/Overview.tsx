import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Overview } from "../api";
import { Empty, ErrorBox, Kpi, Loading, PageHeader, RiskBadge, mio, pct, prob, useApi, CHART, RISK_HEX } from "../lib";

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
        <Kpi label="Gns. risiko, aktive projekter" value={prob(data.avg_current_probability)} hint="Seneste vurdering pr. projekt" />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <section className="card p-5">
          <h2 className="section-title">Risikoudvikling over tid</h2>
          <p className="mb-4 text-xs text-rock-500">Antal vurderinger pr. risikoniveau pr. måned</p>
          {trend.length === 0 ? <Empty title="Ingen vurderinger endnu" /> : (
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={trend}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART.grid} vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: CHART.axis }} />
                <YAxis tick={{ fontSize: 11, fill: CHART.axis }} allowDecimals={false} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} itemSorter={null} />
                <Bar isAnimationActive={false} dataKey="low" name="Lav" stackId="a" fill={RISK_HEX.LOW} />
                <Bar isAnimationActive={false} dataKey="medium" name="Middel" stackId="a" fill={RISK_HEX.MEDIUM} />
                <Bar isAnimationActive={false} dataKey="high" name="Høj" stackId="a" fill={RISK_HEX.HIGH} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </section>
        <section className="card p-5">
          <h2 className="section-title">Gennemsnitlig sandsynlighed for budgetoverskridelse</h2>
          <p className="mb-4 text-xs text-rock-500">Alle vurderinger pr. måned</p>
          {trend.length === 0 ? <Empty title="Ingen vurderinger endnu" /> : (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={trend}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART.grid} vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: CHART.axis }} />
                <YAxis tick={{ fontSize: 11, fill: CHART.axis }} domain={[0, 1]} tickFormatter={(v) => `${Math.round(v * 100)} %`} />
                <Tooltip formatter={(v) => prob(Number(v))} />
                <Line isAnimationActive={false} type="monotone" dataKey="avg_probability" name="Gns. sandsynlighed" stroke={CHART.spirit} strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </section>
      </div>

      <section className="card mt-6 overflow-hidden">
        <div className="section-head">
          <h2 className="section-title">Projekter med højest risiko</h2>
        </div>
        {data.top_risks.length === 0 ? <Empty title="Ingen vurderede projekter" /> : (
          <div className="overflow-x-auto">
            <table className="min-w-full">
              <thead><tr>
                <th className="th">Projekt</th><th className="th">Projektleder</th><th className="th text-right">Fremdrift</th>
                <th className="th text-right">Budgetafvigelse</th><th className="th text-right">Sandsynlighed</th><th className="th">Niveau</th>
              </tr></thead>
              <tbody className="divide-y divide-rock-200">
                {data.top_risks.map((r) => (
                  <tr key={r.project_id} className="hover:bg-spirit-50">
                    <td className="td"><Link className="link" to={`/projects/${r.project_id}`}>{r.project_number}</Link> <span className="text-rock-500">{r.name}</span></td>
                    <td className="td text-rock-500">{r.project_manager}</td>
                    <td className="td text-right tabular-nums">{pct(r.percent_complete)}</td>
                    <td className={`td text-right tabular-nums ${r.budget_variance < 0 ? "text-lava-700" : ""}`}>{mio(r.budget_variance)}</td>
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
