import { Link } from "react-router-dom";
// Model Information: modeltype, version, faktiske testresultater (fra ml/train.py) og begrænsninger.
import { ErrorBox, FEATURE_LABELS, Kpi, Loading, PageHeader, useApi } from "../lib";

type Cm = { tn: number; fp: number; fn: number; tp: number };
type Metrics = { precision: number; recall: number; f1: number; roc_auc: number; brier: number | null; confusion_matrix: Cm; "at_threshold_0.5"?: Metrics };
type Early = { overrun_projects: number; median_progress_at_first_flag: number; median_months_before_end: number; detected_by_50pct_progress: number; false_alarm_projects: number };
type Info = {
  model_version: string; algorithm: string; trained_at: string; training_data: string; target: string; features: string[];
  high_threshold: number; n_train_projects: number; n_test_projects: number; n_train_snapshots: number; n_test_snapshots: number; positive_rate: number;
  evaluation: null | { cv_on_train: Record<string, { roc_auc_mean: number; roc_auc_std: number }>; test: Record<string, Metrics>; early_detection: Record<string, Early>; generated: string };
};

const MODELS: [string, string][] = [
  ["rule_reported_eac", "EAC-regel"],
  ["rule_cpi", "CPI-regel"],
  ["logistic_regression", "Logistisk regression"],
  ["random_forest", "Random Forest (i drift)"],
];
const n2 = (v: number | null | undefined, d = 3) => (v === null || v === undefined ? "–" : v.toLocaleString("da-DK", { minimumFractionDigits: d, maximumFractionDigits: d }));
const pc = (v: number) => `${(v * 100).toLocaleString("da-DK", { maximumFractionDigits: 1 })} %`;
const rates = (c: Cm) => ({ fpr: c.fp / (c.fp + c.tn), fnr: c.fn / (c.fn + c.tp), acc: (c.tp + c.tn) / (c.tp + c.tn + c.fp + c.fn) });

