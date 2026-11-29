import { marked } from "marked";
import { useEffect, useRef } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { ErrorBox, PageHeader, useAsync } from "../components/ui";

export default function Learn() {
  const { slug } = useParams();
  const index = useAsync(() => api<{ slug: string; title: string }[]>("/learning"));
  const doc = useAsync(() => (slug ? api<string>(`/learning/${slug}`) : Promise.resolve("")), [slug]);
  const graph = useAsync(() => api<string>("/workflow/graph"));
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (slug || !graph.data || !ref.current) return;
    import("mermaid").then(async ({ default: mermaid }) => {
      mermaid.initialize({ startOnLoad: false, theme: "neutral" });
      const { svg } = await mermaid.render("wf", graph.data!);
      if (ref.current) ref.current.innerHTML = svg;
    });
  }, [graph.data, slug]);

  return (
    <div className="grid gap-6 lg:grid-cols-[260px_minmax(0,1fr)]">
      <nav className="card h-fit p-3">
        <div className="mb-2 px-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Guides by stage</div>
        <Link to="/learn" className={`block rounded px-2 py-1.5 text-sm ${!slug ? "bg-brand-50 text-brand-700" : "hover:bg-slate-50"}`}>Live workflow graph</Link>
        {index.data?.map((d) => (
          <Link key={d.slug} to={`/learn/${d.slug}`} className={`block rounded px-2 py-1.5 text-sm ${slug === d.slug ? "bg-brand-50 text-brand-700" : "text-slate-700 hover:bg-slate-50"}`}>{d.title.replace(/^Stage /, "")}</Link>
        ))}
      </nav>
      <div className="min-w-0">
        {!slug ? (
          <>
            <PageHeader title="The LangGraph workflow" subtitle="Rendered live from GET /workflow/graph" />
            <div className="card overflow-x-auto p-4" ref={ref}>Loading diagram...</div>
          </>
        ) : (
          <>
            <ErrorBox error={doc.error} />
            <article className="card prose-doc p-6" dangerouslySetInnerHTML={{ __html: marked.parse(doc.data ?? "") as string }} />
          </>
        )}
      </div>
    </div>
  );
}
