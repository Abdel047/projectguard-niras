import { useMemo, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { post, type Assessment, type Project } from "../api";
import { useAuth } from "../auth";
import { Empty, ErrorBox, Loading, PageHeader, PROJECT_TYPES, RiskBadge, StatusBadge, mio, pct, prob, useApi } from "../lib";

function CreateProject({ onClose }: { onClose: () => void }) {
  const nav = useNavigate();
  const [form, setForm] = useState({
    project_number: "", name: "", project_type: "BUILDINGS", project_manager: "",
    start_date: "", planned_end_date: "", working_budget: "", planned_hours: "", contract_value: "",
  });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const p = await post<Project>("/api/projects", form);
      nav(`/projects/${p.id}`);
    } catch (err) { setError((err as Error).message); } finally { setBusy(false); }
  };

  const field = (k: keyof typeof form, label: string, type = "text", extra: Record<string, string> = {}) => (
    <div>
      <label className="label" htmlFor={k}>{label}</label>
      <input id={k} className="input" type={type} value={form[k]} onChange={set(k)} required {...extra} />
    </div>
  );

  return (
    <form onSubmit={submit} className="card mb-6 p-5">
      <h2 className="mb-4 text-sm font-semibold">Opret projekt</h2>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {field("project_number", "Projektnummer", "text", { placeholder: "PG-27001", pattern: "[A-Za-z0-9\\-_.]+" })}
        {field("name", "Projektnavn")}
        <div>
          <label className="label" htmlFor="type">Projekttype</label>
          <select id="type" className="input" value={form.project_type} onChange={set("project_type")}>
            {Object.entries(PROJECT_TYPES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </div>
        {field("project_manager", "Projektleder")}
        {field("start_date", "Startdato", "date")}
        {field("planned_end_date", "Planlagt slutdato", "date")}
        {field("working_budget", "Working Budget (kr.)", "number", { min: "1", step: "0.01" })}
        {field("planned_hours", "Planlagte timer", "number", { min: "1", step: "0.1" })}
        {field("contract_value", "Kontraktværdi (kr.)", "number", { min: "0", step: "0.01" })}
      </div>
      {error && <p className="mt-4 rounded-md bg-red-50 p-2 text-sm text-red-700">{error}</p>}
      <div className="mt-5 flex gap-2">
        <button className="btn-primary" disabled={busy}>{busy ? "Gemmer…" : "Opret projekt"}</button>
        <button type="button" className="btn-secondary" onClick={onClose}>Annullér</button>
      </div>
    </form>
  );
}

export default function ProjectsPage() {
  const { can } = useAuth();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [type, setType] = useState("");
  const [creating, setCreating] = useState(false);
  const q = new URLSearchParams({ ...(search && { search }), ...(status && { status }), ...(type && { project_type: type }) });
  const projects = useApi<Project[]>(`/api/projects?${q}`);
  const assessments = useApi<Assessment[]>("/api/risk-assessments");

  // Seneste vurdering pr. projekt (listen er sorteret nyeste først)
  const latest = useMemo(() => {
    const m = new Map<string, Assessment>();
    for (const a of assessments.data ?? []) if (!m.has(a.project_id)) m.set(a.project_id, a);
    return m;
  }, [assessments.data]);

  return (
    <>
      <PageHeader title="Projects" subtitle="Projekter, budgetgrundlag og seneste økonomiske status"
        action={can("ADMIN", "CONTROLLER") && !creating && <button className="btn-primary" onClick={() => setCreating(true)}>+ Opret projekt</button>} />
      {creating && <CreateProject onClose={() => setCreating(false)} />}

      <div className="card mb-4 flex flex-wrap gap-3 p-4">
        <input className="input max-w-xs" placeholder="Søg på nummer, navn eller projektleder" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select className="input w-auto" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">Alle statusser</option><option value="ACTIVE">Aktive</option><option value="COMPLETED">Afsluttede</option>
        </select>
        <select className="input w-auto" value={type} onChange={(e) => setType(e.target.value)}>
          <option value="">Alle typer</option>
          {Object.entries(PROJECT_TYPES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </div>

      <div className="card overflow-hidden">
        {projects.loading && !projects.data ? <Loading /> : projects.error ? <div className="p-4"><ErrorBox message={projects.error} onRetry={projects.reload} /></div> :
          !projects.data?.length ? <Empty title="Ingen projekter matcher filtrene" text="Ret søgningen, eller opret et nyt projekt." /> : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200">
              <thead className="bg-slate-50"><tr>
                <th className="th">Projekt</th><th className="th">Type</th><th className="th">Status</th>
                <th className="th text-right">Budget</th><th className="th text-right">Fremdrift</th><th className="th text-right">Budgetforbrug</th>
                <th className="th text-right">Afvigelse (EAC)</th><th className="th text-right">Risiko</th>
              </tr></thead>
              <tbody className="divide-y divide-slate-100">
                {projects.data.map((p) => {
                  const a = latest.get(p.id);
                  const burn = p.latest ? (p.latest.actual_cost / p.working_budget) * 100 : null;
                  return (
                    <tr key={p.id} className="hover:bg-slate-50">
                      <td className="td"><Link to={`/projects/${p.id}`} className="font-medium text-teal-800 hover:underline">{p.project_number}</Link>
                        <div className="text-xs text-slate-500">{p.name} · {p.project_manager}</div></td>
                      <td className="td text-slate-600">{PROJECT_TYPES[p.project_type] ?? p.project_type}</td>
                      <td className="td"><StatusBadge status={p.status} /></td>
                      <td className="td text-right tabular-nums">{mio(p.working_budget)}</td>
                      <td className="td text-right tabular-nums">{p.latest ? pct(p.latest.percent_complete) : "–"}</td>
                      <td className={`td text-right tabular-nums ${burn !== null && p.latest && burn > p.latest.percent_complete + 10 ? "text-red-700" : ""}`}>{burn !== null ? pct(burn) : "–"}</td>
                      <td className={`td text-right tabular-nums ${p.latest && p.latest.budget_variance < 0 ? "text-red-700" : ""}`}>{p.latest ? mio(p.latest.budget_variance) : "–"}</td>
                      <td className="td text-right">{a ? <span className="inline-flex items-center gap-2"><span className="tabular-nums text-slate-600">{prob(a.probability)}</span><RiskBadge level={a.risk_level} /></span> : <span className="text-slate-400">Ikke vurderet</span>}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
