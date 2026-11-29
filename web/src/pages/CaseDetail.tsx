import { AlertTriangle, CheckCircle2, MessageSquare, XCircle } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { WithLearning, useApp } from "../App";
import { api, type Ev } from "../api";
import { Badge, ErrorBox, PageHeader, useAsync } from "../components/ui";

type Case = {
  case_id: string; status: string; next: string[]; started_by: string; revisions?: number;
  alert: { alert_id: string; description: string; account_id: string; rule_id: string };
  context: { customer: Record<string, unknown>; transactions: Record<string, unknown>[] };
  triage?: { risk_level: string; red_flags: string[]; reasoning: string };
  findings?: { summary: string; tool_calls: { tool: string; input: Record<string, unknown> }[] };
  crew?: { escalate: boolean; key_red_flags: string[]; analyst_notes: string };
  policy?: { answer: string; citations: { chunk_id: string; quote: string }[] };
  report?: { summary: string; red_flags: string[]; mitigating_factors: string[]; policy_references: string[]; recommendation: string; rationale: string };
  guardrails?: { injection?: unknown[]; output_issues?: string[]; report_issues?: string[] };
  decision?: { action: string; officer: string; comment: string };
  events: Ev[];
};

const STAGE_GUIDE: Record<string, string> = {
  load_context: "04-tools-mcp-agent-sdk", triage: "01-llm-service", investigate: "06-crewai-team",
  policy_check: "03-rag-qdrant", draft_report: "05-langgraph-workflow", human_review: "05-langgraph-workflow",
  finalize: "08-guardrails-governance",
};

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="card p-4">
      <div className="mb-2 text-sm font-semibold text-ink">{title}</div>
      {children}
    </div>
  );
}

