"""LangGraph case workflow: alert -> investigation -> report -> HUMAN decision -> close.

    START
      v
    load_context ── gather alert transactions + customer profile (tools)
      v
    triage ──────── LLM risk triage of the main transaction
      v
   (route) ── low ──────────────────────────────┐
      | medium/high                             |
      v                                         |
    investigate ─── tool agent (Agent SDK) / crew (Stage 6)
      v                                         |
    policy_check ── RAG: which rules apply  <───┘
      v
    draft_report ── structured case report
      v
    human_review ── interrupt(): graph PAUSES, state saved in the checkpointer
      |   officer decides via API: approve / reject / request_changes
      |── request_changes ──> draft_report (with comments)
      v
    finalize ────── status + audit trail
      v
     END

Every node appends to state["events"]: that is what "learning mode" in the UI shows.
"""
import operator
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from kyc_aml.guardrails.injection import check_text, neutralize
from kyc_aml.guardrails.output import check_report, check_triage
from kyc_aml.llm import PROMPT_VERSION as TRIAGE_VERSION
from kyc_aml.llm import Triager
from kyc_aml.rag.answer import PROMPT_VERSION as QA_VERSION
from kyc_aml.rag.answer import Answerer, ask_policy
from kyc_aml.rag.store import PolicyStore
from kyc_aml.schemas import TransactionIn
from kyc_aml.tools.kyc_tools import KycTools
from kyc_aml.workflow.report import PROMPT_VERSION as REPORT_VERSION
from kyc_aml.workflow.report import ReportWriter

MAX_REVISIONS = 3


class Event(TypedDict):
    node: str
    component: str  # which part of the system ran (shown in learning mode)
    detail: str
    prompt_version: str | None
    ms: int


class CaseState(TypedDict, total=False):
    case_id: str
    alert: dict[str, Any]
    context: dict[str, Any]
    triage: dict[str, Any]
    findings: dict[str, Any]
    crew: dict[str, Any]
    policy: dict[str, Any]
    report: dict[str, Any]
    review_comments: list[str]
    revisions: int
    decision: dict[str, Any]
    started_by: str
    guardrails: dict[str, Any]
    status: str
    events: Annotated[list[Event], operator.add]  # reducer: nodes APPEND, never overwrite


@dataclass
class Deps:
    tools: KycTools
    store: PolicyStore
    triager: Triager
    answerer: Answerer
    report_writer: ReportWriter
    investigator: Callable[[KycTools, dict], Any]  # returns AgentFindings-like (model_dump)
    crew: Callable[[dict], dict] | None = None     # Stage 6 plugs in here


def _ev(node, component, detail, version=None, t0=None) -> list[Event]:
    ms = int((time.perf_counter() - t0) * 1000) if t0 else 0
    return [{"node": node, "component": component, "detail": detail,
             "prompt_version": version, "ms": ms}]


