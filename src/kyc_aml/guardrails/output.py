"""Output guardrails: business rules a model answer must satisfy before anyone sees it."""
from kyc_aml.schemas import TriageResult


def check_triage(r: TriageResult) -> list[str]:
    issues = []
    if r.risk_level.value == "high" and not r.red_flags:
        issues.append("high risk without any red flag")
    if r.risk_level.value == "high" and not r.recommend_case:
        issues.append("high risk but no case recommended")
    if r.risk_level.value == "low" and r.recommend_case:
        issues.append("low risk but case recommended")
    return issues


def check_report(report: dict, retrieved_ids: set[str], sanctions_hit: bool) -> list[str]:
    issues = []
    if report["recommendation"] == "escalate_to_compliance_officer" and not report["red_flags"]:
        issues.append("escalation without red flags")
    if report["recommendation"] == "close_false_positive" and sanctions_hit:
        issues.append("BLOCKING: closing a case with a potential sanctions match (policy 03 §4)")
    unknown = [r for r in report.get("policy_references", []) if "#" in r and r not in retrieved_ids]
    if unknown:
        issues.append(f"policy references not retrieved: {unknown}")
    return issues
