import { Search, Sparkles } from "lucide-react";
import { useState } from "react";
import { WithLearning, useApp } from "../App";
import { api } from "../api";
import { ErrorBox, PageHeader } from "../components/ui";

type Hit = { score: number; chunk: { chunk_id: string; doc_title: string; section: string; text: string } };
type Answer = { answer: string; citations: { chunk_id: string; quote: string }[]; insufficient_context: boolean };

const EXAMPLES = ["Who may decide to file a SAR, and by when?", "What counts as structuring?", "Is 'consulting fee' an acceptable wire purpose?", "What are the rules for crypto exchanges?"];

export default function Policies() {
  const { learning } = useApp();
  const [q, setQ] = useState(EXAMPLES[0]);
  const [hits, setHits] = useState<Hit[] | null>(null);
  const [ans, setAns] = useState<Answer | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run() {
    setBusy(true); setErr(null); setAns(null);
    try {
      setHits(await api<Hit[]>("/policies/search", { body: { question: q, k: 4 } }));
      setAns(await api<Answer>("/policies/ask", { body: { question: q, k: 4 } }));
    } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  }
  const cited = new Set(ans?.citations.map((c) => c.chunk_id));

  return (
    <WithLearning lesson="policies">
      <PageHeader title="Policy assistant" subtitle="Ask the bank's AML policies (RAG over Qdrant)" />
      <div className="card p-4">
        <div className="flex gap-2">
          <input className="input" value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && run()} />
          <button className="btn-primary" disabled={busy} onClick={run}><Search size={14} /> Ask</button>
        </div>
        <div className="mt-2 flex flex-wrap gap-1.5">{EXAMPLES.map((e) => <button key={e} className="rounded-full bg-slate-100 px-2.5 py-1 text-xs hover:bg-slate-200" onClick={() => setQ(e)}>{e}</button>)}</div>
      </div>
      <ErrorBox error={err} />
      {ans && (
        <div className="card mt-4 p-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-ink"><Sparkles size={16} className="text-brand-600" /> Answer {ans.insufficient_context && <span className="text-xs font-normal text-amber-700">(policies do not fully cover this)</span>}</div>
          <p className="mt-2 text-sm leading-6">{ans.answer}</p>
        </div>
      )}
      {hits && (
        <div className="mt-4 space-y-2">
          <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">Step 1: retrieved chunks {learning && "(nearest vectors by cosine similarity)"}</div>
          {hits.map((h) => (
            <div key={h.chunk.chunk_id} className={`card p-3 ${cited.has(h.chunk.chunk_id) ? "ring-2 ring-brand-500" : ""}`}>
              <div className="flex justify-between text-xs"><span className="font-mono text-brand-700">{h.chunk.chunk_id} · {h.chunk.doc_title} / {h.chunk.section}</span><span className="text-slate-500">score {h.score.toFixed(3)} {cited.has(h.chunk.chunk_id) && "· cited"}</span></div>
              <p className="mt-1 text-sm text-slate-700">{h.chunk.text}</p>
            </div>
          ))}
        </div>
      )}
    </WithLearning>
  );
}