export default function CaseDetail() {
  const { id = "" } = useParams();
  const { learning, user } = useApp();
  const { data: c, error, reload } = useAsync(() => api<Case>(`/cases/${id}`), [id]);
  const [comment, setComment] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function decide(action: string) {
    setBusy(true);
    setErr(null);
    try {
      await api(`/cases/${id}/decision`, { body: { action, comment } });
      setComment("");
      reload();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const issues = [...(c?.guardrails?.output_issues ?? []), ...(c?.guardrails?.report_issues ?? [])];
  const waiting = c?.next.includes("human_review");

  const trace = c && (
    <div className="space-y-2">
      <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">Execution trace (LangGraph events)</div>
      <ol className="space-y-1.5">
        {c.events.map((e, i) => (
          <li key={i} className="rounded-lg bg-white p-2 text-xs ring-1 ring-slate-200">
            <div className="flex justify-between gap-2"><b className="text-ink">{e.node}</b><span className="text-slate-400">{e.ms} ms</span></div>
            <div className="text-brand-700">{e.component}</div>
            <div className="text-slate-600">{e.detail}</div>
            {e.prompt_version && <div className="mt-0.5 font-mono text-[10px] text-slate-400">prompt {e.prompt_version}</div>}
            <Link className="text-[11px] text-brand-600 hover:underline" to={`/learn/${STAGE_GUIDE[e.node] ?? ""}`}>how this works</Link>
          </li>
        ))}
        {waiting && <li className="rounded-lg bg-amber-50 p-2 text-xs text-amber-800 ring-1 ring-amber-200">⏸ paused at <b>human_review</b>: state saved by the checkpointer until an officer decides</li>}
      </ol>
    </div>
  );

  return (
    <WithLearning lesson="case" side={trace}>
      <PageHeader title={id} subtitle={c?.alert.description}
        actions={c && <div className="flex items-center gap-2"><Badge value={c.triage?.risk_level} /><Badge value={c.status} /></div>} />
      <ErrorBox error={error ?? err} />
      {c && (
        <div className="space-y-4">
          {issues.length > 0 && (
            <div className="card border-amber-200 bg-amber-50 p-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-amber-800"><AlertTriangle size={16} /> Guardrail findings</div>
              <ul className="mt-1 list-disc pl-5 text-sm text-amber-900">{issues.map((i) => <li key={i}>{i}</li>)}</ul>
            </div>
          )}

          {c.report && (
            <Section title={`Case report: ${c.report.recommendation.replaceAll("_", " ")}`}>
              <p className="text-sm leading-6">{c.report.summary}</p>
              <div className="mt-3 grid gap-4 md:grid-cols-2">
                <div><div className="text-xs font-semibold uppercase text-rose-600">Red flags</div>
                  <ul className="mt-1 list-disc pl-5 text-sm">{c.report.red_flags.map((f) => <li key={f}>{f}</li>)}</ul></div>
                <div><div className="text-xs font-semibold uppercase text-emerald-600">Mitigating factors</div>
                  <ul className="mt-1 list-disc pl-5 text-sm">{c.report.mitigating_factors.length ? c.report.mitigating_factors.map((f) => <li key={f}>{f}</li>) : <li className="text-slate-400">none found</li>}</ul></div>
              </div>
              <p className="mt-3 text-sm text-slate-600"><b>Rationale:</b> {c.report.rationale}</p>
              <p className="mt-1 text-xs text-slate-500">Policy refs: {c.report.policy_references.join(", ") || "-"}</p>
            </Section>
          )}

          {waiting ? (
            <Section title="Officer decision">
              {learning && <p className="mb-2 text-xs text-slate-500">Your answer is passed to <code>Command(resume=...)</code>, the graph continues from <code>human_review</code>. Started by <b>{c.started_by}</b>: the four-eyes rule blocks them from deciding.</p>}
              <textarea className="input h-20" placeholder="Comment (required for request changes)" value={comment} onChange={(e) => setComment(e.target.value)} />
              <div className="mt-2 flex flex-wrap gap-2">
                <button className="btn-primary" disabled={busy} onClick={() => decide("approve")}><CheckCircle2 size={14} /> Approve recommendation</button>
                <button className="btn-danger" disabled={busy} onClick={() => decide("reject")}><XCircle size={14} /> Reject recommendation</button>
                <button className="btn-ghost" disabled={busy || !comment} onClick={() => decide("request_changes")}><MessageSquare size={14} /> Request changes</button>
              </div>
              <p className="mt-2 text-xs text-slate-500">Signed in as {user.name} ({user.role}). Only officers and admins can decide.</p>
            </Section>
          ) : c.decision && (
            <Section title="Decision">
              <p className="text-sm"><b>{c.decision.action}</b> by {c.decision.officer} {c.decision.comment && `: "${c.decision.comment}"`} → <Badge value={c.status} /></p>
            </Section>
          )}

          <div className="grid gap-4 md:grid-cols-2">
            {c.triage && <Section title="LLM triage">
              <p className="text-sm">{c.triage.reasoning}</p>
              <ul className="mt-2 list-disc pl-5 text-sm">{c.triage.red_flags.map((f) => <li key={f}>{f}</li>)}</ul>
            </Section>}
            <Section title="Customer (KYC profile)">
              <pre className="whitespace-pre-wrap text-xs">{JSON.stringify(c.context.customer, null, 1)}</pre>
            </Section>
            {c.findings && <Section title={`Tool agent findings (${c.findings.tool_calls.length} tool calls)`}>
              <pre className="whitespace-pre-wrap text-xs leading-5">{c.findings.summary}</pre>
              {learning && <div className="mt-2 flex flex-wrap gap-1">{c.findings.tool_calls.map((t, i) => <span key={i} className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px]">{t.tool}</span>)}</div>}
            </Section>}
            {c.crew && <Section title="CrewAI team verdict">
              <p className="text-sm">Escalate: <b>{String(c.crew.escalate)}</b></p>
              <p className="mt-1 text-sm text-slate-600">{c.crew.analyst_notes}</p>
            </Section>}
            {c.policy && <Section title="Policy check (RAG)">
              <p className="text-sm">{c.policy.answer}</p>
              <div className="mt-2 space-y-1">{c.policy.citations.map((ct) => <div key={ct.chunk_id} className="text-xs"><span className="font-mono text-brand-700">{ct.chunk_id}</span> "{ct.quote}"</div>)}</div>
            </Section>}
          </div>
        </div>
      )}
    </WithLearning>
  );
}
