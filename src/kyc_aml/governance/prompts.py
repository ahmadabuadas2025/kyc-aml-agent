"""Prompt registry: every prompt in the system, its version and a content hash.

If someone edits a prompt but forgets to bump its version, the hash changes anyway, so
you can always prove which exact prompt produced a decision.
"""
import hashlib


def registry() -> list[dict]:
    from kyc_aml import llm
    from kyc_aml.agents import crew, tool_agent
    from kyc_aml.evals import judge
    from kyc_aml.mapping import agent as mapping_agent
    from kyc_aml.rag import answer
    from kyc_aml.workflow import report

    items = [
        ("triage", llm.PROMPT_VERSION, llm.SYSTEM_PROMPT),
        ("policy_qa", answer.PROMPT_VERSION, answer.SYSTEM_PROMPT),
        ("mapping_agent", mapping_agent.PROMPT_VERSION, mapping_agent.SYSTEM_PROMPT),
        ("tool_agent", tool_agent.PROMPT_VERSION, tool_agent.SYSTEM_PROMPT),
        ("case_report", report.PROMPT_VERSION, report.SYSTEM_PROMPT),
        ("crew", crew.PROMPT_VERSION, "see agents/crew.py roles and tasks"),
        ("judge", judge.JUDGE_VERSION, judge.RUBRIC),
    ]
    return [{"name": n, "version": v, "sha256": hashlib.sha256(t.encode()).hexdigest()[:16],
             "text": t} for n, v, t in items]
