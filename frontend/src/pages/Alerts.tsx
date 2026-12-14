import { useMemo, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { post, type Alert, type Project } from "../api";
import { useAuth } from "../auth";
import { Empty, ErrorBox, Loading, PageHeader, StatusBadge, dateDk, dateTimeDk, prob, useApi } from "../lib";

const STATUS_DA: Record<string, string> = { OPEN: "Åben", IN_PROGRESS: "I gang", CLOSED: "Afsluttet" };

function AlertDetail({ alert, project, onChanged }: { alert: Alert; project?: Project; onChanged: () => void }) {
  const { can, user } = useAuth();
  const [desc, setDesc] = useState("");
  const [responsible, setResponsible] = useState(user?.full_name ?? "");
  const [due, setDue] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const manage = can("ADMIN", "PROJECT_MANAGER") && alert.status !== "CLOSED";

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try { await fn(); onChanged(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  const addAction = (e: FormEvent) => {
    e.preventDefault();
    run(async () => {
      await post(`/api/risk-alerts/${alert.id}/actions`, { description: desc, responsible, due_date: due || null });
      setDesc(""); setDue("");
    });
  };
  const close = (e: FormEvent) => { e.preventDefault(); run(() => post(`/api/risk-alerts/${alert.id}/close`, { note })); };

  return (
    <div className="card p-5">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold">{project ? <Link className="link" to={`/projects/${project.id}`}>{project.project_number} · {project.name}</Link> : "Projekt"}</h2>
          <p className="mt-1 text-xs text-rock-500">Oprettet {dateTimeDk(alert.created_at)} · ansvarlig: {alert.owner}</p>
        </div>
        <div className="flex gap-2"><StatusBadge status={alert.priority} /><StatusBadge status={alert.status} /></div>
      </div>
      <p className="mt-4 text-sm"><span className="font-semibold">Hvorfor:</span> ML-modellen vurderer, at der er <span className="font-semibold">{prob(alert.latest_probability)}</span> sandsynlighed for, at projektet ender mere end 5 % over budget. Det er over grænsen for høj risiko. {project && <Link className="link" to={`/projects/${project.id}`}>Se risikofaktorerne på projektet</Link>}</p>

      <h3 className="mt-6 text-xs font-semibold text-rock-500 uppercase">Korrigerende handlinger</h3>
      {alert.actions.length === 0 ? <p className="mt-2 text-sm text-rock-500">Ingen handlinger registreret endnu.</p> : (
        <ul className="mt-2 divide-y divide-rock-200 border border-rock-200">
          {alert.actions.map((a) => (
            <li key={a.id} className="p-3 text-sm">
              <p>{a.description}</p>
              <p className="mt-1 text-xs text-rock-500">Ansvarlig: {a.responsible}{a.due_date && ` · frist ${dateDk(a.due_date)}`} · registreret af {a.registered_by} {dateTimeDk(a.registered_at)}</p>
            </li>
          ))}
        </ul>
      )}

      {manage && (
        <form onSubmit={addAction} className="mt-4 space-y-3 border border-rock-200 bg-rock-50 p-4">
          <label className="label" htmlFor="desc">Ny handling</label>
          <textarea id="desc" className="input" rows={2} value={desc} onChange={(e) => setDesc(e.target.value)} required minLength={3} placeholder="Fx: Gennemgå ETC med fagansvarlige og forbered ændringsordre" />
          <div className="grid gap-3 sm:grid-cols-2">
            <div><label className="label" htmlFor="resp">Ansvarlig</label><input id="resp" className="input" value={responsible} onChange={(e) => setResponsible(e.target.value)} required /></div>
            <div><label className="label" htmlFor="due">Frist</label><input id="due" type="date" className="input" value={due} onChange={(e) => setDue(e.target.value)} /></div>
          </div>
          <button className="btn-primary" disabled={busy}>Registrér handling</button>
        </form>
      )}
      {manage && alert.actions.length > 0 && (
        <form onSubmit={close} className="mt-4 flex flex-wrap items-end gap-3">
          <div className="min-w-64 flex-1"><label className="label" htmlFor="note">Begrundelse for afslutning</label>
            <input id="note" className="input" value={note} onChange={(e) => setNote(e.target.value)} required minLength={3} /></div>
          <button className="btn-secondary" disabled={busy}>Afslut alarm</button>
        </form>
      )}
      {error && <p className="mt-3 notice border-lava-600 bg-lava-50 text-lava-800">{error}</p>}
      {alert.closure_note && <p className="mt-4 notice border-rock-400 bg-rock-100">Afsluttet {alert.closed_at && dateTimeDk(alert.closed_at)}: {alert.closure_note}</p>}

      <h3 className="mt-6 text-xs font-semibold text-rock-500 uppercase">Historik</h3>
      <ol className="mt-2 space-y-1 text-xs text-rock-500">
        {alert.history.map((h, i) => <li key={i}>{dateTimeDk(h.changed_at)} · {h.from_status ? STATUS_DA[h.from_status] ?? h.from_status : "Oprettet"} → {STATUS_DA[h.to_status] ?? h.to_status} · {h.changed_by}{h.note && ` · ${h.note}`}</li>)}
      </ol>
    </div>
  );
}

export default function AlertsPage() {
  const { id } = useParams();
  const nav = useNavigate();
  const [status, setStatus] = useState("");
  const alerts = useApi<Alert[]>(`/api/risk-alerts${status ? `?status=${status}` : ""}`);
  const projects = useApi<Project[]>("/api/projects");
  const byId = useMemo(() => new Map((projects.data ?? []).map((p) => [p.id, p])), [projects.data]);
  const selected = alerts.data?.find((a) => a.id === id);

  return (
    <>
      <PageHeader title="Risikoalarmer" subtitle="En alarm oprettes automatisk, når et projekt vurderes til høj risiko. Et projekt har højst én åben alarm ad gangen." />
      <div className="grid gap-6 lg:grid-cols-5">
        <div className="card overflow-hidden lg:col-span-2">
          <div className="section-head px-4">
            <h2 className="section-title">Alarmer ({alerts.data?.length ?? 0})</h2>
            <select aria-label="Filtrér alarmer på status" className="input w-auto" value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">Alle</option><option value="OPEN">Åbne</option><option value="IN_PROGRESS">I gang</option><option value="CLOSED">Afsluttede</option>
            </select>
          </div>
          {alerts.loading && !alerts.data ? <Loading /> : alerts.error ? <div className="p-4"><ErrorBox message={alerts.error} /></div> :
            !alerts.data?.length ? <Empty title="Ingen alarmer" text="Der er ingen alarmer med det valgte filter." /> : (
            <ul className="max-h-[680px] divide-y divide-rock-200 overflow-auto">
              {[...alerts.data].sort((a, b) => Number(b.priority === "CRITICAL") - Number(a.priority === "CRITICAL") || b.latest_probability - a.latest_probability).map((a) => {
                const p = byId.get(a.project_id);
                return (
                  <li key={a.id}>
                    <button onClick={() => nav(`/risk-alerts/${a.id}`)} className={`w-full px-4 py-3 text-left hover:bg-spirit-50 ${a.id === id ? "bg-spirit-50" : ""}`}>
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-medium">{p?.project_number ?? "…"} <span className="font-normal text-rock-500">{p?.name}</span></span>
                        <StatusBadge status={a.status} />
                      </div>
                      <div className="mt-1 flex items-center gap-2 text-xs text-rock-500">
                        <StatusBadge status={a.priority} /> {prob(a.latest_probability)} · {a.owner} · {a.actions.length} {a.actions.length === 1 ? "handling" : "handlinger"}
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
        <div className="lg:col-span-3">
          {selected ? <AlertDetail alert={selected} project={byId.get(selected.project_id)} onChanged={alerts.reload} />
            : <div className="card"><Empty title="Vælg en alarm" text="Se risikoen, registrér korrigerende handlinger og afslut alarmen." /></div>}
        </div>
      </div>
    </>
  );
}
