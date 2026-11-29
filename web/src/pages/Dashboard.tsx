import { Link } from "react-router-dom";
import { WithLearning, useApp } from "../App";
import { api } from "../api";
import { Badge, ErrorBox, PageHeader, Stat, useAsync } from "../components/ui";

type Stats = {
  transactions: number; customers: number; alerts: number; alerts_without_case: number;
  cases_by_status: Record<string, number>; transactions_by_channel: Record<string, number>;
  alerts_by_rule: Record<string, number>;
};

const FLOW = [
  ["Connectors", "CSV / Postgres", "02-data-model"],
  ["Mapping", "versioned YAML", "02b-mapping-agent"],
  ["Rules", "alerts", "04-tools-mcp-agent-sdk"],
  ["LangGraph", "case workflow", "05-langgraph-workflow"],
  ["Agents", "Agent SDK + CrewAI", "06-crewai-team"],
  ["RAG", "Qdrant policies", "03-rag-qdrant"],
  ["Officer", "human decision", "08-guardrails-governance"],
];

function Bars({ data }: { data: Record<string, number> }) {
  const max = Math.max(1, ...Object.values(data));
  return (
    <div className="space-y-2">
      {Object.entries(data).map(([k, v]) => (
        <div key={k} className="flex items-center gap-3 text-sm">
          <div className="w-44 truncate text-slate-600">{k.replaceAll("_", " ").toLowerCase()}</div>
          <div className="h-2.5 flex-1 rounded-full bg-slate-100">
            <div className="h-2.5 rounded-full bg-brand-500" style={{ width: `${(v / max) * 100}%` }} />
          </div>
          <div className="w-8 text-right font-medium tabular-nums">{v}</div>
        </div>
      ))}
    </div>
  );
}

export default function Dashboard() {
  const { tenant } = useApp();
  const { data, error } = useAsync(() => api<Stats>("/stats"));
  return (
    <WithLearning lesson="dashboard">
      <PageHeader title="Dashboard" subtitle={`Transaction monitoring overview · tenant: ${tenant}`} />
      <ErrorBox error={error && `${error}. Is the API running and seeded? (python -m kyc_aml.seed)`} />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Transactions" value={data?.transactions ?? "-"} />
        <Stat label="Customers" value={data?.customers ?? "-"} />
        <Stat label="Alerts" value={data?.alerts ?? "-"} hint={`${data?.alerts_without_case ?? 0} without a case`} />
        <Stat label="Awaiting review" value={data?.cases_by_status?.awaiting_review ?? 0} hint="cases paused for an officer" />
      </div>

      <div className="card mt-5 p-4">
        <div className="mb-3 text-sm font-semibold text-ink">How a transaction flows through the system</div>
        <div className="flex flex-wrap items-center gap-2">
          {FLOW.map(([t, s, slug], i) => (
            <div key={t} className="flex items-center gap-2">
              <Link to={`/learn/${slug}`} className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 hover:border-brand-500">
                <div className="text-sm font-medium text-ink">{t}</div>
                <div className="text-xs text-slate-500">{s}</div>
              </Link>
              {i < FLOW.length - 1 && <span className="text-slate-400">→</span>}
            </div>
          ))}
        </div>
      </div>

      <div className="mt-5 grid gap-5 md:grid-cols-2">
        <div className="card p-4">
          <div className="mb-3 text-sm font-semibold text-ink">Alerts by rule</div>
          {data && <Bars data={data.alerts_by_rule} />}
        </div>
        <div className="card p-4">
          <div className="mb-3 text-sm font-semibold text-ink">Cases by status</div>
          <div className="flex flex-wrap gap-3">
            {data && Object.keys(data.cases_by_status).length === 0 && (
              <p className="text-sm text-slate-500">No cases yet. <Link className="text-brand-600" to="/alerts">Start one from an alert</Link>.</p>
            )}
            {data && Object.entries(data.cases_by_status).map(([k, v]) => (
              <div key={k} className="flex items-center gap-2"><Badge value={k} /><b>{v}</b></div>
            ))}
          </div>
          <div className="mt-5 mb-3 text-sm font-semibold text-ink">Transactions by channel</div>
          {data && <Bars data={data.transactions_by_channel} />}
        </div>
      </div>
    </WithLearning>
  );
}