export default function ModelInfoPage() {
  const { data, error, loading, reload } = useApi<Info>("/api/model-info");
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;
  if (!data) return null;
  const ev = data.evaluation;
  const rf = ev?.test.random_forest;

  return (
    <>
      <Link to="/settings" className="text-sm text-rock-500 hover:text-rock-800">← Indstillinger</Link>
      <PageHeader title="Model" subtitle="Den prædiktive domænetjeneste bag risikovurderingerne: hvad modellen er trænet på, hvor godt den klarer sig på testdata, og hvor grænserne går." />

      <div className="notice mb-6 border-sun-500 bg-sun-50 text-sun-900">
        Alle tal på siden er beregnet på <strong>syntetiske data</strong> ({data.training_data.replace(/^SYNTETISKE data \(/, "").replace(/\).*$/, "")}). De viser, at metoden virker på data med kendte mønstre, ikke at modellen vil præstere tilsvarende på NIRAS-projekter.
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Kpi label="Modelversion" value={data.model_version} hint={`Algoritme: ${data.algorithm.replace("_", " ")}`} />
        <Kpi label="ROC-AUC, testdata" value={rf ? n2(rf.roc_auc) : "–"} hint={ev ? `EAC-regel: ${n2(ev.test.rule_reported_eac.roc_auc)}` : undefined} />
        <Kpi label="Median fremdrift ved første alarm" value={ev ? pc(ev.early_detection.random_forest.median_progress_at_first_flag) : "–"} hint={ev ? `EAC-regel: ${pc(ev.early_detection.rule_reported_eac.median_progress_at_first_flag)}` : undefined} />
        <Kpi label="Høj risiko fra" value={`${Math.round(data.high_threshold * 100)} %`} hint="Kan ændres af administrator" />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <section className="card lg:col-span-2">
          <div className="section-head"><h2 className="section-title">Testresultater pr. metode</h2><span className="text-xs text-rock-500">{data.n_test_projects} projekter / {data.n_test_snapshots.toLocaleString("da-DK")} snapshots, aldrig set under træning</span></div>
          {!ev ? <p className="p-5 text-sm text-rock-500">Evalueringsrapporten for denne modelversion findes ikke ved siden af modelfilen.</p> : (
            <div className="overflow-x-auto">
              <table className="min-w-full">
                <thead><tr>
                  <th className="th">Metode</th><th className="th text-right">Precision</th><th className="th text-right">Recall</th><th className="th text-right">F1</th>
                  <th className="th text-right">Accuracy</th><th className="th text-right">ROC-AUC</th><th className="th text-right">Brier</th><th className="th text-right">Falsk positiv-rate</th><th className="th text-right">Falsk negativ-rate</th>
                </tr></thead>
                <tbody className="divide-y divide-rock-200">
                  {MODELS.map(([k, label]) => {
                    const m = ev.test[k]; if (!m) return null;
                    const r = rates(m.confusion_matrix);
                    return (
                      <tr key={k} className={k === "random_forest" ? "bg-spirit-50 font-semibold" : ""}>
                        <td className="td whitespace-nowrap">{label}</td>
                        <td className="td text-right tabular-nums">{n2(m.precision)}</td><td className="td text-right tabular-nums">{n2(m.recall)}</td><td className="td text-right tabular-nums">{n2(m.f1)}</td>
                        <td className="td text-right tabular-nums">{n2(r.acc)}</td><td className="td text-right tabular-nums">{n2(m.roc_auc)}</td><td className="td text-right tabular-nums">{n2(m.brier)}</td>
                        <td className="td text-right tabular-nums">{pc(r.fpr)}</td><td className="td text-right tabular-nums">{pc(r.fnr)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              <p className="px-5 py-3 text-xs text-rock-500">EAC-reglen flager, når rapporteret EAC overstiger budgettet med mere end 5 %; CPI-reglen, når CPI er under 0,90. ML-modellerne er målt ved tærsklen {n2(data.high_threshold, 2)}. Enheden er det enkelte snapshot. Målet er, at projektets endelige omkostning overstiger Working Budget med mere end 5 %. Tærsklen er sat højt for at holde falske alarmer nede, hvilket koster recall. Ved 0,50 er Random Forests recall {rf?.["at_threshold_0.5"] ? n2(rf["at_threshold_0.5"].recall) : "–"} og precision {rf?.["at_threshold_0.5"] ? n2(rf["at_threshold_0.5"].precision) : "–"}.</p>
            </div>
          )}
        </section>

        <section className="card">
          <div className="section-head"><h2 className="section-title">Confusion matrix, Random Forest</h2></div>
          {!rf ? <p className="p-5 text-sm text-rock-500">Ikke tilgængelig.</p> : (
            <div className="p-5">
              <table className="w-full text-sm">
                <thead><tr><th className="th"></th><th className="th text-right">Forudsagt: ingen overskridelse</th><th className="th text-right">Forudsagt: overskridelse</th></tr></thead>
                <tbody className="divide-y divide-rock-200">
                  <tr><td className="td font-semibold">Faktisk: ingen</td><td className="td text-right tabular-nums">{rf.confusion_matrix.tn.toLocaleString("da-DK")}</td><td className="td text-right tabular-nums text-sun-700">{rf.confusion_matrix.fp.toLocaleString("da-DK")}</td></tr>
                  <tr><td className="td font-semibold">Faktisk: overskridelse</td><td className="td text-right tabular-nums text-lava-700">{rf.confusion_matrix.fn.toLocaleString("da-DK")}</td><td className="td text-right tabular-nums">{rf.confusion_matrix.tp.toLocaleString("da-DK")}</td></tr>
                </tbody>
              </table>
              <p className="mt-3 text-xs text-rock-500">Falske negative (rød) er snapshots, hvor modellen ikke advarer, selv om projektet ender med en overskridelse.</p>
            </div>
          )}
        </section>
      </div>

      {ev && (
        <section className="card mt-6">
          <div className="section-head"><h2 className="section-title">Tidlig identifikation (lead time) på projektniveau</h2><span className="text-xs text-rock-500">{ev.early_detection.random_forest.overrun_projects} testprojekter med overskridelse</span></div>
          <div className="overflow-x-auto">
            <table className="min-w-full">
              <thead><tr><th className="th">Metode</th><th className="th text-right">Median fremdrift ved første alarm</th><th className="th text-right">Median måneder før projektslut</th><th className="th text-right">Opdaget ved 50 % fremdrift</th><th className="th text-right">Projekter med falsk alarm</th></tr></thead>
              <tbody className="divide-y divide-rock-200">
                {MODELS.map(([k, label]) => {
                  const e = ev.early_detection[k]; if (!e) return null;
                  return (
                    <tr key={k} className={k === "random_forest" ? "bg-spirit-50 font-semibold" : ""}>
                      <td className="td whitespace-nowrap">{label}</td><td className="td text-right tabular-nums">{pc(e.median_progress_at_first_flag)}</td>
                      <td className="td text-right tabular-nums">{e.median_months_before_end.toLocaleString("da-DK")}</td><td className="td text-right tabular-nums">{pc(e.detected_by_50pct_progress)}</td>
                      <td className="td text-right tabular-nums">{pc(e.false_alarm_projects)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <section className="card p-5 text-sm">
          <h2 className="section-title mb-3">Sådan forklares en risikoscore</h2>
          <p className="text-rock-700">For hver vurdering beregnes, hvor meget sandsynligheden ændrer sig, hvis én feature sættes til sin median fra træningsdata. De fem største bidrag vises på projektsiden i procentpoint. Metoden er enkel og modeluafhængig, men tager ikke højde for samspil mellem features, som fx SHAP-værdier gør.</p>
          <h3 className="mt-4 text-xs font-bold text-rock-700">Features ({data.features.length})</h3>
          <p className="mt-1 text-xs text-rock-500">{data.features.map((f) => FEATURE_LABELS[f] ?? (f === "project_type" ? "Projekttype" : f)).join(" · ")}</p>
          <p className="mt-3 text-xs text-rock-500">Målvariabel: {data.target}. Trænet {new Date(data.trained_at).toLocaleDateString("da-DK")} på {data.n_train_projects} projekter ({data.n_train_snapshots.toLocaleString("da-DK")} snapshots), opdelt pr. projekt, så samme projekt aldrig både er i trænings- og testdata.</p>
        </section>
        <section className="card p-5 text-sm">
          <h2 className="section-title mb-3">Begrænsninger</h2>
          <ul className="list-disc space-y-2 pl-5 text-rock-700">
            <li>Syntetiske data: sammenhængene er bygget ind af generatoren og kan være mere regelmæssige end i virkelige projekter.</li>
            <li>Ingen validering på NIRAS-data. En pilot med historiske projekter er en forudsætning for driftsbrug.</li>
            <li>Lav recall ved den valgte tærskel. Modellen supplerer projektlederens vurdering og erstatter den ikke.</li>
            <li>Modellen kender kun økonomi og timer. Kontraktændringer, kundeforhold og teknisk kompleksitet indgår ikke.</li>
            <li>Ingen automatisk overvågning af data drift endnu. Genoptræning sker manuelt med ny modelversion.</li>
          </ul>
        </section>
      </div>
    </>
  );
}
