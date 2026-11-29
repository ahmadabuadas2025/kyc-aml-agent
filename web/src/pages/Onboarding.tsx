import { Check, Database, Wand2 } from "lucide-react";
import { useState } from "react";
import { WithLearning } from "../App";
import { api } from "../api";
import { Badge, ErrorBox, PageHeader, useAsync } from "../components/ui";

type Mapping = { path: string; tenant_id: string; version: number; status: string; proposed_by?: string; approved_by?: string; fields: Record<string, string> };
type Proposal = {
  proposal: { fields: { canonical_field: string; source_column: string; confidence: number; reason: string }[]; open_questions: string[]; unmapped_columns: string[]; value_maps: { canonical_field: string; source_value: string; standard_value: string }[] };
  config_errors: string[]; dry_run: { ok: number; rejected: { source_id: string; errors: string[] }[] } | null; draft_path: string | null;
};

export default function Onboarding() {
  const maps = useAsync(() => api<Mapping[]>("/mappings"));
  const [form, setForm] = useState({ tenant_id: "gulf-bank", source: "sqlite:///data/synthetic/gulf_bank.db", table: "gulf_txn" });
  const [res, setRes] = useState<Proposal | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [approved, setApproved] = useState<string | null>(null);
  const [ingest, setIngest] = useState<Record<string, unknown> | null>(null);

  async function propose() {
    setBusy(true); setErr(null); setRes(null);
    try { setRes(await api<Proposal>("/mappings/propose", { body: form })); maps.reload(); }
    catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  }
  async function approve(path: string) {
    setErr(null);
    try { await api("/mappings/approve", { body: { path } }); setRes(null); setApproved(form.tenant_id); maps.reload(); }
    catch (e) { setErr((e as Error).message); }
  }
  async function runIngest(tenant: string) {
    setErr(null); setIngest(null);
    try { setIngest(await api(`/tenants/${tenant}/ingest`, { method: "POST" })); }
    catch (e) { setErr((e as Error).message); }
  }

  return (
    <WithLearning lesson="onboarding">
      <PageHeader title="Bank onboarding" subtitle="The mapping agent drafts, an admin approves" />
      <ErrorBox error={err ?? maps.error} />
      {approved && (
        <div className="card mb-4 flex flex-wrap items-center gap-3 p-4 text-sm">
          <span>Mapping for <b>{approved}</b> approved. Step 3: pull its data through the new mapping and run the monitoring rules.</span>
          <button className="btn-primary" onClick={() => runIngest(approved)}><Database size={14} /> Ingest {approved} now</button>
          {ingest && <code className="text-xs text-slate-600">{JSON.stringify(ingest)}</code>}
          {ingest && <span className="text-slate-500">Switch the tenant at the top to see its alerts.</span>}
        </div>
      )}
      <div className="card p-4">
        <div className="grid gap-3 md:grid-cols-[160px_1fr_140px_auto]">
          <input className="input" value={form.tenant_id} onChange={(e) => setForm({ ...form, tenant_id: e.target.value })} placeholder="tenant id" />
          <input className="input" value={form.source} onChange={(e) => setForm({ ...form, source: e.target.value })} placeholder="CSV path or SQLAlchemy URL" />
          <input className="input" value={form.table} onChange={(e) => setForm({ ...form, table: e.target.value })} placeholder="table (SQL)" />
          <button className="btn-primary" disabled={busy} onClick={propose}><Wand2 size={14} /> {busy ? "Agent thinking..." : "Propose mapping"}</button>
        </div>
        <p className="mt-2 text-xs text-slate-500">Create the Gulf Bank sample first: <code>python scripts/make_gulf_bank_db.py</code>. Proposing needs the admin role.</p>
      </div>

      {res && (
        <div className="card mt-4 p-4">
          <div className="mb-2 flex items-center justify-between">
            <div className="text-sm font-semibold text-ink">Agent proposal</div>
            {res.dry_run && <div className="text-sm">Dry run: <b className="text-emerald-700">{res.dry_run.ok} ok</b>, <b className="text-rose-700">{res.dry_run.rejected.length} rejected</b></div>}
          </div>
          {res.config_errors.length > 0 && <ErrorBox error={`Invalid proposal (not saved): ${res.config_errors.join("; ")}`} />}
          <table className="w-full"><thead><tr><th className="th">Canonical field</th><th className="th">Bank column</th><th className="th">Confidence</th><th className="th">Reason</th></tr></thead>
            <tbody className="divide-y divide-slate-100">{res.proposal.fields.map((f) => (
              <tr key={f.canonical_field}><td className="td font-medium">{f.canonical_field}</td><td className="td font-mono text-xs">{f.source_column}</td>
                <td className="td"><div className="h-2 w-24 rounded-full bg-slate-100"><div className={`h-2 rounded-full ${f.confidence > 0.8 ? "bg-emerald-500" : f.confidence > 0.5 ? "bg-amber-500" : "bg-rose-500"}`} style={{ width: `${f.confidence * 100}%` }} /></div></td>
                <td className="td text-slate-500">{f.reason}</td></tr>))}</tbody></table>
          {res.proposal.value_maps.length > 0 && <p className="mt-3 text-xs text-slate-600"><b>Codes:</b> {res.proposal.value_maps.map((v) => `${v.source_value}→${v.standard_value}`).join(", ")}</p>}
          {res.proposal.open_questions.length > 0 && <ul className="mt-2 list-disc pl-5 text-sm text-amber-800">{res.proposal.open_questions.map((q) => <li key={q}>{q}</li>)}</ul>}
          {res.draft_path && <button className="btn-primary mt-3" onClick={() => approve(res.draft_path!)}><Check size={14} /> Approve as {form.tenant_id}</button>}
        </div>
      )}

      <div className="card mt-4 overflow-x-auto">
        <table className="w-full"><thead className="border-b border-slate-200 bg-slate-50"><tr>{["Tenant", "Version", "Status", "Proposed by", "Approved by", "File", ""].map((h) => <th key={h} className="th">{h}</th>)}</tr></thead>
          <tbody className="divide-y divide-slate-100">{maps.data?.map((m) => (
            <tr key={m.path}><td className="td font-medium">{m.tenant_id}</td><td className="td">v{m.version}</td><td className="td"><Badge value={m.status} /></td>
              <td className="td text-xs">{m.proposed_by ?? "human"}</td><td className="td text-xs">{m.approved_by ?? "-"}</td><td className="td font-mono text-xs">{m.path}</td>
              <td className="td">{m.status === "draft" && <button className="btn-ghost" onClick={() => approve(m.path)}>Approve</button>}</td></tr>))}</tbody></table>
      </div>
    </WithLearning>
  );
}
