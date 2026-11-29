// What "learning mode" shows next to each screen: which components run, in English and Arabic,
// plus a link to the full guide in docs/learning.
export type Lesson = {
  title: string;
  en: string;
  ar: string;
  components: string[];
  guide: string; // docs/learning slug
};

export const LESSONS: Record<string, Lesson> = {
  dashboard: {
    title: "The whole system on one page",
    en: "Bank data enters through connectors, is mapped to one standard model, checked by deterministic rules (alerts), then investigated by agents inside a LangGraph workflow that always ends with a human decision.",
    ar: "تدخل بيانات البنك عبر الموصلات، وتُحوَّل إلى نموذج موحد، وتفحصها قواعد ثابتة لتوليد التنبيهات، ثم يحقق فيها الوكلاء داخل سير عمل LangGraph ينتهي دائماً بقرار بشري.",
    components: ["connectors (CSV/SQL)", "mapping config", "rules engine", "LangGraph", "audit log"],
    guide: "05-langgraph-workflow",
  },
  transactions: {
    title: "Canonical transactions",
    en: "Every row here came from a bank-specific file and was translated by a versioned, human-approved mapping. Unmapped bank columns are kept in `attributes`, and each row remembers its mapping version.",
    ar: "كل صف هنا جاء من ملف خاص بالبنك وتُرجم عبر خريطة ربط ذات إصدار ووافق عليها إنسان. الأعمدة غير المربوطة تُحفظ في attributes، وكل صف يتذكر إصدار الخريطة.",
    components: ["CsvConnector / SqlConnector", "MappingConfig (YAML)", "Pydantic Transaction", "SQLAlchemy store"],
    guide: "02-data-model",
  },
  alerts: {
    title: "Rules first, AI second",
    en: "Alerts come from explainable rules (structuring, large new-counterparty wires, high-risk countries). Starting a case runs the LangGraph workflow until it pauses for an officer.",
    ar: "التنبيهات تأتي من قواعد قابلة للتفسير. بدء الحالة يشغّل سير عمل LangGraph حتى يتوقف بانتظار قرار الموظف.",
    components: ["monitoring/rules.py", "LangGraph StateGraph", "checkpointer (SQLite/Postgres)"],
    guide: "04-tools-mcp-agent-sdk",
  },
  case: {
    title: "Inside one case",
    en: "The timeline is the LangGraph state's `events`: each node logs which component ran (tool agent, CrewAI team, RAG, report writer), its prompt version and time. Guardrail findings are shown to the officer. Your decision resumes the paused graph, and the four-eyes rule stops the starter from deciding.",
    ar: "الخط الزمني هو events في حالة LangGraph: كل عقدة تسجل المكوّن الذي عمل وإصدار التعليمات والزمن. نتائج الضوابط تظهر للموظف. قرارك يستأنف المخطط المتوقف، وقاعدة العيون الأربع تمنع من بدأ الحالة من أن يقرر.",
    components: ["interrupt() + Command(resume)", "Claude Agent SDK", "CrewAI", "Qdrant RAG", "guardrails", "RBAC"],
    guide: "05-langgraph-workflow",
  },
  onboarding: {
    title: "Agent proposes, human approves",
    en: "The mapping agent reads a new bank's columns and samples, proposes a mapping with confidence and open questions, the proposal is validated and dry-run, and only an admin's approval makes it usable.",
    ar: "وكيل الربط يقرأ أعمدة البنك الجديد وعينات منه، ويقترح خريطة مع درجة الثقة والأسئلة المفتوحة، ثم يُتحقق منها وتُجرّب، ولا تصبح قابلة للاستخدام إلا بموافقة المسؤول.",
    components: ["mapping agent (Claude structured output)", "MappingConfig validation", "dry run", "audit log"],
    guide: "02b-mapping-agent",
  },
  policies: {
    title: "RAG with citations",
    en: "Your question is embedded, the nearest policy chunks are fetched from Qdrant, and Claude answers only from them. Citations that do not match a retrieved chunk are removed.",
    ar: "يُحوَّل سؤالك إلى متجه، وتُجلب أقرب أجزاء السياسات من Qdrant، ويجيب Claude منها فقط. المصادر التي لا تطابق جزءاً مسترجعاً تُحذف.",
    components: ["chunking", "embeddings", "Qdrant", "grounded answer", "citation guardrail"],
    guide: "03-rag-qdrant",
  },
  evals: {
    title: "Measure, don't guess",
    en: "Golden datasets are scored automatically: triage accuracy, retrieval hit@k and MRR, LLM-as-judge scores. Gates make CI fail when quality drops.",
    ar: "تُقيَّم البيانات الذهبية آلياً: دقة الفرز، ومقاييس الاسترجاع، ودرجات النموذج المُقيّم. والبوابات تُفشل CI عند انخفاض الجودة.",
    components: ["evals/datasets", "LLM-as-judge", "Ragas (optional)", "CI gates"],
    guide: "07-evals-tracing",
  },
  audit: {
    title: "Tamper-evident audit trail",
    en: "Every action is logged with who, role, what and when. Each row stores the previous row's hash, so any edit or deletion breaks the chain and Verify detects it.",
    ar: "كل فعل يُسجَّل مع الفاعل والدور والفعل والوقت. كل صف يحفظ بصمة الصف السابق، فأي تعديل أو حذف يكسر السلسلة ويكشفه التحقق.",
    components: ["governance/audit.py (hash chain)", "RBAC", "prompt registry"],
    guide: "08-guardrails-governance",
  },
};
