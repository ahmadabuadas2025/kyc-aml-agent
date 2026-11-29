import { ShieldCheck } from "lucide-react";
import { useState } from "react";
import { WithLearning } from "../App";
import { api } from "../api";
import { ErrorBox, PageHeader, useAsync } from "../components/ui";

type Row = { id: number; ts: string; actor: string; role: string; action: string; resource: string; details: Record<string, unknown>; hash: string; prev_hash: string };

export default function Audit() {
  const { data, error } = useAsync(() => api<Row[]>("/audit"));
  const [v, setV] = useState<{ valid: boolean; broken_at_id?: number } | null>(null);
  return (
    <WithLearning lesson="audit">
      <PageHeader title="Audit log" subtitle="Who did what, when (auditor or admin role)"
        actions={<button className="btn-ghost" onClick={() => api<{ valid: boolean }>("/audit/verify").then(setV)}><ShieldCheck size={14} /> Verify chain</button>} />
      {v && <div className={`card mb-4 p-3 text-sm ${v.valid ? "bg-emerald-50 text-emerald-800" : "bg-rose-50 text-rose-800"}`}>{v.valid ? "Hash chain intact: no entry was edited or deleted." : `Chain broken at entry ${v.broken_at_id}: tampering detected.`}</div>}
      <ErrorBox error={error} />
      <div className="card overflow-x-auto">
        <table className="w-full"><thead className="border-b border-slate-200 bg-slate-50"><tr>{["#", "Time (UTC)", "Actor", "Action", "Resource", "Details", "Hash"].map((h) => <th key={h} className="th">{h}</th>)}</tr></thead>
          <tbody className="divide-y divide-slate-100">{data?.map((r) => (
            <tr key={r.id}><td className="td">{r.id}</td><td className="td whitespace-nowrap text-xs">{r.ts.replace("T", " ").slice(0, 19)}</td>
              <td className="td">{r.actor} <span className="text-xs text-slate-500">({r.role})</span></td><td className="td font-mono text-xs">{r.action}</td>
              <td className="td font-mono text-xs">{r.resource}</td><td className="td max-w-xs truncate text-xs text-slate-500">{JSON.stringify(r.details)}</td>
              <td className="td font-mono text-[10px] text-slate-400" title={`prev ${r.prev_hash}`}>{r.hash.slice(0, 10)}…</td></tr>))}</tbody></table>
      </div>
    </WithLearning>
  );
}
