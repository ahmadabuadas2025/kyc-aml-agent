import { BookOpen, Building2, ClipboardList, FlaskConical, GraduationCap, LayoutDashboard, Library, ListTree, ScrollText, ShieldCheck, Upload } from "lucide-react";
import { createContext, useContext, useEffect, useState } from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import { type TenantInfo, USERS, api, getKey, getTenant } from "./api";
import { LearnPanel } from "./components/LearnPanel";
import { LESSONS } from "./learning/content";
import Alerts from "./pages/Alerts";
import Audit from "./pages/Audit";
import CaseDetail from "./pages/CaseDetail";
import Dashboard from "./pages/Dashboard";
import Evals from "./pages/Evals";
import Learn from "./pages/Learn";
import Onboarding from "./pages/Onboarding";
import Policies from "./pages/Policies";
import Transactions from "./pages/Transactions";

type Ctx = { learning: boolean; user: (typeof USERS)[number]; tenant: string };
const AppCtx = createContext<Ctx>({ learning: true, user: USERS[0], tenant: "demo-bank" });
export const useApp = () => useContext(AppCtx);

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/transactions", label: "Transactions", icon: ListTree },
  { to: "/alerts", label: "Alerts & cases", icon: ClipboardList },
  { to: "/onboarding", label: "Bank onboarding", icon: Upload },
  { to: "/policies", label: "Policy assistant", icon: Library },
  { to: "/evals", label: "Evals", icon: FlaskConical },
  { to: "/audit", label: "Audit log", icon: ScrollText },
  { to: "/learn", label: "Learn", icon: GraduationCap },
];

function read(key: string, fallback: string) {
  try {
    return localStorage.getItem(key) ?? fallback;
  } catch {
    return fallback;
  }
}
function write(key: string, v: string) {
  try {
    localStorage.setItem(key, v);
  } catch { /* storage blocked: keep in memory only */ }
}

export default function App() {
  const [learning, setLearning] = useState(read("learning", "on") === "on");
  const [key, setKey] = useState(getKey());
  const [health, setHealth] = useState<{ llm?: string } | null>(null);
  const [tenants, setTenants] = useState<TenantInfo[]>([]);
  const tenant = getTenant();
  const user = USERS.find((u) => u.key === key) ?? USERS[0];

  useEffect(() => {
    api<{ llm: string }>("/health").then(setHealth).catch(() => setHealth(null));
    api<TenantInfo[]>("/tenants").then((ts) => {
      setTenants(ts);
      // user switched to someone without access to the saved tenant: fall back to their first one
      if (ts.length && !ts.some((t) => t.tenant_id === tenant)) {
        write("tenant", ts[0].tenant_id);
        location.reload();
      }
    }).catch(() => setTenants([]));
  }, [tenant]);

  return (
    <AppCtx.Provider value={{ learning, user, tenant }}>
      <div className="flex min-h-screen">
        <aside className="hidden w-60 shrink-0 flex-col border-r border-slate-200 bg-white md:flex">
          <div className="flex items-center gap-2 px-5 py-5">
            <ShieldCheck className="text-brand-600" size={22} />
            <div>
              <div className="font-semibold text-ink">Sentinel</div>
              <div className="text-xs text-slate-500">KYC/AML agent · learning build</div>
            </div>
          </div>
          <nav className="flex-1 space-y-0.5 px-3">
            {NAV.map(({ to, label, icon: Icon }) => (
              <NavLink key={to} to={to} end={to === "/"}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm ${isActive ? "bg-brand-50 font-medium text-brand-700" : "text-slate-600 hover:bg-slate-50"}`}>
                <Icon size={16} /> {label}
              </NavLink>
            ))}
          </nav>
          <div className="m-3 rounded-lg bg-slate-50 p-3 text-xs text-slate-500">
            Synthetic data only. Model: <b>{health?.llm ?? "API offline"}</b>
          </div>
        </aside>

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-3 md:px-8">
            <nav className="flex gap-1 overflow-x-auto md:hidden">
              {NAV.map(({ to, label }) => (
                <NavLink key={to} to={to} end={to === "/"} className="whitespace-nowrap rounded px-2 py-1 text-xs text-slate-600">{label}</NavLink>
              ))}
            </nav>
            <div className="ml-auto flex items-center gap-3">
              <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-600">
                <BookOpen size={16} className={learning ? "text-brand-600" : ""} />
                Learning mode
                <button type="button" role="switch" aria-checked={learning}
                  onClick={() => { setLearning(!learning); write("learning", learning ? "off" : "on"); }}
                  className={`relative h-5 w-9 rounded-full transition ${learning ? "bg-brand-600" : "bg-slate-300"}`}>
                  <span className={`absolute top-0.5 h-4 w-4 rounded-full bg-white transition ${learning ? "left-4.5" : "left-0.5"}`} />
                </button>
              </label>
              <label className="flex items-center gap-1.5 text-sm text-slate-600" title="Tenant = which bank you are working in (X-Tenant-Id header)">
                <Building2 size={16} />
                <select className="input w-auto" value={tenant} aria-label="Tenant"
                  onChange={(e) => { write("tenant", e.target.value); location.reload(); }}>
                  {(tenants.length ? tenants : [{ tenant_id: tenant, display_name: tenant }]).map((t) =>
                    <option key={t.tenant_id} value={t.tenant_id}>{t.display_name}</option>)}
                </select>
              </label>
              <select className="input w-auto" aria-label="User" value={key}
                onChange={(e) => { setKey(e.target.value); write("apiKey", e.target.value); location.reload(); }}>
                {USERS.map((u) => <option key={u.key} value={u.key}>{u.name} ({u.role})</option>)}
              </select>
            </div>
          </header>
          <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 md:px-8">
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/transactions" element={<Transactions />} />
              <Route path="/alerts" element={<Alerts />} />
              <Route path="/cases/:id" element={<CaseDetail />} />
              <Route path="/onboarding" element={<Onboarding />} />
              <Route path="/policies" element={<Policies />} />
              <Route path="/evals" element={<Evals />} />
              <Route path="/audit" element={<Audit />} />
              <Route path="/learn" element={<Learn />} />
              <Route path="/learn/:slug" element={<Learn />} />
            </Routes>
          </main>
        </div>
      </div>
    </AppCtx.Provider>
  );
}

export function WithLearning({ lesson, children, side }: { lesson: keyof typeof LESSONS; children: React.ReactNode; side?: React.ReactNode }) {
  const { learning } = useApp();
  if (!learning) return <>{children}</>;
  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
      <div className="min-w-0">{children}</div>
      <LearnPanel lesson={lesson}>{side}</LearnPanel>
    </div>
  );
}

