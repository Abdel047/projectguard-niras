import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import type { Assessment, Project } from "../api";
import { Empty, ErrorBox, FEATURE_LABELS, Kpi, Loading, PageHeader, RiskBadge, dateTimeDk, prob, useApi } from "../lib";

export default function AssessmentsPage() {
  const [level, setLevel] = useState("");
  const list = useApi<Assessment[]>(`/api/risk-assessments${level ? `?level=${level}` : ""}`);
  const projects = useApi<Project[]>("/api/projects");
  const model = useApi<Record<string, unknown>>("/api/model-info");
  const [selected, setSelected] = useState<Assessment | null>(null);
  const names = useMemo(() => new Map((projects.data ?? []).map((p) => [p.id, p])), [projects.data]);

  const stats = useMemo(() => {
    const d = list.data ?? [];
    const ml = d.filter((a) => a.risk_level === "HIGH").length;
    const rule = d.filter((a) => a.baseline_flag).length;
    const mlOnly = d.filter((a) => a.risk_level === "HIGH" && !a.baseline_flag).length;
    return { n: d.length, ml, rule, mlOnly };
  }, [list.data]);

  return (
    <>
      <Link to="/settings" className="text-sm text-rock-500 hover:text-rock-800">← Indstillinger</Link>
      <PageHeader title="Risikovurderinger" subtitle="Prædiktive vurderinger fra RiskPredictionService. Historiske vurderinger kan ikke ændres." />
      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Kpi label="Vurderinger (viste)" value={String(stats.n)} />
        <Kpi label="Høj risiko ifølge ML" value={String(stats.ml)} />
        <Kpi label="Flaget af traditionel EAC-regel" value={String(stats.rule)} />
        <Kpi label="Kun fanget af ML" value={String(stats.mlOnly)} hint="Høj ML-risiko, men EAC-reglen flager ikke" />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="card overflow-hidden lg:col-span-2">
          <div className="section-head">
            <h2 className="section-title">Vurderinger</h2>
            <select aria-label="Filtrér på risikoniveau" className="input w-auto" value={level} onChange={(e) => setLevel(e.target.value)}>
              <option value="">Alle niveauer</option><option value="HIGH">Høj</option><option value="MEDIUM">Middel</option><option value="LOW">Lav</option>
            </select>
          </div>
          {list.loading && !list.data ? <Loading /> : list.error ? <div className="p-4"><ErrorBox message={list.error} /></div> :
            !list.data?.length ? <Empty title="Ingen vurderinger" text="Vurderinger oprettes automatisk, når der registreres økonomi." /> : (
            <div className="max-h-[620px] overflow-auto">
              <table className="min-w-full">
                <thead className="sticky top-0"><tr>
                  <th className="th">Tidspunkt</th><th className="th">Projekt</th><th className="th text-right">Sandsynlighed</th><th className="th">Niveau</th><th className="th">EAC-regel</th>
                </tr></thead>
                <tbody className="divide-y divide-rock-200">
                  {list.data.map((a) => (
                    <tr key={a.id} onClick={() => setSelected(a)} className={`cursor-pointer hover:bg-spirit-50 ${selected?.id === a.id ? "bg-spirit-50" : ""}`}>
                      <td className="td text-rock-500">{dateTimeDk(a.assessed_at)}</td>
                      <td className="td"><Link onClick={(e) => e.stopPropagation()} to={`/projects/${a.project_id}`} className="link">{names.get(a.project_id)?.project_number ?? "…"}</Link></td>
                      <td className="td text-right font-medium tabular-nums">{prob(a.probability)}</td>
                      <td className="td"><RiskBadge level={a.risk_level} /></td>
                      <td className="td text-rock-500">{a.baseline_flag ? "Flager" : "–"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <aside className="space-y-6">
          <section className="card p-5">
            <h2 className="section-title">Detaljer</h2>
            {!selected ? <p className="mt-2 text-sm text-rock-500">Vælg en vurdering i tabellen.</p> : (
              <div className="mt-3 space-y-3 text-sm">
                <div className="flex justify-between"><span className="text-rock-500">Sandsynlighed</span><span className="font-semibold">{prob(selected.probability)}</span></div>
                <div className="flex justify-between"><span className="text-rock-500">Modelversion</span><span className="font-mono text-xs">{selected.model_version}</span></div>
                <div className="flex justify-between"><span className="text-rock-500">Snapshot</span><span className="font-mono text-xs">{selected.snapshot_id.slice(0, 8)}…</span></div>
                <h3 className="pt-2 text-xs font-semibold text-rock-500 uppercase">Risikofaktorer</h3>
                {selected.factors.map((f) => (
                  <div key={f.feature} className="flex justify-between text-xs">
                    <span>{FEATURE_LABELS[f.feature] ?? f.feature} <span className="text-rock-400">({Number(f.value).toLocaleString("da-DK", { maximumFractionDigits: 2 })})</span></span>
                    <span className={f.contribution > 0 ? "text-lava-700" : "text-life-700"}>{f.contribution > 0 ? "+" : ""}{f.contribution} pp</span>
                  </div>
                ))}
              </div>
            )}
          </section>
          <section className="card p-5 text-sm">
            <h2 className="section-title">Model</h2>
            {model.data ? (
              <dl className="mt-3 space-y-2 text-xs">
                <div><dt className="text-rock-500">Version</dt><dd className="font-mono">{String(model.data.model_version)}</dd></div>
                <div><dt className="text-rock-500">Algoritme</dt><dd>{String(model.data.algorithm)}</dd></div>
                <div><dt className="text-rock-500">Målvariabel</dt><dd>{String(model.data.target)}</dd></div>
                <div><dt className="text-rock-500">Trænet</dt><dd>{String(model.data.trained_at)}</dd></div>
                <div className="notice border-sun-500 bg-sun-50 px-3 py-2 text-sun-900">{String(model.data.training_data)}</div>
              </dl>
            ) : <Loading />}
          </section>
        </aside>
      </div>
    </>
  );
}
