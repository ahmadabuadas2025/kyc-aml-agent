import { WithLearning } from "../App";
import { api } from "../api";
import { Empty, ErrorBox, PageHeader, Stat, useAsync } from "../components/ui";

type Report = {
  run_at: string; mode: string; embedder: string; versions: Record<string, string>; passed: boolean;
  gates: Record<string, { value: number; min: number; pass: boolean }>;
  triage: { accuracy: number; rows: { id: string; expected: string; got: string; ok: boolean }[] };
  rag: { hit_at_k: number; mrr: number; citation_validity: number; judge_mean_1to5: number; k: number;
    rows: { id: string; question: string; hit: boolean; judge_mean: number; answer: string; judge: { reasoning: string } }[] };
};

export default function Evals() {
  const { data: r, error } = useAsync(() => api<Report>("/evals/latest"));
  return (
    <WithLearning lesson="evals">
      <PageHeader title="Evaluation" subtitle={r ? `Last run ${r.run_at} · ${r.mode} · embedder ${r.embedder}` : "Quality gates for the AI parts"} />
      {error?.startsWith("404") ? <Empty>No report yet. Run <code>python -m kyc_aml.evals.run</code>, then refresh.</Empty> : <ErrorBox error={error} />}
      {r && (
        <>
          <div className={`card mb-4 p-3 text-sm font-medium ${r.passed ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-rose-200 bg-rose-50 text-rose-800"}`}>
            {r.passed ? "All gates passed: CI would allow this change." : "A gate failed: CI would block this change."}
          </div>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="Triage accuracy" value={`${Math.round(r.triage.accuracy * 100)}%`} />
            <Stat label={`Retrieval hit@${r.rag.k}`} value={`${Math.round(r.rag.hit_at_k * 100)}%`} hint={`MRR ${r.rag.mrr.toFixed(2)}`} />
            <Stat label="Judge score" value={`${r.rag.judge_mean_1to5.toFixed(1)} / 5`} />
            <Stat label="Valid citations" value={`${Math.round(r.rag.citation_validity * 100)}%`} />
          </div>
          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <div className="card overflow-x-auto"><table className="w-full"><thead><tr><th className="th">Triage case</th><th className="th">Expected</th><th className="th">Got</th></tr></thead>
              <tbody className="divide-y divide-slate-100">{r.triage.rows.map((x) => <tr key={x.id} className={x.ok ? "" : "bg-rose-50"}><td className="td">{x.id}</td><td className="td">{x.expected}</td><td className="td">{x.got}</td></tr>)}</tbody></table></div>
            <div className="card overflow-x-auto"><table className="w-full"><thead><tr><th className="th">Question</th><th className="th">Hit</th><th className="th">Judge</th></tr></thead>
              <tbody className="divide-y divide-slate-100">{r.rag.rows.map((x) => <tr key={x.id} title={x.judge.reasoning}><td className="td">{x.question}</td><td className="td">{x.hit ? "yes" : "no"}</td><td className="td">{x.judge_mean.toFixed(1)}</td></tr>)}</tbody></table></div>
          </div>
          <p className="mt-3 text-xs text-slate-500">Versions: {Object.entries(r.versions).map(([k, v]) => `${k}=${v}`).join(" · ")}</p>
        </>
      )}
    </WithLearning>
  );
}
