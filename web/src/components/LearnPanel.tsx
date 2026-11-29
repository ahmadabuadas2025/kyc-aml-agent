import { BookOpen, Cpu } from "lucide-react";
import { Link } from "react-router-dom";
import { LESSONS } from "../learning/content";

export function LearnPanel({ lesson, children }: { lesson: keyof typeof LESSONS; children?: React.ReactNode }) {
  const l = LESSONS[lesson];
  return (
    <aside className="card sticky top-4 space-y-3 border-brand-100 bg-brand-50/60 p-4">
      <div className="flex items-center gap-2 text-sm font-semibold text-brand-700">
        <BookOpen size={16} /> Learning mode: {l.title}
      </div>
      <p className="text-sm leading-6 text-slate-700">{l.en}</p>
      <p dir="rtl" lang="ar" className="text-sm leading-7 text-slate-700">{l.ar}</p>
      <div>
        <div className="mb-1 flex items-center gap-1 text-xs font-semibold uppercase tracking-wide text-slate-500">
          <Cpu size={12} /> Components on this screen
        </div>
        <div className="flex flex-wrap gap-1">
          {l.components.map((c) => (
            <span key={c} className="rounded-md bg-white px-2 py-0.5 text-xs text-slate-700 ring-1 ring-slate-200">{c}</span>
          ))}
        </div>
      </div>
      {children}
      <Link to={`/learn/${l.guide}`} className="inline-block text-sm font-medium text-brand-600 hover:underline">
        Open the full guide →
      </Link>
    </aside>
  );
}
