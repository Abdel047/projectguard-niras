import { Link } from "react-router-dom";
import type { Overview } from "../api";
import { Empty, ErrorBox, Kpi, Loading, PageHeader, RiskBadge, mio, amount, pct, prob, useApi } from "../lib";

// Overblikket viser kun det, man skal handle på i dag. Udvikling over tid og
// sammenligninger på tværs af porteføljen ligger i Power BI-rapporten.
export default function OverviewPage() {
  const { data, error, loading, reload } = useApi<Overview>("/api/portfolio/overview");
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;
  if (!data) return null;
  const attention = data.top_risks.filter((r) => r.risk_level !== "LOW");

  return (
    <>
      <PageHeader title="Overblik" subtitle="Status for de aktive projekter ud fra seneste økonomiske registrering og risikovurdering" />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Kpi label="Aktive projekter" value={String(data.active_projects)} hint={`Samlet budget ${mio(data.total_budget)}`} />
        <Kpi label="Projekter med høj risiko" value={String(data.high_risk_projects)} tone={data.high_risk_projects ? "bad" : "default"}
          hint={data.active_projects ? `${pct((data.high_risk_projects / data.active_projects) * 100)} af de aktive projekter` : undefined} />
        <Kpi label="Åbne risikoalarmer" value={String(data.active_alerts)} tone={data.active_alerts ? "bad" : "default"} hint="Åbne eller under behandling" />
        <Kpi label="Forventet budgetafvigelse" value={mio(data.budget_variance)} tone={data.budget_variance < 0 ? "bad" : "good"} hint="Budget minus forventet slutomkostning" />
      </div>

      <section className="card mt-6 overflow-hidden">
        <div className="section-head">
          <h2 className="section-title">Projekter, der kræver opmærksomhed</h2>
          <span className="text-xs text-rock-500">Middel eller høj risiko, højeste risikoscore først</span>
        </div>
        {attention.length === 0 ? <Empty title="Ingen projekter med forhøjet risiko" /> : (
          <div className="overflow-x-auto">
            <table className="min-w-full">
              <thead><tr>
                <th className="th">Projekt</th><th className="th">Projektleder</th><th className="th text-right">Fremdrift</th>
                <th className="th text-right">Budgetafvigelse</th><th className="th text-right">Risikoscore</th><th className="th">Risiko</th>
              </tr></thead>
              <tbody className="divide-y divide-rock-200">
                {attention.map((r) => (
                  <tr key={r.project_id} className="hover:bg-spirit-50">
                    <td className="td"><Link className="link" to={`/projects/${r.project_id}`}>{r.project_number}</Link> <span className="text-rock-500">{r.name}</span></td>
                    <td className="td text-rock-500">{r.project_manager}</td>
                    <td className="td text-right tabular-nums">{pct(r.percent_complete)}</td>
                    <td className={`td text-right tabular-nums ${r.budget_variance < 0 ? "text-lava-700" : ""}`}>{amount(r.budget_variance)}</td>
                    <td className="td text-right font-medium tabular-nums">{prob(r.probability)}</td>
                    <td className="td"><RiskBadge level={r.risk_level} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <p className="mt-3 text-xs text-rock-500">Risikoscoren er ML-modellens sandsynlighed for, at projektet ender mere end 5 % over budget. Analyser på tværs af porteføljen findes i Power BI-rapporten.</p>
    </>
  );
}
