import { Play } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { WithLearning, useApp } from "../App";
import { api } from "../api";
import { Badge, ErrorBox, PageHeader, useAsync } from "../components/ui";

type Alert = { alert_id: string; rule_id: string; account_id: string; transaction_ids: string[]; description: string; policy_ref: string; status: string };
type CaseRow = { case_id: string; alert_id: string; status: string; risk: string; recommendation: string; started_by: string };

export default function Alerts() {
  const nav = useNavigate();
  const { learning } = useApp();
  const alerts = useAsync(() => api<Alert[]>("/alerts"));
  const cases = useAsync(() => api<CaseRow[]>("/cases"));
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const byAlert = new Map(cases.data?.map((c) => [c.alert_id, c]));

  async function start(alertId: string) {
    setBusy(alertId);
    setErr(null);
    try {
      const c = await api<{ case_id: string }>(`/cases?alert_id=${encodeURIComponent(alertId)}`, { method: "POST" });
      nav(`/cases/${c.case_id}`);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  return (
    <WithLearning lesson="alerts" side={learning && busy && (
      <div className="rounded-lg bg-white p-3 text-xs ring-1 ring-brand-100">
        Running the graph: load_context → triage → investigate → policy_check → draft_report → ⏸ human_review
      </div>)}>
      <PageHeader title="Alerts & cases" subtitle="Rules raise alerts; a case runs the agent workflow" />
      <ErrorBox error={alerts.error ?? cases.error ?? err} />
      <div className="space-y-3">
        {alerts.data?.map((a) => {
          const c = byAlert.get(a.alert_id);
          return (
            <div key={a.alert_id} className="card flex flex-wrap items-center gap-4 p-4">
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs text-slate-500">{a.alert_id}</span>
                  <span className="rounded bg-slate-100 px-1.5 py-0.5 text-xs font-medium text-slate-700">{a.rule_id}</span>
                  <span className="text-xs text-slate-500">account {a.account_id}</span>
                </div>
                <div className="mt-1 text-sm text-ink">{a.description}</div>
                <div className="mt-1 text-xs text-slate-500">Rule implements: {a.policy_ref} · {a.transaction_ids.length} transaction(s)</div>
              </div>
              {c ? (
                <div className="flex items-center gap-3">
                  <Badge value={c.risk} /><Badge value={c.status} />
                  <Link to={`/cases/${c.case_id}`} className="btn-ghost">Open case</Link>
                </div>
              ) : (
                <button className="btn-primary" disabled={!!busy} onClick={() => start(a.alert_id)}>
                  <Play size={14} /> {busy === a.alert_id ? "Agents working..." : "Start case"}
                </button>
              )}
            </div>
          );
        })}
        {alerts.data?.length === 0 && <div className="card p-6 text-sm text-slate-500">No alerts. Run <code>python -m kyc_aml.seed</code>.</div>}
      </div>
    </WithLearning>
  );
}
