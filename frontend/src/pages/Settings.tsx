import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { put } from "../api";
import { useAuth } from "../auth";
import { ErrorBox, Loading, PageHeader, dateTimeDk, useApi } from "../lib";

const ROLE_DA: Record<string, string> = { ADMIN: "Administrator", PROJECT_MANAGER: "Projektleder", CONTROLLER: "Controller", VIEWER: "Læseadgang" };

const MATRIX: [string, boolean[]][] = [
  ["Læse projekter, vurderinger og alarmer", [true, true, true, true]],
  ["Oprette projekter", [true, false, true, false]],
  ["Registrere økonomiske snapshots", [true, true, true, false]],
  ["Køre risikovurdering manuelt", [true, true, true, false]],
  ["Registrere handlinger og afslutte alarmer", [true, true, false, false]],
  ["Ændre risikogrænser og se audit log", [true, false, false, false]],
];

function Thresholds() {
  const { can } = useAuth();
  const t = useApi<{ medium: number; high: number }>("/api/settings/risk-thresholds");
  const [medium, setMedium] = useState("");
  const [high, setHigh] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  useEffect(() => { if (t.data) { setMedium(String(t.data.medium)); setHigh(String(t.data.high)); } }, [t.data]);
  const save = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await put("/api/settings/risk-thresholds", { medium: Number(medium), high: Number(high) });
      setMsg({ ok: true, text: "Grænserne er gemt og gælder for nye vurderinger." });
    } catch (err) { setMsg({ ok: false, text: (err as Error).message }); }
  };
  if (t.loading && !t.data) return <Loading />;
  return (
    <form onSubmit={save} className="card p-5">
      <h2 className="section-title">Risikogrænser</h2>
      <p className="mb-4 text-xs text-rock-500">Sandsynlighed for budgetoverskridelse (&gt; 5 %), der klassificeres som middel og høj. Høj risiko opretter en alarm.</p>
      <div className="grid max-w-md grid-cols-2 gap-3">
        <div><label className="label" htmlFor="m">Middel fra</label><input id="m" className="input" type="number" step="0.01" min="0.01" max="0.98" value={medium} onChange={(e) => setMedium(e.target.value)} disabled={!can("ADMIN")} /></div>
        <div><label className="label" htmlFor="h">Høj fra</label><input id="h" className="input" type="number" step="0.01" min="0.02" max="0.99" value={high} onChange={(e) => setHigh(e.target.value)} disabled={!can("ADMIN")} /></div>
      </div>
      {can("ADMIN") ? <button className="btn-primary mt-4">Gem grænser</button> : <p className="mt-3 text-xs text-rock-500">Kun administratorer kan ændre grænserne.</p>}
      {msg && <p className={`notice mt-3 ${msg.ok ? "border-life-600 bg-life-50 text-life-800" : "border-lava-600 bg-lava-50 text-lava-800"}`}>{msg.text}</p>}
    </form>
  );
}

function AdminPanels() {
  const users = useApi<{ username: string; full_name: string; role: string; is_active: boolean }[]>("/api/users");
  const audit = useApi<{ occurred_at: string; username: string; action: string; entity_type: string; entity_id: string | null }[]>("/api/audit-log?limit=50");
  return (
    <>
      <section className="card overflow-hidden">
        <div className="section-head"><h2 className="section-title">Brugere</h2></div>
        {users.error ? <div className="p-4"><ErrorBox message={users.error} /></div> : !users.data ? <Loading /> : (
          <table className="min-w-full"><thead><tr><th className="th">Bruger</th><th className="th">Navn</th><th className="th">Rolle</th><th className="th">Status</th></tr></thead>
            <tbody className="divide-y divide-rock-200">{users.data.map((u) => <tr key={u.username}><td className="td font-mono text-xs">{u.username}</td><td className="td">{u.full_name}</td><td className="td">{ROLE_DA[u.role] ?? u.role}</td><td className="td">{u.is_active ? "Aktiv" : "Deaktiveret"}</td></tr>)}</tbody></table>
        )}
      </section>
      <section className="card overflow-hidden">
        <div className="section-head"><h2 className="section-title">Audit log (seneste 50)</h2></div>
        {audit.error ? <div className="p-4"><ErrorBox message={audit.error} /></div> : !audit.data ? <Loading /> : (
          <div className="max-h-96 overflow-auto"><table className="min-w-full"><thead className="sticky top-0"><tr><th className="th">Tidspunkt</th><th className="th">Bruger</th><th className="th">Handling</th><th className="th">Objekt</th></tr></thead>
            <tbody className="divide-y divide-rock-200">{audit.data.map((a, i) => <tr key={i}><td className="td text-xs">{dateTimeDk(a.occurred_at)}</td><td className="td text-xs">{a.username}</td><td className="td text-xs">{a.action}</td><td className="td font-mono text-xs">{a.entity_type} {a.entity_id?.slice(0, 8)}</td></tr>)}</tbody></table></div>
        )}
      </section>
    </>
  );
}

export default function SettingsPage() {
  const { can } = useAuth();
  return (
    <>
      <PageHeader title="Indstillinger" subtitle="Risikogrænser, roller og baggrund for risikovurderingerne" />
      <div className="space-y-6">
        <Thresholds />
        <section className="card p-5">
          <h2 className="section-title">Om risikovurderingerne</h2>
          <p className="mt-1 text-sm text-rock-500">Hvordan ML-modellen er testet, og den fulde liste over vurderingerne.</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <Link to="/model" className="btn-secondary">ML-modellen og testresultater</Link>
            <Link to="/risk-assessments" className="btn-secondary">Alle risikovurderinger</Link>
          </div>
        </section>
        <section className="card overflow-hidden">
          <div className="section-head"><h2 className="section-title">Roller og adgangsrettigheder</h2>
            <p className="text-xs text-rock-500">Håndhæves i API'et (least privilege). Brugerfladen skjuler blot knapper, man ikke har adgang til.</p></div>
          <div className="overflow-x-auto"><table className="min-w-full">
            <thead><tr><th className="th">Handling</th><th className="th text-center">Admin</th><th className="th text-center">Projektleder</th><th className="th text-center">Controller</th><th className="th text-center">Læser</th></tr></thead>
            <tbody className="divide-y divide-rock-200">{MATRIX.map(([label, r]) => <tr key={label}><td className="td">{label}</td>{r.map((ok, i) => <td key={i} className={`td text-center ${ok ? "text-spirit-700" : "text-rock-300"}`}>{ok ? "✓" : "–"}</td>)}</tr>)}</tbody>
          </table></div>
        </section>
        {can("ADMIN") && <AdminPanels />}
      </div>
    </>
  );
}