def build_graph(deps: Deps) -> StateGraph:
    def load_context(state: CaseState) -> CaseState:
        t0 = time.perf_counter()
        a = state["alert"]
        txns = [deps.tools.get_transaction(t) for t in a["transaction_ids"]]
        profile = deps.tools.get_customer_profile(a["account_id"])
        flags = [c.model_dump() for t in txns
                 if (c := check_text(t.get("description", ""), f"{t.get('transaction_id')}.description")).suspicious]
        events = _ev("load_context", "tools: get_transaction, get_customer_profile",
                     f"loaded {len(txns)} transaction(s) and the customer profile", t0=t0)
        if flags:
            events += _ev("load_context", "guardrail: prompt-injection screen",
                          f"{len(flags)} suspicious field(s): {flags[0]['matches']}")
        return {"context": {"transactions": txns, "customer": profile}, "status": "investigating",
                "revisions": 0, "review_comments": [],
                "guardrails": {"injection": flags, "output_issues": []}, "events": events}

    def triage(state: CaseState) -> CaseState:
        t0 = time.perf_counter()
        t = state["context"]["transactions"][0]
        txn_in = TransactionIn(
            transaction_id=t["transaction_id"],
            customer_name=state["context"]["customer"].get("name", "unknown"),
            amount=float(t["amount"]), currency=t["currency"], origin_country=t["origin_country"],
            destination_country=t["destination_country"], channel=t["channel"],
            note=f"{t.get('description', '')}. Alert: {state['alert']['description']}",
        )
        if state.get("guardrails", {}).get("injection"):
            txn_in.note = neutralize(txn_in.note)
        r = deps.triager.triage(txn_in)
        result = r.model_dump(mode="json")
        g = dict(state.get("guardrails") or {})
        issues = check_triage(r)
        g["output_issues"] = list(g.get("output_issues", [])) + [f"triage: {i}" for i in issues]
        ev = _ev("triage", "LLM triage (Stage 1)", f"risk={result['risk_level']}", TRIAGE_VERSION, t0)
        if issues:
            ev += _ev("triage", "guardrail: output check", "; ".join(issues))
        return {"triage": result, "guardrails": g, "events": ev}

    def route_after_triage(state: CaseState) -> Literal["investigate", "policy_check"]:
        return "policy_check" if state["triage"]["risk_level"] == "low" else "investigate"

    def investigate(state: CaseState) -> CaseState:
        t0 = time.perf_counter()
        f = deps.investigator(deps.tools, state["alert"])
        findings = f.model_dump() if hasattr(f, "model_dump") else dict(f)
        out: CaseState = {"findings": findings, "events": _ev(
            "investigate", "tool agent (Claude Agent SDK, Stage 4)",
            f"{len(findings.get('tool_calls', []))} tool calls", "tool-agent-v1", t0)}
        if deps.crew:
            t1 = time.perf_counter()
            crew = deps.crew({"alert": state["alert"], "context": state["context"],
                              "findings": findings, "triage": state["triage"]})
            out["crew"] = crew
            out["events"] = out["events"] + _ev(
                "investigate", "CrewAI investigation team (Stage 6)",
                f"escalate={crew.get('escalate')}", crew.get("prompt_version"), t1)
        return out

    def policy_check(state: CaseState) -> CaseState:
        t0 = time.perf_counter()
        q = f"Which policy rules apply to: {state['alert']['description']}?"
        ans = ask_policy(deps.store, deps.answerer, q, tenant_id=deps.tools.tenant_id).model_dump()
        return {"policy": ans, "events": _ev("policy_check", "RAG on Qdrant (Stage 3)",
                                             f"{len(ans['citations'])} citation(s)", QA_VERSION, t0)}

    def draft_report(state: CaseState) -> CaseState:
        t0 = time.perf_counter()
        facts = {k: state.get(k) for k in
                 ("alert", "context", "triage", "findings", "crew", "policy", "review_comments")}
        report = deps.report_writer.write(facts).model_dump()
        retrieved = {c["chunk_id"] for c in (state.get("policy") or {}).get("citations", [])}
        summary = (state.get("findings") or {}).get("summary", "")
        sanctions_hit = "potential sanctions match" in summary and " 0 potential" not in summary
        issues = check_report(report, retrieved, sanctions_hit)
        g = dict(state.get("guardrails") or {})
        g["report_issues"] = issues
        ev = _ev("draft_report", "report writer LLM",
                 f"recommendation={report['recommendation']}", REPORT_VERSION, t0)
        if issues:
            ev += _ev("draft_report", "guardrail: report check", "; ".join(issues))
        return {"report": report, "status": "awaiting_review", "guardrails": g, "events": ev}

    def human_review(state: CaseState) -> CaseState:
        # interrupt() saves the state and stops. The value passed to Command(resume=...)
        # becomes the return value here when the officer answers (minutes or days later).
        decision = interrupt({"case_id": state["case_id"], "report": state["report"],
                              "guardrails": state.get("guardrails")})
        ev = _ev("human_review", "human-in-the-loop (LangGraph interrupt)",
                 f"{decision['action']} by {decision['officer']}")
        if decision["action"] == "request_changes":
            return {"review_comments": state.get("review_comments", []) + [decision.get("comment", "")],
                    "revisions": state.get("revisions", 0) + 1, "decision": decision, "events": ev}
        return {"decision": decision, "events": ev}

    def route_after_review(state: CaseState) -> Literal["draft_report", "finalize"]:
        d = state["decision"]
        if d["action"] == "request_changes" and state.get("revisions", 0) <= MAX_REVISIONS:
            return "draft_report"
        return "finalize"

    def finalize(state: CaseState) -> CaseState:
        d = state["decision"]
        rec = state["report"]["recommendation"]
        blocking = [i for i in (state.get("guardrails") or {}).get("report_issues", [])
                    if i.startswith("BLOCKING")]
        closing = (d["action"] == "approve" and rec == "close_false_positive") or (
            d["action"] == "reject" and rec == "escalate_to_compliance_officer")
        if blocking and closing:
            return {"status": "escalated", "events": _ev(
                "finalize", "guardrail: blocking rule",
                f"closing prevented ({blocking[0]}); escalated instead")}
        if d["action"] == "approve":
            status = "escalated" if rec == "escalate_to_compliance_officer" else "closed"
        elif d["action"] == "reject":
            # officer disagrees with the recommendation: flip it
            status = "closed" if rec == "escalate_to_compliance_officer" else "escalated"
        else:
            status = "escalated"  # too many revisions -> a human senior takes over
        return {"status": status, "events": _ev("finalize", "workflow",
                                                f"case {status} (decision by {d['officer']})")}

    g = StateGraph(CaseState)
    for name, fn in [("load_context", load_context), ("triage", triage),
                     ("investigate", investigate), ("policy_check", policy_check),
                     ("draft_report", draft_report), ("human_review", human_review),
                     ("finalize", finalize)]:
        g.add_node(name, fn)
    g.add_edge(START, "load_context")
    g.add_edge("load_context", "triage")
    g.add_conditional_edges("triage", route_after_triage)
    g.add_edge("investigate", "policy_check")
    g.add_edge("policy_check", "draft_report")
    g.add_edge("draft_report", "human_review")
    g.add_conditional_edges("human_review", route_after_review)
    g.add_edge("finalize", END)
    return g


def make_checkpointer(url: str):
    """Checkpointer = where paused cases live. SQLite file locally, Postgres in production."""
    if url.startswith("postgresql"):
        from langgraph.checkpoint.postgres import PostgresSaver
        from psycopg import Connection

        conn = Connection.connect(url.replace("postgresql+psycopg", "postgresql"), autocommit=True)
        saver = PostgresSaver(conn)
        saver.setup()
        return saver
    if url == ":memory:":
        from langgraph.checkpoint.memory import InMemorySaver
        return InMemorySaver()
    import sqlite3
    from pathlib import Path

    from langgraph.checkpoint.sqlite import SqliteSaver

    Path(url).parent.mkdir(parents=True, exist_ok=True)
    return SqliteSaver(sqlite3.connect(url, check_same_thread=False))
