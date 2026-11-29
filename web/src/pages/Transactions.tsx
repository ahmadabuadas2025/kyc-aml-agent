import { Fragment, useEffect, useState } from "react";
import { WithLearning, useApp } from "../App";
import { api } from "../api";
import { ErrorBox, PageHeader, useAsync } from "../components/ui";

type Txn = {
  transaction_id: string; account_id: string; booked_at: string; amount: string; currency: string;
  direction: string; channel: string; origin_country: string; destination_country: string;
  description: string; wire?: Record<string, string> | null; card?: Record<string, string> | null;
  attributes: Record<string, unknown>;
};

export default function Transactions() {
  const { learning } = useApp();
  const [account, setAccount] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const { data, error } = useAsync(() => api<Txn[]>(`/transactions${account ? `?account_id=${account}` : ""}`), [account]);
  const [accounts, setAccounts] = useState<string[]>([]);
  useEffect(() => {
    if (!account && data) setAccounts([...new Set(data.map((t) => t.account_id))].sort());
  }, [data, account]);
  return (
    <WithLearning lesson="transactions">
      <PageHeader title="Transactions" subtitle="Canonical model after mapping"
        actions={<select className="input w-auto" value={account} onChange={(e) => setAccount(e.target.value)}>
          <option value="">All accounts</option>
          {accounts.map((a) => <option key={a}>{a}</option>)}
        </select>} />
      <ErrorBox error={error} />
      <div className="card overflow-x-auto">
        <table className="w-full">
          <thead className="border-b border-slate-200 bg-slate-50">
            <tr>{["Id", "Date", "Account", "Channel", "Dir", "Amount", "Route", "Description"].map((h) => <th key={h} className="th">{h}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {data?.map((t) => (
              <Fragment key={t.transaction_id}>
                <tr className="cursor-pointer hover:bg-slate-50" onClick={() => setOpen(open === t.transaction_id ? null : t.transaction_id)}>
                  <td className="td font-mono text-xs">{t.transaction_id}</td>
                  <td className="td whitespace-nowrap">{t.booked_at.slice(0, 16).replace("T", " ")}</td>
                  <td className="td">{t.account_id}</td>
                  <td className="td">{t.channel}</td>
                  <td className="td">{t.direction === "inbound" ? "in" : "out"}</td>
                  <td className="td text-right tabular-nums">{Number(t.amount).toLocaleString()} {t.currency}</td>
                  <td className="td">{t.origin_country} → {t.destination_country}</td>
                  <td className="td text-slate-500">{t.description}</td>
                </tr>
                {open === t.transaction_id && (
                  <tr><td colSpan={8} className="bg-slate-50 px-4 py-3">
                    <div className="grid gap-3 text-xs md:grid-cols-3">
                      <div><b>Subtype</b><pre className="mt-1 whitespace-pre-wrap">{JSON.stringify(t.wire ?? t.card ?? "none", null, 1)}</pre></div>
                      <div><b>Unmapped bank columns (attributes)</b><pre className="mt-1 whitespace-pre-wrap">{JSON.stringify(t.attributes, null, 1)}</pre></div>
                      {learning && <div className="text-slate-600">The <code>_mapping_version</code> attribute proves which approved mapping created this row (audit trail).</div>}
                    </div>
                  </td></tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </WithLearning>
  );
}
